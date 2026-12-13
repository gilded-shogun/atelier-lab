//! Shared rendering core. A sample depends only on the pixel, scene and sample index.
use std::f32::consts::PI;
use std::ops::{Add, Mul, Neg, Sub};
#[derive(Clone, Copy, Debug, Default)]
pub struct V(pub f32, pub f32, pub f32);
impl Add for V {
    type Output = Self;
    fn add(self, r: Self) -> Self {
        Self(self.0 + r.0, self.1 + r.1, self.2 + r.2)
    }
}
impl Sub for V {
    type Output = Self;
    fn sub(self, r: Self) -> Self {
        self + r * (-1.)
    }
}
impl Mul<f32> for V {
    type Output = Self;
    fn mul(self, r: f32) -> Self {
        Self(self.0 * r, self.1 * r, self.2 * r)
    }
}
impl Mul for V {
    type Output = Self;
    fn mul(self, r: Self) -> Self {
        Self(self.0 * r.0, self.1 * r.1, self.2 * r.2)
    }
}
impl Neg for V {
    type Output = Self;
    fn neg(self) -> Self {
        self * (-1.)
    }
}
const WHITE: V = V(1., 1., 1.);
const UP: V = V(0., 1., 0.);
const EPS: f32 = 0.001;
impl V {
    fn dot(self, b: Self) -> f32 {
        self.0 * b.0 + self.1 * b.1 + self.2 * b.2
    }
    fn len(self) -> f32 {
        self.dot(self).sqrt()
    }
    fn unit(self) -> Self {
        self * (1. / self.len().max(1e-8))
    }
    fn cross(self, b: Self) -> Self {
        Self(
            self.1 * b.2 - self.2 * b.1,
            self.2 * b.0 - self.0 * b.2,
            self.0 * b.1 - self.1 * b.0,
        )
    }
    fn reflect(self, n: Self) -> Self {
        self - n * (2. * self.dot(n))
    }
    fn mix(self, b: Self, t: f32) -> Self {
        self * (1. - t) + b * t
    }
}
struct Rng(u32);
fn hash(mut x: u32) -> u32 {
    x ^= x >> 16;
    x = x.wrapping_mul(0x7feb352d);
    x ^= x >> 15;
    x = x.wrapping_mul(0x846ca68b);
    x ^ (x >> 16)
}
impl Rng {
    fn rand(&mut self) -> f32 {
        self.0 = hash(self.0.wrapping_add(0x9e3779b9));
        (self.0 >> 8) as f32 / 16777216.
    }
    fn jitter(&mut self) -> V {
        V(self.rand() - 0.5, self.rand() - 0.5, self.rand() - 0.5)
    }
}
#[derive(Clone, Copy)]
enum Surface {
    Mirror(V, f32),
    Glass,
    Diffuse(V),
    Light(V),
    Floor,
}
struct Ball {
    c: V,
    r: f32,
    m: Surface,
}
impl Ball {
    // The ray direction is normalized, so the quadratic coefficient is one.
    fn intersect(&self, o: V, d: V) -> Option<f32> {
        let t = self.c - o;
        let b = t.dot(d);
        let disc = b * b - t.dot(t) + self.r * self.r;
        if disc < 0. {
            return None;
        }
        let s = disc.sqrt();
        if b - s > EPS {
            Some(b - s)
        } else if b + s > EPS {
            Some(b + s)
        } else {
            None
        }
    }
}
#[derive(Clone, Copy)]
pub struct Params {
    pub scene: u32,
    pub yaw: f32,
    pub elevation: f32,
    pub distance: f32,
    pub material: u32,
    pub roughness: f32,
    pub aperture: f32,
    pub power: f32,
    pub depth: u32,
}
impl Default for Params {
    fn default() -> Self {
        Self {
            scene: 0,
            yaw: 0.,
            elevation: 12.,
            distance: 6.4,
            material: 0,
            roughness: 0.055,
            aperture: 0.,
            power: 1.,
            depth: 7,
        }
    }
}
pub struct World {
    p: Params,
    objects: Vec<Ball>,
    eye: V,
    forward: V,
    right: V,
    up: V,
    key: V,
    fill: V,
}
impl World {
    pub fn new(p: Params) -> Self {
        let (key, fill) = match p.scene {
            1 => (V(1., 0.29, 0.055), V(0.23, 0.66, 1.)),
            2 => (V(0.12, 1., 0.64), V(0.27, 0.18, 1.)),
            3 => (V(1., 0.9, 0.72), V(0.88, 0.16, 0.07)),
            _ => (V(0.2, 0.48, 1.), V(1., 0.065, 0.36)),
        };
        let mut objects = vec![];
        let mut add = |c, r, m| objects.push(Ball { c, r, m });
        let metal = Surface::Mirror(V(0.86, 0.91, 0.98), p.roughness);
        let gold = Surface::Mirror(V(1., 0.62, 0.21), p.roughness);
        let core = match p.material {
            1 => Surface::Glass,
            2 => gold,
            3 => Surface::Diffuse(key),
            _ => metal,
        };
        add(V(0., 1.24, 0.), 1.24, core);
        match p.scene {
            1 => {
                for i in 0..15 {
                    let t = i as f32 * 2. * PI / 15.;
                    let r = 0.12 + (i % 3) as f32 * 0.10;
                    add(
                        V(t.cos() * 2.2, r, t.sin() * 2.2),
                        r,
                        if i % 3 == 0 { gold } else { metal },
                    )
                }
            }
            2 => {
                for j in 0..26 {
                    let t = j as f32 * 0.39;
                    let r = 0.09 + 0.085 * (t * 2.).sin().abs();
                    add(
                        V(t.cos() * 1.89, 0.2 + t * 0.28, t.sin() * 1.89),
                        r,
                        if j % 4 == 0 {
                            Surface::Light(key * 3.)
                        } else {
                            metal
                        },
                    )
                }
            }
            3 => {
                for j in 0..9 {
                    let r = 0.19 + j as f32 * 0.036;
                    add(
                        V((j as f32 - 4.) * 0.88, r, 2.1),
                        r,
                        if j % 2 == 0 { Surface::Glass } else { gold },
                    )
                }
            }
            _ => {
                add(V(-1.72, 0.62, 0.56), 0.62, Surface::Glass);
                add(V(1.63, 0.65, -0.25), 0.65, metal);
                add(V(0.98, 0.37, 1.48), 0.37, gold);
                add(V(-0.83, 0.24, 1.7), 0.24, metal);
                add(V(-2.51, 0.27, -0.8), 0.27, metal);
                add(V(2.42, 0.29, 1.2), 0.29, Surface::Glass)
            }
        }
        let t = p.yaw.to_radians();
        let a = p.elevation.to_radians();
        let eye = V(0., 1.12, 0.) + V(t.sin() * a.cos(), a.sin(), t.cos() * a.cos()) * p.distance;
        let forward = (V(0., 1.12, 0.) - eye).unit();
        let right = forward.cross(UP).unit();
        let up = right.cross(forward);
        Self {
            p,
            objects,
            eye,
            forward,
            right,
            up,
            key,
            fill,
        }
    }
    fn environment(&self, d: V) -> V {
        let a = d.1.abs();
        let tint = self.key.mix(self.fill, (d.0 * 0.8 + 0.5).clamp(0., 1.));
        let mut col = tint * (0.012 + 0.52 * (-a * 7.).exp());
        if d.1 > 0.0 {
            let star = hash(((d.0 * 580. + 600.) as u32) * 1253 + ((d.1 * 580.) as u32));
            if star % 1300 < 3 {
                col = col + WHITE * 0.85
            }
        }
        // Two strip softboxes appear in the reflections.
        if d.1 > 0.38 && d.2 > -0.08 && d.0.abs() < 0.8 {
            let y = (d.1 - 0.72).abs();
            if y < 0.068 || (y > 0.12 && y < 0.132) {
                col = col + WHITE * 3.4
            }
        }
        if d.2 > 0.6 && d.1 < 0.27 && d.1 > 0.03 {
            col = col + tint * 1.6
        }
        if d.0.abs() > 0.87 && d.1 < 0.38 {
            col = col + tint * 3.9
        }
        col
    }
    fn trace(&self, mut o: V, mut d: V, rng: &mut Rng) -> V {
        let mut weight = WHITE;
        let mut result = V::default();
        for _ in 0..self.p.depth {
            let mut dist = f32::INFINITY;
            let mut normal = UP;
            let mut mat = Surface::Floor;
            if d.1 < -1e-5 {
                let t = -o.1 / d.1;
                if t > EPS {
                    dist = t
                }
            }
            for b in &self.objects {
                if let Some(t) = b.intersect(o, d) {
                    if t < dist {
                        dist = t;
                        normal = (o + d * t - b.c).unit();
                        mat = b.m
                    }
                }
            }
            // Analytic neon ring in the back plane, including a falloff halo.
            if d.2 < -1e-5 {
                let t = (-2.65 - o.2) / d.2;
                if t > EPS && t < dist {
                    let q = o + d * t;
                    let delta = (V(q.0, q.1 - 1.42, 0.).len() - 2.16).abs();
                    let glow = self.key.mix(self.fill, (q.0 * 0.23 + 0.5).clamp(0., 1.));
                    let light = if delta < 0.046 {
                        glow * 9. + WHITE * 0.9
                    } else {
                        glow * (0.025 / (delta + 0.014) + 0.22 * (-delta * 3.2).exp())
                    };
                    result = result + weight * light * self.p.power;
                    if delta < 0.046 {
                        break;
                    }
                }
            }
            if !dist.is_finite() {
                result = result + weight * self.environment(d) * self.p.power;
                break;
            }
            let pt = o + d * dist;
            let enter = d.dot(normal) < 0.;
            let n = if enter { normal } else { -normal };
            let cosine = (-d.dot(n)).clamp(0., 1.);
            let next = match mat {
                Surface::Light(c) => {
                    result = result + weight * c * self.p.power;
                    break;
                }
                Surface::Glass => {
                    let eta = if enter { 1. / 1.52 } else { 1.52 };
                    let k = 1. - eta * eta * (1. - cosine * cosine);
                    if !enter {
                        weight = weight
                            * V(
                                (-0.14 * dist).exp(),
                                (-0.035 * dist).exp(),
                                (-0.014 * dist).exp(),
                            )
                    }
                    if k < 0. || rng.rand() < 0.043 + 0.957 * (1. - cosine).powi(5) {
                        d.reflect(n)
                    } else {
                        d * eta + n * (eta * cosine - k.sqrt())
                    }
                }
                Surface::Mirror(color, r) => {
                    weight = weight * color;
                    d.reflect(n) + rng.jitter() * r * r * 1.6
                }
                Surface::Diffuse(color) => {
                    let light = V(-2.3, 5., 1.5) + rng.jitter() * 2. - pt;
                    let dir = light.unit();
                    let shade = self.objects.iter().any(|b| {
                        b.intersect(pt + n * EPS * 2., dir)
                            .is_some_and(|t| t < light.len())
                    });
                    let factor = if shade {
                        0.05
                    } else {
                        0.05 + dir.dot(n).max(0.)
                    };
                    result = result + weight * color * factor * self.p.power;
                    break;
                }
                Surface::Floor => {
                    let frac = |x: f32| ((x + 0.5).rem_euclid(1.) - 0.5).abs();
                    let grid = frac(pt.0).min(frac(pt.2)) < 0.004;
                    let rough = if grid {
                        0.24
                    } else {
                        0.055 + self.p.roughness * 0.25
                    };
                    let contact = self
                        .objects
                        .iter()
                        .fold(1_f32, |v, b| v.min(((pt - b.c).len() - b.r) * 2.5))
                        .clamp(0.06, 1.);
                    let fade = (-0.021 * dist).exp();
                    result = result
                        + weight * (self.key + self.fill) * (0.017 * contact + 0.06 * (1. - fade));
                    weight = weight
                        * (if grid {
                            0.13
                        } else {
                            0.37 + 0.6 * (1. - cosine).powi(4)
                        })
                        * fade
                        * contact;
                    d.reflect(n) + rng.jitter() * rough
                }
            };
            d = next.unit();
            o = pt + n * if d.dot(n) > 0. { EPS * 2. } else { -EPS * 2. }
        }
        result
    }
    pub fn sample(&self, x: u32, y: u32, w: u32, h: u32, pass: u32) -> V {
        let mut rng = Rng(hash(y * w + x) ^ hash(pass));
        let lens = rng.jitter() * self.p.aperture;
        let origin = self.eye + self.right * lens.0 + self.up * lens.1;
        let sx = (2. * (x as f32 + rng.rand()) - w as f32) / h as f32;
        let sy = 1. - 2. * (y as f32 + rng.rand()) / h as f32;
        let focus =
            self.eye + (self.forward + (self.right * sx + self.up * sy) * 0.362) * self.p.distance;
        self.trace(origin, (focus - origin).unit(), &mut rng)
    }
}
pub fn rgb(color: V, exposure: f32) -> [u8; 3] {
    let map = |v: f32| {
        let x = (v * exposure).max(0.);
        let y = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14);
        (y.clamp(0., 1.).sqrt() * 255. + 0.5) as u8
    };
    [map(color.0), map(color.1), map(color.2)]
}
#[cfg(target_arch = "wasm32")]
mod wasm;
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn sphere_roots() {
        let b = Ball {
            c: V(0., 0., 0.),
            r: 1.,
            m: Surface::Glass,
        };
        assert_eq!(b.intersect(V(0., 0., 3.), V(0., 0., -1.)), Some(2.));
        assert_eq!(b.intersect(V::default(), UP), Some(1.));
        assert!(b.intersect(V(2., 0., 0.), UP).is_none())
    }
    #[test]
    fn correct_reflection() {
        let d = V(1., -1., 0.).unit();
        assert!((d.reflect(UP).1 - d.0).abs() < 1e-6)
    }
    #[test]
    fn reproducible() {
        let w = World::new(Params::default());
        let run = || rgb(w.sample(2, 7, 10, 10, 1), 1.);
        assert_eq!(run(), run())
    }
    #[test]
    fn finite_all_presets() {
        for scene in 0..4 {
            for material in 0..4 {
                let w = World::new(Params {
                    scene,
                    material,
                    ..Params::default()
                });
                for y in 0..20 {
                    for x in 0..32 {
                        let v = w.sample(x, y, 32, 20, 0);
                        assert!(v.len().is_finite())
                    }
                }
            }
        }
    }
}

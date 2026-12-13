#[cfg(target_arch = "wasm32")]
fn main() {}
#[cfg(not(target_arch = "wasm32"))]
fn main() -> Result<(), Box<dyn std::error::Error>> {
    use noctis_core::{rgb, Params, World, V};
    use std::{env, fs::File, io::BufWriter, thread, time::Instant};
    let args: Vec<_> = env::args().skip(1).collect();
    if args.first().is_some_and(|s| s == "--help") {
        println!("noctis [out.png] [width] [samples] [scene 0..3] [material 0..3] [yaw]");
        return Ok(());
    }
    let arg = |i: usize, n: u32| args.get(i).map_or(Ok(n), |v| v.parse::<u32>());
    let w = arg(1, 1280)?;
    let samples = arg(2, 12)?;
    let scene = arg(3, 0)?;
    let material = arg(4, 0)?;
    if !(64..=4096).contains(&w) || !(1..=1024).contains(&samples) || scene > 3 || material > 3 {
        return Err("width 64..4096, samples 1..1024, scene/material 0..3".into());
    }
    let yaw = args.get(5).map_or(Ok(0.), |v| v.parse::<f32>())?;
    if !yaw.is_finite() {
        return Err("Invalid angle".into());
    }
    let h = w * 9 / 16;
    let t = Instant::now();
    let workers = thread::available_parallelism()
        .map_or(1, usize::from)
        .min(32);
    let mut pixels = vec![0u8; (w * h * 3) as usize];
    let stride = w as usize * 3;
    let rows = (h as usize).div_ceil(workers);
    let world = &World::new(Params {
        scene,
        material,
        yaw,
        ..Params::default()
    });
    thread::scope(|ctx| {
        for (k, part) in pixels.chunks_mut(rows * stride).enumerate() {
            ctx.spawn(move || {
                for (y, row) in part.chunks_mut(stride).enumerate() {
                    for (x, pixel) in row.as_chunks_mut::<3>().0.iter_mut().enumerate() {
                        let mut color = V::default();
                        for pass in 0..samples {
                            color =
                                color + world.sample(x as u32, (k * rows + y) as u32, w, h, pass)
                        }
                        pixel.copy_from_slice(&rgb(color, 1. / samples as f32))
                    }
                }
            });
        }
    });
    let file = args.first().map_or("noctis.png", String::as_str);
    let mut enc = png::Encoder::new(BufWriter::new(File::create(file)?), w, h);
    enc.set_color(png::ColorType::Rgb);
    enc.set_depth(png::BitDepth::Eight);
    let mut writer = enc.write_header()?;
    writer.write_image_data(&pixels)?;
    writer.finish()?;
    println!(
        "{w}×{h} | {samples} spp | {workers} threads | {:.2}s | {file}",
        t.elapsed().as_secs_f32()
    );
    Ok(())
}

//! Per-worker buffers. JS copies the returned RGBA range before the next call.
use super::*;
use std::cell::RefCell;
#[derive(Default)]
struct Tile {
    sums: Vec<V>,
    out: Vec<u8>,
}
thread_local! {static TILE:RefCell<Tile>=RefCell::default();}
#[no_mangle]
pub extern "C" fn render(
    w: u32,
    h: u32,
    start: u32,
    rows: u32,
    pass: u32,
    scene: u32,
    yaw: f32,
    elevation: f32,
    distance: f32,
    material: u32,
    roughness: f32,
    aperture: f32,
    power: f32,
    depth: u32,
    exposure: f32,
) -> *const u8 {
    if w == 0
        || w > 4096
        || h == 0
        || h > 4096
        || start >= h
        || rows == 0
        || rows > h - start
        || depth > 32
        || pass > 10000
    {
        return std::ptr::null();
    }
    let world = World::new(Params {
        scene,
        yaw,
        elevation,
        distance,
        material,
        roughness,
        aperture,
        power,
        depth,
    });
    TILE.with(|t| {
        let mut tile = t.borrow_mut();
        let len = (w * rows) as usize;
        tile.sums.resize(len, V::default());
        tile.out.resize(len * 4, 255);
        for i in 0..len {
            let v = world.sample(i as u32 % w, start + i as u32 / w, w, h, pass);
            let sum = if pass == 0 { v } else { tile.sums[i] + v };
            tile.sums[i] = sum;
            let px = rgb(sum, exposure / (pass + 1) as f32);
            tile.out[4 * i..4 * i + 3].copy_from_slice(&px);
        }
        tile.out.as_ptr()
    })
}

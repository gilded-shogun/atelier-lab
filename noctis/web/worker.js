let wasm;
onmessage = async ({
    data
}) => {
    if (data.module) {
        wasm = new WebAssembly.Instance(data.module).exports;
        return;
    }
    const {
        w,
        h,
        y,
        rows,
        generation,
        pass,
        id,
        params: p
    } = data;
    const ptr = wasm.render(w, h, y, rows, pass, p.scene, p.yaw, p.elevation, p.distance, p.material, p.roughness, p.aperture, p.power, p.depth, p.exposure);
    if (!ptr) throw Error('Размер кадра вне диапазона');
    const bytes = new Uint8ClampedArray(wasm.memory.buffer, ptr, w * rows * 4).slice();
    postMessage({
        id,
        generation,
        pass,
        y,
        rows,
        bytes
    }, [bytes.buffer]);
};

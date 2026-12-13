const $ = id => document.getElementById(id);
const canvas = $('output'),
    ctx = canvas.getContext('2d', {
        alpha: false
    });
const presets = ['Chromatic Rift', 'Amber Tide', 'Helix', 'Solar Echo'];
const configs = [
    ['yaw', 'Поворот', -75, 75, 1, 0],
    ['elevation', 'Высота', 1, 52, 1, 12],
    ['distance', 'Дистанция', 3.3, 11, .1, 6.4],
    ['roughness', 'Шероховатость', 0, .65, .005, .055],
    ['aperture', 'Диафрагма', 0, 1.3, .01, 0],
    ['power', 'Свет', .1, 3, .1, 1],
    ['exposure', 'Экспозиция', .2, 3, .1, 1],
    ['depth', 'Глубина трассировки', 1, 16, 1, 7]
];
const defaults = () => Object.fromEntries([
    ['scene', 0],
    ['material', 0], ...configs.map(([k, , , , , d]) => [k, d])
]);
const clamp = (v, l, h) => Math.max(l, Math.min(v, h));
let params = defaults(),
    generation = 0,
    pass = 0,
    paused = false,
    timer, drag, begin, baseTime = 0,
    preview = false,
    waiting = 0;
const workers = [],
    threads = Math.min(8, Math.max(1, (navigator.hardwareConcurrency || 4) - 1));
const back = document.createElement('canvas'),
    paint = back.getContext('2d', {
        alpha: false
    });
const bundle = window.offlineData;

function message(s) {
    $('text').textContent = s;
    $('dialog').showModal()
}

function download(url, name) {
    const a = document.createElement('a');
    a.href = url;
    a.download = name;
    a.click()
}

function addButtons(target, items, field) {
    items.forEach((v, i) => {
        const b = document.createElement('button');
        if (field === 'scene') {
            const im = new Image();
            im.src = bundle ? bundle.shots[i] : 's' + i + '.png';
            im.alt = '';
            b.append(im)
        } else b.append(document.createElement('i'));
        const name = document.createElement('span');
        name.textContent = v;
        b.append(name);
        b.onclick = () => {
            if (field === 'scene') {
                params = defaults();
                params.material = [0, 2, 1, 3][i]
            }
            params[field] = i;
            sync();
            render()
        };
        $(target).append(b)
    })
}
addButtons('shots', presets, 'scene');
addButtons('materials', ['Хром', 'Стекло', 'Золото', 'Матовый'], 'material');
for (let [id, name, min, max, step] of configs) {
    const label = document.createElement('label');
    label.innerHTML = '<span class="between">' + name + '<output id="v' + id + '"></output></span>';
    const input = document.createElement('input');
    Object.assign(input, {
        type: 'range',
        id,
        min,
        max,
        step
    });
    input.oninput = () => {
        params[id] = +input.value;
        sync();
        fast()
    };
    label.append(input);
    $('knobs').append(label)
}

function sync() {
    $('title').textContent = presets[params.scene];
    for (const [id] of configs) {
        $(id).value = params[id];
        $('v' + id).value = Number(params[id].toFixed(3))
    }
    for (const [target, key] of [
            ['materials', 'material'],
            ['shots', 'scene']
        ]) {
        Array.from($(target).children).forEach((b, i) => b.classList.toggle('on', i === params[key]))
    }
}

function dispatch() {
    if (!workers.length || paused || waiting) return;
    waiting = workers.length;
    for (let id = 0; id < workers.length; id++) {
        const w = back.width,
            h = back.height,
            y = Math.floor(h * id / threads),
            rows = Math.floor(h * (id + 1) / threads) - y;
        workers[id].postMessage({
            w,
            h,
            id,
            y,
            rows,
            generation,
            pass,
            params
        })
    }
}

function present({
    data: d
}) {
    if (d.generation !== generation) return;
    paint.putImageData(new ImageData(d.bytes, back.width, d.rows), 0, d.y);
    if (--waiting) return;
    if (canvas.width !== back.width) {
        canvas.width = back.width;
        canvas.height = back.height
    }
    ctx.drawImage(back, 0, 0);
    pass++;
    const n = +hval(),
        sec = baseTime + (performance.now() - begin) / 1000;
    $('stat').textContent = pass + ' / ' + n + ' SPP　·　' + sec.toFixed(2) + ' с';
    $('cpu').textContent = threads + ' WORKERS　·　' + (pass * canvas.width * canvas.height / Math.max(.001, sec) / 1e6).toFixed(1) + ' MP/s';
    $('res').textContent = canvas.width + ' × ' + canvas.height;
    $('bar').style.width = 100 * pass / n + '%';
    if (pass === n) {
        $('state').textContent = preview ? '● Превью' : '✓ Готово';
        $('pause').disabled = true
    } else dispatch()
}

function hval() {
    return preview ? 1 : $('passes').value
}

function render(low = false) {
    clearTimeout(timer);
    generation++;
    pass = 0;
    paused = false;
    waiting = 0;
    preview = low;
    let w = low ? 480 : +$('width').value;
    if (back.width !== w) {
        back.width = w;
        back.height = w * 9 / 16
    }
    $('bar').style.width = '0%';
    $('state').textContent = low ? '● Превью' : '● Рендер';
    $('pause').disabled = low;
    $('pause').textContent = 'Ⅱ Пауза';
    begin = performance.now();
    baseTime = 0;
    dispatch()
}

function fast() {
    if (!preview || !waiting) render(true);
    clearTimeout(timer);
    timer = setTimeout(() => render(), 230)
}
$('pause').onclick = () => {
    paused = !paused;
    if (paused) baseTime += (performance.now() - begin) / 1000;
    else begin = performance.now();
    $('pause').textContent = paused ? '▶ Продолжить' : 'Ⅱ Пауза';
    $('state').textContent = paused ? 'Ⅱ Пауза' : '● Рендер';
    if (!paused) dispatch()
};
$('run').onclick = () => render();
$('passes').onchange = $('width').onchange = () => render();
$('reset').onclick = () => {
    params = defaults();
    sync();
    render()
};
$('theme').onclick = () => document.body.classList.toggle('light');
$('shuffle').onclick = () => {
    params.yaw = Math.round(Math.random() * 94 - 47);
    params.elevation = Math.round(5 + Math.random() * 32);
    params.distance = 5 + Math.round(Math.random() * 25) / 10;
    sync();
    render()
};
$('save').onclick = () => download('data:application/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(params, null, 2)), 'noctis.json');
$('load').onclick = () => $('file').click();
$('file').onchange = async e => {
    try {
        const file = e.target.files[0];
        if (!file) return;
        if (file.size > 8192) throw Error();
        const raw = JSON.parse(await file.text()),
            p = defaults();
        for (let [k, , lo, hi, step] of [...configs, ['material', '', 0, 3, 1],
                ['scene', '', 0, 3, 1]
            ]) {
            const v = raw[k];
            if (!Number.isFinite(v) || v < lo || v > hi || (step === 1 && !Number.isInteger(v))) throw Error();
            p[k] = v
        }
        params = p;
        sync();
        render()
    } catch {
        message('Не удалось прочитать сцену NOCTIS. Проверьте JSON и диапазон значений.')
    } finally {
        e.target.value = ''
    }
};
$('png').onclick = () => download(canvas.toDataURL(), 'noctis-' + canvas.width + '.png');
$('pin').onclick = () => {
    $('old').src = canvas.toDataURL();
    $('compare').disabled = false;
    $('pin').textContent = '✓ Обновить A'
};
const stage = $('stage');

function split(p) {
    $('old').style.clipPath = 'inset(0 ' + (100 - p) + '% 0 0)';
    $('divider').style.left = p + '%'
}
$('compare').onclick = () => {
    const show = $('old').hidden;
    $('old').hidden = $('divider').hidden = !show;
    split(50);
    $('compare').textContent = show ? 'Закрыть A/B' : 'Сравнить';
    stage.style.cursor = show ? 'ew-resize' : 'grab';
    $('tips').textContent = show ? 'A — сохранённый　/　B — текущий' : 'Тяните для вращения · колесо для приближения'
};
$('full').onclick = () => document.fullscreenElement ? document.exitFullscreen() : stage.requestFullscreen().catch(() => message('Полный экран недоступен'));
stage.onpointerdown = e => {
    drag = [e.clientX, e.clientY, params.yaw, params.elevation];
    stage.setPointerCapture(e.pointerId)
};
stage.onpointermove = e => {
    const b = stage.getBoundingClientRect();
    if (!$('old').hidden) {
        split(clamp((e.clientX - b.left) / b.width * 100, 0, 100));
        return
    }
    if (!drag) return;
    params.yaw = clamp(Math.round(drag[2] + (e.clientX - drag[0]) * 130 / b.width), -75, 75);
    params.elevation = clamp(Math.round(drag[3] + (e.clientY - drag[1]) * 65 / b.height), 1, 52);
    sync();
    fast()
};
stage.onlostpointercapture = () => drag = null;
stage.onwheel = e => {
    e.preventDefault();
    params.distance = clamp(Math.round((params.distance + .3 * Math.sign(e.deltaY)) * 10) / 10, 3.3, 11);
    sync();
    fast()
};
sync();
async function start() {
    const bytes = bundle ? Uint8Array.from(atob(bundle.wasm), x => x.charCodeAt(0)) : await (await fetch('noctis.wasm')).arrayBuffer();
    const module = await WebAssembly.compile(bytes);
    const url = bundle ? URL.createObjectURL(new Blob([bundle.worker], {
        type: 'text/javascript'
    })) : 'worker.js';
    for (let i = 0; i < threads; i++) {
        const worker = new Worker(url);
        worker.onmessage = present;
        worker.onerror = () => message('Ошибка рабочего потока. Попробуйте перезагрузить страницу.');
        worker.postMessage({
            module
        });
        workers.push(worker)
    }
    render()
}
start().catch(() => message('Откройте автономный NOCTIS.html или запустите web через HTTP.'));

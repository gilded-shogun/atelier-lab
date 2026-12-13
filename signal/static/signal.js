const $ = id => document.getElementById(id),
    audio = $('audio'),
    scope = $('scope');
const eq = ['low', 'mid', 'high', 'fade'],
    opts = ['normalize', 'mono', 'reverse'];
let source, report, marks = [],
    start = 0,
    end = 0,
    displayBpm = 0,
    beatFactor = 1,
    grid = true,
    loop = false,
    busy = false,
    processed = false,
    cached, cacheKey = '',
    drag;
const clamp = (n, a, b) => Math.max(a, Math.min(b, n));
const clock = t => {
    let v = Math.max(0, Math.floor(t * 100));
    return [Math.floor(v / 6000), Math.floor(v / 100) % 60, v % 100].map(x => String(x).padStart(2, '0')).join(':').replace(/:(\d\d)$/, '.$1')
};

function toast(s) {
    $('toast').textContent = s;
    clearTimeout(window.toastTimer);
    window.toastTimer = setTimeout(() => $('toast').textContent = '', 2900)
}

function save(data, file) {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(data);
    a.download = file;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2500)
}

function lock(v) {
    busy = v;
    document.body.classList.toggle('busy', v);
    $('status').textContent = v ? '● Обработка…' : processed ? '● После обработки' : '● Оригинал'
}
async function request(action, file, settings) {
    const data = new FormData();
    data.append('track', file, 'audio');
    if (settings) data.append('settings', JSON.stringify(settings));
    const res = await fetch('/api/' + action, {
        method: 'POST',
        headers: {
            'X-Signal': 'local'
        },
        body: data
    });
    if (!res.ok) throw Error((await res.json()).error || 'Ошибка обработки');
    return action === 'render' ? res.blob() : res.json()
}

function switchSound(blob, preview) {
    audio.pause();
    if (audio.src.startsWith('blob:')) URL.revokeObjectURL(audio.src);
    audio.src = URL.createObjectURL(blob);
    processed = preview;
    $('listen').textContent = preview ? 'Вернуться к оригиналу' : 'Слушать обработку';
    $('status').textContent = preview ? '● После обработки' : '● Оригинал';
    audio.playbackRate = parseFloat($('rate').value)
}

function original() {
    if (processed) {
        switchSound(source, false);
        audio.currentTime = start
    }
}

function draw() {
    if (!report) return;
    let c = $('wave'),
        w = c.width = c.clientWidth * 2,
        h = c.height = c.clientHeight * 2,
        g = c.getContext('2d');
    if (grid && displayBpm) {
        let j = 0;
        for (let t = report.beats[0] || 0; t < report.duration; t += 60 / displayBpm) {
            g.fillStyle = j++ % 4 ? '#ffffff18' : '#ffffff4d';
            g.fillRect(t / report.duration * w, 3, 2, h - 8)
        }
    }
    let n = Math.max(100, Math.floor(w / 6)),
        a = report.wave,
        max = Math.max(.00001, ...a);
    for (let i = 0; i < n; i++) {
        let peak = Math.max(...a.slice(Math.floor(a.length * i / n), Math.max(Math.floor(a.length * i / n) + 1, Math.floor(a.length * (i + 1) / n))));
        let v = Math.max(2, peak / max * (h - 26));
        g.fillStyle = 'hsl(' + (10 + 26 * i / n) + ' 100% ' + (60 + 9 * peak / max) + '%)';
        g.fillRect(i * w / n, (h - v) / 2, w / n * .74, v)
    }
    for (let m of marks) {
        let x = w * m.t / report.duration;
        g.fillStyle = '#a5ffe9';
        g.fillRect(x, 0, 3, h);
        g.fillRect(x, 0, 14, 14)
    }
}

function segment(a, b, seek = false) {
    if (!report) return;
    original();
    start = clamp(a, 0, report.duration - .05);
    end = clamp(b, start + .05, report.duration);
    $('start').value = +start.toFixed(3);
    $('end').value = +end.toFixed(3);
    $('area').style.left = 100 * start / report.duration + '%';
    $('area').style.width = 100 * (end - start) / report.duration + '%';
    $('area').hidden = start === 0 && end === report.duration;
    $('cut').textContent = (end - start).toFixed(2) + ' с · ' + report.sr + ' Гц · WAV 16 бит';
    if (seek || audio.currentTime < start || audio.currentTime > end) audio.currentTime = start
}

function reset() {
    if (!report) return;
    for (let k of eq) $(k).value = 0;
    for (let k of opts) $(k).checked = k === 'normalize';
    $('preset').selectedIndex = 0;
    updateKnobs();
    segment(0, report.duration, true)
}

function updateKnobs() {
    original();
    for (let k of eq) $('v' + k).textContent = $(k).value + (k === 'fade' ? ' с' : ' дБ')
}

function stats() {
    for (let k of ['key', 'peak', 'rms']) $(k).textContent = report[k] ?? '—';
    $('bpm').textContent = displayBpm || '—';
    $('meta').textContent = (report.sr / 1000) + ' кГц　/　' + (report.channels === 2 ? 'Стерео' : 'Моно') + '　/　' + clock(report.duration);
    $('duration').textContent = '/ ' + clock(report.duration);
    $('heat').src = 'data:image/png;base64,' + report.spectrum;
    $('freq').innerHTML = [report.top + ' Hz', Math.round(Math.sqrt(report.top * 32)) + ' Hz', '32 Hz'].map(v => '<span>' + v + '</span>').join('');
    $('scale').innerHTML = Array.from({
        length: 6
    }, (_, i) => '<span>' + clock(report.duration * i / 5).slice(0, 5) + '</span>').join('');
    let colors = ['#ff622a', '#b074ec', '#759bff'];
    $('band').innerHTML = report.bands.map((v, i) => '<div style="width:' + v + '%;background:' + colors[i] + '"></div>').join('');
    $('legend').innerHTML = report.bands.map((v, i) => '<span><i style="background:' + colors[i] + '"></i>' + ['Низ', 'Середина', 'Верх'][i] + ' ' + v.toFixed(1) + '%</span>').join('');
    $('clip').textContent = 'Кадры на пределе уровня · ' + report.clip;
    draw()
}
async function openTrack(file, name, demo) {
    if (busy) return;
    lock(true);
    audio.pause();
    try {
        if (!file) {
            const r = await fetch('/demo/' + demo);
            if (!r.ok) throw Error('Не удалось загрузить демо');
            file = await r.blob()
        }
        if (file.size > 30 * 1024 * 1024) throw Error('Файл больше 30 МБ');
        let result = await request('analyse', file);
        report = result;
        source = file;
        marks = [];
        cached = null;
        beatFactor = 1;
        displayBpm = report.bpm;
        $('track').textContent = name;
        $('demo').value = demo;
        switchSound(file, false);
        reset();
        stats();
        showMarks()
    } catch (err) {
        toast(err.message)
    } finally {
        lock(false)
    }
}

function demo(n) {
    openTrack(null, ['Night Transit', 'Soft Focus'][+n], n)
}
$('demo').onchange = e => demo(e.target.value);
$('open').onclick = () => $('file').click();

function upload(f) {
    if (f) openTrack(f, f.name.replace(/\.[^.]*$/, ''), 'custom')
}
$('file').onchange = e => {
    upload(e.target.files[0]);
    e.target.value = ''
};
window.ondragover = e => {
    e.preventDefault();
    $('drop').hidden = false
};
window.ondragleave = e => {
    if (!e.relatedTarget) $('drop').hidden = true
};
window.ondrop = e => {
    e.preventDefault();
    $('drop').hidden = true;
    upload(e.dataTransfer.files[0])
};
for (let [i, k] of eq.entries()) {
    let l = document.createElement('label');
    l.innerHTML = '<span class="between">' + ['Низ', 'Середина', 'Верх', 'Плавные края'][i] + '<output id="v' + k + '"></output></span>';
    let r = document.createElement('input');
    Object.assign(r, {
        type: 'range',
        min: i === 3 ? 0 : -12,
        max: i === 3 ? 3 : 12,
        step: i === 3 ? .05 : .5,
        value: 0,
        id: k
    });
    r.oninput = () => {
        if (i !== 3) $('preset').selectedIndex = 5;
        updateKnobs()
    };
    l.append(r);
    $('controls').append(l)
}
for (let k of opts) $(k).onchange = original;
$('preset').onchange = () => {
    const p = [
        [0, 0, 0],
        [6, -1, 1],
        [-4, 4, 2],
        [0, -1, 5],
        [-12, 5, -12]
    ][$('preset').selectedIndex];
    p.forEach((v, i) => $(eq[i]).value = v);
    updateKnobs()
};

function settings() {
    return {
        start,
        end,
        ...Object.fromEntries(eq.map(k => [k, +$(k).value])),
        ...Object.fromEntries(opts.map(k => [k, $(k).checked]))
    }
}
async function render(play) {
    if (!report || busy) return;
    if (play && processed) {
        original();
        return
    }
    lock(true);
    try {
        let params = settings(),
            k = JSON.stringify(params);
        if (!cached || k !== cacheKey) {
            cached = await request('render', source, params);
            cacheKey = k
        }
        if (play) {
            switchSound(cached, true);
            await audio.play()
        } else save(cached, 'signal-master.wav')
    } catch (err) {
        toast(err.message)
    } finally {
        lock(false)
    }
}
$('listen').onclick = () => render(true);
$('export').onclick = () => render(false);
$('report').onclick = () => {
    if (!report) return;
    const {
        wave,
        spectrum,
        ...analysis
    } = report;
    save(new Blob([JSON.stringify({
        name: $('track').textContent,
        analysis,
        displayBpm,
        marks,
        settings: settings()
    }, null, 2)], {
        type: 'application/json'
    }), 'signal-report.json')
};

function showMarks() {
    const el = $('marks');
    el.replaceChildren();
    if (!marks.length) el.textContent = 'Добавьте метку в позиции воспроизведения.';
    marks.forEach((m, i) => {
        let row = document.createElement('div');
        row.className = 'row';
        let go = document.createElement('button');
        go.textContent = clock(m.t);
        go.onclick = () => {
            segment(0, report.duration);
            audio.currentTime = m.t
        };
        let text = document.createElement('span');
        text.textContent = m.name;
        let del = document.createElement('button');
        del.textContent = '×';
        del.onclick = () => {
            marks.splice(i, 1);
            showMarks()
        };
        row.append(go, text, del);
        el.append(row)
    });
    draw()
}

function position() {
    return processed ? ($('reverse').checked ? end - audio.currentTime : start + audio.currentTime) : audio.currentTime
}
$('marker').onclick = () => {
    if (!report) return;
    let t = position();
    const name = prompt('Название метки', 'Фрагмент ' + (marks.length + 1));
    if (!name?.trim()) return;
    marks.push({
        name: name.trim().slice(0, 100),
        t
    });
    marks.sort((a, b) => a.t - b.t);
    showMarks()
};
$('csv').onclick = () => {
    if (!marks.length) return toast('Сначала поставьте метку');
    save(new Blob(['\ufeffseconds;label\r\n' + marks.map(m => m.t.toFixed(3) + ';"' + m.name.replace(/^[=+@-]/, "'$&").replaceAll('"', '""') + '"').join('\r\n')]), 'markers.csv')
};

function at(e) {
    let b = scope.getBoundingClientRect();
    return clamp((e.clientX - b.left) / b.width, 0, 1) * report.duration
}
scope.onpointerdown = e => {
    if (!report) return;
    audio.pause();
    original();
    scope.setPointerCapture(e.pointerId);
    drag = at(e)
};
scope.onpointermove = e => {
    if (drag == null) return;
    let v = at(e);
    if (Math.abs(v - drag) > .05) segment(Math.min(drag, v), Math.max(drag, v), true)
};
scope.onpointerup = e => {
    if (drag == null) return;
    let v = at(e);
    if (Math.abs(v - drag) <= .05) {
        if (v < start || v > end) segment(0, report.duration);
        audio.currentTime = v
    }
    drag = null
};
scope.onpointercancel = () => drag = null;
$('start').onchange = $('end').onchange = () => segment(+$('start').value, +$('end').value, true);
$('clear').onclick = () => segment(0, report.duration, true);
$('reset').onclick = reset;
$('scheme').onclick = () => document.body.classList.toggle('dark');
$('beats').onclick = () => {
    grid = !grid;
    $('beats').setAttribute('aria-pressed', grid);
    draw()
};

function tempo(f) {
    if (!report.bpm) return toast('Устойчивый темп не найден');
    beatFactor = clamp(beatFactor * f, .5, 2);
    displayBpm = report.bpm * beatFactor;
    $('bpm').textContent = displayBpm;
    draw()
}
$('half').onclick = () => tempo(.5);
$('double').onclick = () => tempo(2);
$('loop').onclick = () => {
    loop = !loop;
    $('loop').setAttribute('aria-pressed', loop)
};
$('back').onclick = () => audio.currentTime = processed ? 0 : start;
$('vol').oninput = e => audio.volume = +e.target.value;
audio.volume = .5;
$('rate').onchange = e => audio.playbackRate = parseFloat(e.target.value);
$('play').onclick = () => {
    if (!source) return;
    if (!audio.paused) return audio.pause();
    if (!processed && (audio.currentTime >= end - .01 || audio.currentTime < start)) audio.currentTime = start;
    audio.play().catch(e => toast(e.message))
};
audio.onplay = () => $('play').textContent = 'Ⅱ';
audio.onpause = () => $('play').textContent = '▶';
audio.onended = () => {
    if (loop) {
        audio.currentTime = processed ? 0 : start;
        audio.play()
    }
};

function frame() {
    if (report) {
        if (!audio.paused && !processed && audio.currentTime >= end) {
            if (!loop) audio.pause();
            audio.currentTime = start
        }
        let t = position();
        $('cursor').style.left = 100 * t / report.duration + '%';
        $('time').textContent = clock(t)
    }
    requestAnimationFrame(frame)
}
window.onresize = draw;
window.onkeydown = e => {
    if (e.code === 'Space' && !['BUTTON', 'INPUT', 'SELECT'].includes(document.activeElement.tagName)) {
        e.preventDefault();
        $('play').click()
    }
};
frame();
demo('0');

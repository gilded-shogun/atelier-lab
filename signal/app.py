"""Local audio workstation. No persistent storage or third-party requests."""

import os
import io
import json
import threading
import webbrowser
from functools import lru_cache
import soundfile
from flask import Flask, request, send_file, jsonify
from waitress import serve
from audio_engine import analyse, read_audio, processing, wav
from music import demo

app = Flask(__name__)
app.config.update(
    MAX_CONTENT_LENGTH=32 * 1024**2, TRUSTED_HOSTS=["127.0.0.1", "localhost"]
)
slots = threading.BoundedSemaphore(2)


@lru_cache(maxsize=2)
def sample(i):
    return demo(i)


@app.after_request
def headers(r):
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
    )
    return r


@app.get("/")
def home():
    return app.send_static_file("index.html")


@app.get("/demo/<int:i>")
def track(i):
    if i not in (0, 1):
        return jsonify(error="Нет такого трека"), 404
    return send_file(io.BytesIO(sample(i)), mimetype="audio/wav")


@app.errorhandler(413)
def too_large(e):
    return jsonify(error="Максимум 30 МБ на файл."), 413


@app.post("/api/<action>")
def api(action):
    if request.headers.get("X-Signal") != "local" or (
        request.origin and request.origin != request.host_url.rstrip("/")
    ):
        return jsonify(error="Откройте локальный интерфейс."), 403
    if not slots.acquire(False):
        return jsonify(error="Идёт обработка. Повторите через несколько секунд."), 429
    try:
        if action not in ("analyse", "render"):
            return jsonify(error="Неизвестный метод"), 404
        file = request.files.get("track")
        if not file:
            raise ValueError("Укажите аудиофайл.")
        x, sr = read_audio(file.read())
        if action == "analyse":
            return jsonify(analyse(x, sr))
        settings = json.loads(request.form.get("settings", "{}"))
        if not isinstance(settings, dict):
            raise ValueError("Проверьте параметры.")
        out = processing(x, sr, settings)
        return send_file(
            io.BytesIO(wav(out, sr)), mimetype="audio/wav", download_name="signal.wav"
        )
    except (soundfile.SoundFileError, TypeError, OverflowError, RuntimeError):
        return jsonify(error="Не удалось декодировать файл или параметры."), 400
    except ValueError as exc:
        return jsonify(error=str(exc)[:160]), 400
    finally:
        slots.release()


if __name__ == "__main__":
    port = int(os.environ.get("SIGNAL_PORT", 8876))
    url = f"http://127.0.0.1:{port}"
    print(url, flush=True)
    if os.environ.get("SIGNAL_OPEN", "1") == "1":
        threading.Timer(1, lambda: webbrowser.open(url)).start()
    serve(
        app, host="127.0.0.1", port=port, threads=6, max_request_body_size=34 * 1024**2
    )

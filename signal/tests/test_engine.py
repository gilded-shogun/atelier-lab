import io
import unittest
import numpy as np
from audio_engine import analyse, read_audio, processing
from app import app, sample


class Studio(unittest.TestCase):
    def test_tempo(self):
        for i, bpm in enumerate([120, 96]):
            self.assertEqual(analyse(*read_audio(sample(i)))["bpm"], bpm)

    def test_edit(self):
        x = np.ones((16000, 2), dtype="f") * 0.2
        y = processing(
            x,
            16000,
            dict(start=0.25, end=0.75, mono=True, fade=0.1, low=4, normalize=True),
        )
        self.assertEqual(y.shape, (8000, 1))
        self.assertAlmostEqual(float(abs(y).max()), 10 ** (-1 / 20), places=5)
        self.assertEqual(float(y[0, 0]), 0)

    def test_silence(self):
        self.assertLess(analyse(np.zeros((16000, 1), "f"), 16000)["peak"], -90)

    def test_invalid_cut(self):
        with self.assertRaises(ValueError):
            processing(np.zeros((8000, 1)), 8000, dict(end=0.01))

    def test_origin(self):
        self.assertEqual(
            app.test_client()
            .post(
                "/api/render",
                headers={"Origin": "https://example.org", "X-Signal": "local"},
            )
            .status_code,
            403,
        )

    def test_bad_upload(self):
        r = app.test_client().post(
            "/api/analyse",
            headers={"X-Signal": "local"},
            data={"track": (io.BytesIO(b"bad"), "bad.wav")},
        )
        self.assertEqual(r.status_code, 400)

import json
import tempfile
import threading
from io import BytesIO
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

from PIL import Image, ImageDraw
from flask import Response

from app.media.framing import FrameCache, attach_frame, contrast_region, detect, face_region


def image_bytes(size=(160, 90), color="gray"):
    stream = BytesIO()
    Image.new("RGB", size, color).save(stream, "JPEG")
    return stream.getvalue()


class SmartFramingTest(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cache = FrameCache(Path(tmp.name) / "frames.sqlite3", "http://ml:3003")
        self.addCleanup(self.cache._worker.shutdown)

    def test_group_bounds_ignore_background_faces_and_weak_hits(self):
        answer = {"imageWidth": 1000, "imageHeight": 500, "facial-recognition": {
            "boxes": [[120, 300, 210, 390], [620, 80, 700, 160], [0, 0, 20, 23], [750, 0, 940, 220]],
            "scores": [.83, .9, .92, .57]}}
        self.assertEqual(face_region(answer), [.07, .06, .75, .86])
        answer["facial-recognition"]["scores"] = [0] * 4
        self.assertIsNone(face_region(answer))
        answer["facial-recognition"] = {"boxes": [[230, -140, 720, 410]], "scores": [.61]}
        self.assertEqual(face_region(answer), [.18, 0, .77, .9])

    def test_detection_only_sends_preview_without_credentials_or_redirects(self):
        with patch("app.media.framing.requests.Session") as session:
            client = session.return_value.__enter__.return_value
            client.post.return_value = Mock(status_code=200, json=lambda: {
                "imageWidth": 200, "imageHeight": 100, "facial-recognition": {"boxes": [], "scores": []}})
            self.assertIsNone(detect(Image.new("RGB", (200, 100)), "http://ml:3003/"))
            self.assertFalse(client.trust_env)
            self.assertEqual(client.post.call_args.args, ("http://ml:3003/predict",))
            args = client.post.call_args.kwargs
            self.assertFalse(args["allow_redirects"])
            self.assertEqual(set(json.loads(args["data"]["entries"])["facial-recognition"]), {"detection"})

    def test_nonblocking_and_deduplicated_with_persistent_results(self):
        started, release = threading.Event(), threading.Event()
        box = [.25, .1, .7, .9]

        def sample(*_):
            started.set()
            release.wait(3)
            return box

        data = image_bytes()
        with patch("app.media.framing.detect", side_effect=sample) as inference, \
                patch("app.media.framing.frame_cache", return_value=self.cache):
            self.assertIsNone(self.cache.lookup(data))
            self.assertTrue(started.wait(2))
            response = attach_frame(Response(data), data)
            self.assertNotIn("X-Row9-Frame", response.headers)
            self.assertEqual(response.data, data)
            release.set()
            self.cache._worker.submit(lambda: None).result(timeout=3)
            ready = attach_frame(Response(data), data)
            self.assertEqual(json.loads(ready.headers["X-Row9-Frame"]), box)
            self.assertEqual(ready.data, data)
            self.assertIn("private", ready.headers["Cache-Control"])
            inference.assert_called_once()
            other = FrameCache(self.cache.path, self.cache.endpoint)
            self.addCleanup(other._worker.shutdown)
            self.assertEqual(other.lookup(data), box)
            self.assertIsNone(other.lookup(image_bytes(color="white")))
            other._worker.shutdown()

    def test_no_face_fallback_and_offline_detector(self):
        photo = Image.new("RGB", (480, 280), "black")
        draw = ImageDraw.Draw(photo)
        for x in range(330, 450, 17):
            draw.line((x, 20, x, 140), fill="white", width=6)
        l, t, r, b = contrast_region(photo)
        self.assertGreater(l + r, 1)
        self.assertLess(t + b, 1)
        with patch("app.media.framing.detect", side_effect=ValueError) as ml:
            for data in [b"broken", image_bytes((90, 160)), image_bytes(), image_bytes(color="white")]:
                self.assertIsNone(self.cache.lookup(data))
            self.cache._worker.submit(lambda: None).result(timeout=3)
            self.assertEqual(self.cache.lookup(image_bytes()), [0, 0, 1, 1])
            ml.assert_called_once()

    def test_storage_failure_does_not_break_images(self):
        with patch("app.media.framing.frame_cache", side_effect=OSError):
            self.assertEqual(attach_frame(Response(b"still"), b"still").data, b"still")

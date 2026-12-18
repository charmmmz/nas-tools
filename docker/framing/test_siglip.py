"""Run in the optional worker environment, with no model download."""
import os
import socket
import unittest
from unittest.mock import Mock

try:
    import numpy as np
    from server import FrameRequest
    from siglip import SiglipFramer, load_correction, subject_region
except ModuleNotFoundError as exc:
    if exc.name not in ("numpy", "onnx", "onnxruntime", "scipy"):
        raise
    raise unittest.SkipTest("Requires the optional framing worker dependencies") from exc


class SiglipTest(unittest.TestCase):
    def test_persistent_attention_peaks_do_not_dominate_the_subject(self):
        calibration = load_correction()
        for grid in calibration.values():
            self.assertEqual(grid.shape, (24, 24))
            self.assertTrue(np.all((0 < grid) & (grid <= 1)))
        # A persistent left-edge response, plus a real subject at the top right.
        impact = 1 / calibration["impact"]
        focus = 1 / calibration["attention"]
        impact[3:8, 16:21] *= 3
        focus[3:8, 16:21] *= 3
        core = subject_region(impact, focus, calibration, True)
        scene = subject_region(impact, focus, calibration, False)
        self.assertGreater(core[0], .5)
        self.assertLess(core[3], .5)
        self.assertGreater(scene[2] - scene[0], core[2] - core[0])
        self.assertGreater(scene[3] - scene[1], core[3] - core[1])

    def test_invalid_features_are_rejected(self):
        for value in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                subject_region(np.full((24, 24), value), np.ones((24, 24)), load_correction(), False)

    def test_short_requests_never_reach_inference(self):
        server = Mock()
        for body in (b"R9F1\x00partial", b"R9F1\x02", b"R9F0\x01"):
            client, request = socket.socketpair()
            with client, request:
                client.sendall(body)
                client.shutdown(socket.SHUT_WR)
                FrameRequest(request, None, server)
        server.framer.region.assert_not_called()

    @unittest.skipUnless(os.getenv("ROW9_SIGLIP_VISUAL_DIR"), "Optional local model fixture")
    def test_visual_export_with_local_weights(self):
        model = SiglipFramer(os.environ["ROW9_SIGLIP_VISUAL_DIR"])
        rgb = np.zeros((384, 384, 3), dtype=np.uint8)
        rgb[80:240, 96:256] = (229, 92, 62)
        left, top, right, bottom = model.region(rgb.tobytes(), False)
        self.assertTrue(0 <= left < right <= 1 and 0 <= top < bottom <= 1)

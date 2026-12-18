"""Analyze requested stills away from the HTTP path. Persist geometry only."""
import hashlib
import json
import logging
import os
import socket
import sqlite3
import struct
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from functools import lru_cache
from io import BytesIO
from math import isfinite
from pathlib import Path
from threading import Lock

import requests
from PIL import Image, ImageOps

log = logging.getLogger(__name__)
_VERSION = "v1"
_MAX_IMAGE = 8 * 1024 * 1024


def _box(left, top, right, bottom):
    return [round(max(0., min(1., v)), 5) for v in (left, top, right, bottom)]


def face_region(result):
    """Keep a group together, ignoring very small bystanders and weak matches."""
    w, h = result["imageWidth"], result["imageHeight"]
    if w <= 0 or h <= 0:
        return None
    faces = result["facial-recognition"]
    boxes = []
    for rect, score in zip(faces["boxes"], faces["scores"], strict=True):
        x, y, u, v = rect
        if not all(map(isfinite, (x, y, u, v, score))):
            continue
        box = _box(x / w, y / h, u / w, v / h)
        width, height = box[2] - box[0], box[3] - box[1]
        # A close-up cut off by the original frame can score lower than a distant face.
        threshold = .55 if width >= .25 and height >= .45 else .65
        if score >= threshold and width >= .035 and height >= .065:
            boxes.append(box)
    if not boxes:
        return None
    tallest = max(b[3] - b[1] for b in boxes)
    selected = [b for b in boxes if b[3] - b[1] >= .35 * tallest]
    return _box(min(b[0] for b in selected) - .05, min(b[1] for b in selected) - .10,
                max(b[2] for b in selected) + .05, max(b[3] for b in selected) + .08)


def contrast_region(image):
    """Estimate visual mass from local contrast. Percentiles suppress isolated edges."""
    gray = image.convert("L").resize((48, 28))
    pixels = gray.load()
    columns, rows = [0] * 48, [0] * 28
    for y in range(1, 27):
        for x in range(1, 47):
            dx = abs(pixels[x + 1, y] - pixels[x - 1, y])
            dy = abs(pixels[x, y + 1] - pixels[x, y - 1])
            weight = max(0, dx + dy - 12)
            columns[x] += weight
            rows[y] += weight
    if sum(rows) < 1200:
        return [0, 0, 1, 1]

    def span(weights):
        total = sum(weights)
        start, end = 0, 1
        mass = 0
        for i, weight in enumerate(weights):
            mass += weight
            if mass < total * .10:
                start = (i + 1) / len(weights)
            if mass >= total * .90:
                end = (i + 1) / len(weights)
                break
        half = max(.32, (end - start) / 2 + .04)
        center = min(1 - half, max(half, (start + end) / 2))
        return center - half, center + half

    x, u = span(columns)
    y, v = span(rows)
    return _box(x, y, u, v)


def detect(image, endpoint):
    preview = BytesIO()
    image.save(preview, "JPEG", quality=88)
    entries = {"facial-recognition": {
        "detection": {"modelName": "buffalo_l", "options": {"minScore": .55}}
    }}
    # Only a configured internal detector may receive a preview. Never follow redirects
    # or use the operator's outbound HTTP proxy for private artwork.
    with requests.Session() as client:
        client.trust_env = False
        response = client.post(endpoint.rstrip("/") + "/predict",
                               files={"image": ("still.jpg", preview.getvalue(), "image/jpeg")},
                               data={"entries": json.dumps(entries)}, timeout=(2, 12),
                               allow_redirects=False)
        if response.status_code != 200:
            raise ValueError("ML unavailable")
        return face_region(response.json())


def semantic_region(image, path, has_faces):
    """Exchange a fixed-size RGB preview and one normalized box on a local socket."""
    if not hasattr(socket, "AF_UNIX"):
        raise OSError("Unix sockets unavailable")
    preview = image.resize((384, 384), Image.Resampling.BICUBIC)
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(6)
        client.connect(path)
        client.sendall(b"R9F1" + bytes([has_faces]) + preview.tobytes())
        with client.makefile("rb") as stream:
            box = struct.unpack("!4f", stream.read(16))
    if not (0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1):
        raise ValueError("Invalid semantic region")
    return box


def hybrid_region(base, subject, has_faces):
    """Preserve the entire padded face group. Without faces, retain some scene context."""
    if not has_faces:
        return _box(*(0.75 * s + 0.25 * a for a, s in zip(base, subject, strict=True)))

    result = list(base)
    for i in (0, 1):
        before = max(0, base[i] - subject[i])
        after = max(0, subject[i + 2] - base[i + 2])
        # Cap total expansion per axis so peripheral detail can't dwarf the faces.
        factor = .22 / max(.22, before + after)
        result[i] -= before * factor
        result[i + 2] += after * factor
    return _box(*result)


class FrameCache:
    def __init__(self, path, endpoint="", framing_socket=""):
        self.path = Path(path)
        self.endpoint = endpoint
        self.framing_socket = framing_socket
        self._profile = "hybrid-v1" if framing_socket else _VERSION
        self._lock = Lock()
        self._pending = set()
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="still-focus")
        self._retry_after = 0
        self._semantic_retry_after = 0

    def _open(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=.02)
        db.execute("CREATE TABLE IF NOT EXISTS framing (digest TEXT PRIMARY KEY, region TEXT, expires INTEGER)")
        db.execute("CREATE INDEX IF NOT EXISTS framing_expiry ON framing(expires)")
        return db

    def lookup(self, data):
        if not data or len(data) > _MAX_IMAGE:
            return None
        digest = hashlib.sha256(data).hexdigest()
        key = f"{self._profile}:{bool(self.endpoint)}:{digest}"
        with self._lock:
            if key in self._pending:
                return None
            with closing(self._open()) as db:
                hit = db.execute("SELECT region FROM framing WHERE digest=? AND expires>?",
                                 (key, time.time())).fetchone()
            if hit:
                return json.loads(hit[0])
            if len(self._pending) < 12:
                self._pending.add(key)
                try:
                    self._worker.submit(self._analyze, key, data)
                except RuntimeError:
                    self._pending.discard(key)
        return None

    def _analyze(self, key, data):
        try:
            with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP", "AVIF")) as source:
                if source.width <= source.height or source.width * source.height > 24_000_000:
                    return
                source.thumbnail((780, 780))
                image = ImageOps.exif_transpose(source).convert("RGB")
            if image.width <= image.height:
                return
            faces = None
            now = int(time.time())
            degraded = False
            if self.endpoint:
                if time.monotonic() < self._retry_after:
                    degraded = True
                else:
                    try:
                        faces = detect(image, self.endpoint)
                    except (requests.RequestException, KeyError, ValueError, TypeError, ArithmeticError):
                        self._retry_after = time.monotonic() + 60
                        degraded = True
                        log.warning("Row 9: 人脸检测不可用，暂用本地取景")
            region = faces or contrast_region(image)
            # A failed detector is different from a successful scan without faces.
            if self.framing_socket and not degraded:
                if time.monotonic() < self._semantic_retry_after:
                    degraded = True
                else:
                    try:
                        subject = semantic_region(image, self.framing_socket, bool(faces))
                        region = hybrid_region(region, subject, bool(faces))
                    except (OSError, ValueError, struct.error) as exc:
                        self._semantic_retry_after = time.monotonic() + 60
                        degraded = True
                        log.warning("Row 9: 语义取景不可用，暂用人脸或对比度取景 (%s)", type(exc).__name__)
            ttl = 300 if degraded else 90 * 86400
            with closing(self._open()) as db, db:
                db.execute("DELETE FROM framing WHERE expires<=?", (now,))
                db.execute("INSERT OR REPLACE INTO framing VALUES (?,?,?)",
                           (key, json.dumps(region), now + ttl))
        except Exception as error:
            log.debug("Row 9: 跳过剧照取景 (%s)", type(error).__name__)
        finally:
            with self._lock:
                self._pending.discard(key)


@lru_cache(maxsize=1)
def frame_cache():
    from config import Config
    return FrameCache(Path(Config().get_config_path()) / "cache" / "framing.sqlite3",
                      os.getenv("ROW9_IMMICH_ML_URL", "").strip(),
                      os.getenv("ROW9_FRAMING_SOCKET", "").strip())


def attach_frame(response, data):
    """Return the original bytes even on a cold cache, storage failure or older ML service."""
    response.headers["Cache-Control"] = "private, no-store"
    try:
        region = frame_cache().lookup(data)
        if region:
            response.headers["X-Row9-Frame"] = json.dumps(region, separators=(",", ":"))
            response.headers["Cache-Control"] = "private, max-age=300"
    except Exception as error:
        log.debug("Row 9: 无法读取取景缓存 (%s)", type(error).__name__)
    return response

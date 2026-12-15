"""Offline restore. This module must not import configuration or open the application DB."""

import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from zipfile import ZipFile
from ruamel.yaml import YAML

PENDING = ".row9-restore.json"
MAX_UPLOAD = 128 * 1024 * 1024


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def unpack(path, folder):
    with ZipFile(path) as z:
        names = z.namelist()
        if not (
            {"config.yaml", "user.db"} <= set(names) <= {"user.db", "config.yaml", "default-category.yaml"}
        ) or len(set(names)) != len(names):
            raise ValueError("备份清单无效")
        if any(
            i.file_size > (1024 * 1024 * 1024 if i.filename == "user.db" else 8 * 1024 * 1024)
            or (i.external_attr >> 16) & 0o170000 == 0o120000
            for i in z.infolist()
        ):
            raise ValueError("备份包含过大文件或链接")
        for name in names:
            with z.open(name) as source, (folder / name).open("xb") as dest:
                shutil.copyfileobj(source, dest)
    config = YAML(typ="safe").load((folder / "config.yaml").read_text(encoding="utf-8"))
    if not isinstance(config, dict) or not isinstance(config.get("app"), dict):
        raise ValueError("配置格式无效")
    with closing(sqlite3.connect((folder / "user.db").as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if (
            db.execute("PRAGMA quick_check").fetchone() != ("ok",)
            or not db.execute(
                "select 1 from sqlite_master where type='table' and name='CONFIG_USERS'"
            ).fetchone()
        ):
            raise ValueError("用户数据库不完整")
    return names


def apply_pending(config):
    config = Path(config).absolute()
    base = config.parent
    request = base / PENDING
    if not request.is_file() or request.is_symlink():
        return False
    job = json.loads(request.read_text())
    root = base / "backup_file"
    if root.is_symlink() or config.is_symlink():
        raise ValueError("恢复目录无效")
    for key in ("source", "rollback"):
        name, checksum = job[key]
        if not re.fullmatch(r"(?:bk_\d{14}|row9_\d{14}_[a-f0-9]{10})\.zip", name):
            raise ValueError("备份名无效")
        p = root / name
        if p.is_symlink() or digest(p) != checksum:
            raise ValueError("恢复文件已变化")
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        stage = Path(tmp)
        names = unpack(root / job["source"][0], stage)
        targets = {n: (config if n == "config.yaml" else base / n) for n in names}
        targets.update({f"user.db{s}": base / ("user.db" + s) for s in ("-wal", "-shm", "-journal")})
        if any(p.is_symlink() or (p.exists() and not p.is_file()) for p in targets.values()):
            raise ValueError("恢复目标无效")
        saved = {}
        installed = []
        try:
            for key, path in targets.items():
                if path.exists():
                    old = stage / (key + ".old")
                    os.replace(path, old)
                    saved[path] = old
                if key in names:
                    os.chmod(stage / key, 0o600)
                    os.replace(stage / key, path)
                    installed.append(path)
            request.unlink()
        except Exception:
            for path in installed:
                path.unlink(missing_ok=True)
            for path, old in saved.items():
                os.replace(old, path)
            raise
    return True

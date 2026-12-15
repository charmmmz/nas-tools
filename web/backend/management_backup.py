"""Create local backups from SQLite's consistent snapshot; never write to the live database."""
import hashlib
import os
import re
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime
from pathlib import Path
from threading import Lock
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from flask import send_file

from config import Config
from web.backend.management import ManagementError

_lock = Lock()
_name = re.compile(r"(?:bk_\d{14}|row9_\d{14}_[a-f0-9]{10})\.zip")


def _root():
    root = Path(Config().get_config_path()).resolve() / "backup_file"
    if root.is_symlink():
        raise ManagementError("备份目录不可用", 409)
    return root


def _file(name):
    if not _name.fullmatch(name):
        raise ManagementError("无效的备份文件名")
    path = _root() / name
    if path.is_symlink() or not path.is_file():
        raise ManagementError("备份不存在", 404)
    return path


def archives():
    root = _root()
    if not root.exists():
        return []
    backups = []
    for path in root.iterdir():
        if _name.fullmatch(path.name) and not path.is_symlink() and path.is_file():
            stat = path.stat()
            backups.append({"id": path.name, "size": stat.st_size,
                            "name": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                            "detail": "原版备份" if path.name.startswith("bk_") else "配置与用户数据库"})
    return sorted(backups, key=lambda row: row["name"], reverse=True)


def _digest(path):
    hash_value = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            hash_value.update(chunk)
    return hash_value.hexdigest()


def verify(name):
    path = _file(name)
    with ZipFile(path) as archive:
        files = archive.namelist()
        if (len(set(files)) != len(files) or not {"user.db", "config.yaml"}.issubset(files)
                or not set(files).issubset({"user.db", "config.yaml", "default-category.yaml"})
                or archive.testzip()):
            raise ManagementError("备份内容不完整", 409)
    checksum = _digest(path)
    saved = path.with_suffix(".sha256")
    if name.startswith("row9_"):
        if saved.is_symlink() or not saved.is_file() or saved.read_text().strip() != checksum:
            raise ManagementError("备份校验值不匹配", 409)
    return {"message": "文件清单与校验值一致" if name.startswith("row9_") else "原版压缩包内容完整，未附原始校验值",
            "checksum": checksum, "files": files}


def download(name):
    verify(name)
    return send_file(_file(name), as_attachment=True, mimetype="application/zip")


def create():
    root = _root()
    if not _lock.acquire(blocking=False):
        raise ManagementError("正在生成备份，请稍后再试", 409)
    try:
        root.mkdir(mode=0o700, exist_ok=True)
        base = root.parent
        db = base / "user.db"
        if not db.is_file() or db.is_symlink():
            raise ManagementError("数据库不可用", 409)
        target = root / ("row9_" + datetime.now().strftime("%Y%m%d%H%M%S") + "_" + uuid4().hex[:10] + ".zip")
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            backup = Path(tmp) / "user.db"
            with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as source:
                with closing(sqlite3.connect(backup)) as destination:
                    source.backup(destination)
                    if destination.execute("PRAGMA quick_check").fetchone() != ("ok",):
                        raise ManagementError("用户数据库快照未通过完整性检查", 409)
            zipped = Path(tmp) / "snapshot.zip"
            with ZipFile(zipped, mode="x", compression=ZIP_DEFLATED) as archive:
                archive.write(backup, "user.db")
                archive.write(os.environ["NASTOOL_CONFIG"], "config.yaml")
                category = base / "default-category.yaml"
                if category.is_file() and not category.is_symlink():
                    archive.write(category, category.name)
            zipped.chmod(0o600)
            checksum = _digest(zipped)
            with target.with_suffix(".sha256").open("x") as record:
                record.write(checksum)
            zipped.replace(target)
        return {"message": "已创建本地备份", "checksum": checksum, "id": target.name}
    finally:
        _lock.release()

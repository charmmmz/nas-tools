"""Reconcile legacy unidentified files with the personal activity inbox."""
import json
import os
import re
import time
from collections import defaultdict
from pathlib import Path

from sqlalchemy.orm import Session

from app.activity import ACTIVE, DIRECTORY, Task, apply_hash_media, media_fields
from app.db.models import TRANSFERUNKNOWN
from app.download_media_identity import tmdb_key
from app.library_specs import resolution
from config import Config, RMT_MEDIAEXT


def directory_conflict(store, movie, source, old):
    """A directory watcher can encounter a collision without a downloader activity."""
    from app.activity_monitor import conflict_info
    media = media_fields(movie, False)
    if not media["tmdbid"].isdigit() or media["type"] != "MOV":
        return
    info = conflict_info(source, old, media["resolution"])
    if not info:
        return
    path = Path(info["source"])
    with store.writer() as db:
        # Never claim another account's torrent, or reopen the same skipped issue on a rescan.
        origins = [str(p) for p in (path, *path.parents)]
        if db.query(Task.id).filter(Task.source.in_(origins)).first():
            return
        task = Task(owner=DIRECTORY, created=int(time.time()), source=str(path),
                    media=json.dumps(media, ensure_ascii=False), conflict=json.dumps(info))
        db.add(task)
        db.flush()
        store.append(db, task, "conflict", "目标文件已存在")


def _pending(db):
    rows = db.query(TRANSFERUNKNOWN).filter_by(STATE="N").order_by(TRANSFERUNKNOWN.ID).all()
    if not rows:
        return {}
    media = Config().get_config("media") or {}

    def paths(key):
        values = media.get(key) or []
        return {Path(p) for p in (values if isinstance(values, list) else [values]) if p}

    movies = paths("movie_path")
    series = (paths("tv_path") | paths("anime_path")) - movies
    # Do not stat media volumes during the scheduled poll. Check the actual file on open.
    pending = {}
    for row in rows:
        path = Path(row.PATH or "")
        ext = path.suffix.lower()
        if not path.is_absolute() or ext not in RMT_MEDIAEXT or ext in (".iso", ".strm"):
            continue
        # A legacy row does not carry a media type. Leave recognizable episodes
        # and disc contents in the file manager, outside the movie picker.
        dest = Path(row.DEST or "")
        library = next((p for p in (dest, *dest.parents) if p in movies or p in series), None)
        if (library in series or any(part.upper() in ("BDMV", "VIDEO_TS") for part in path.parts)
                or re.search(r"(?i)(?<![a-z0-9])s\d{1,2}e\d{1,4}(?!\d)", path.stem)):
            continue
        pending[row.PATH] = row
    return pending


def _changes(db):
    pending = _pending(db)
    for task in db.query(Task).filter(Task.state.in_(("identify", "conflict"))):
        media = json.loads(task.media)
        unknown = media.get("_unknown")
        if not unknown:
            continue
        row = pending.get(task.source)
        if row and unknown == row.ID:
            del pending[task.source]
            if task.state == "identify" and task.digest and (
                    not media.get("image") or not tmdb_key(media.get("type"), media.get("tmdbid"))):
                enriched = dict(media)
                apply_hash_media(db, task.digest, enriched)
                if enriched["type"] == "MOV" and enriched != media:
                    # An association can arrive after the directory notification.
                    yield task, row
        else:
            yield task, None

    # An interrupted copy is retryable. A live worker renews its lease while staging bytes.
    for task in db.query(Task).filter_by(state="copying"):
        lease = json.loads(task.media)["_copy"]
        pending.pop(task.source, None)
        if lease["at"] < time.time() - 600:
            yield task, None
    if not pending:
        return

    # Only an exact and unambiguous source can inherit a personal task. Never
    # turn another account's file inside a torrent directory into an admin item.
    paths = {str(parent) for path in pending for parent in Path(path).parents}
    paths.update(pending)
    index = defaultdict(list)
    paths = list(paths)
    for i in range(0, len(paths), 500):
        for task in db.query(Task).filter(Task.source.in_(paths[i:i + 500])):
            index[task.source].append(task)
    for path, row in pending.items():
        if any(index.get(str(p)) for p in Path(path).parents):
            continue
        matches = index.get(path, [])
        if not matches:
            yield None, row
            continue
        owners = {t.owner for t in matches}
        if len(owners) != 1 or any(t.state in ACTIVE + ("copying", "conflict") for t in matches):
            continue
        task = max(matches, key=lambda t: t.latest)
        media = json.loads(task.media)
        if task.state in ("complete", "transfer_error") and media.get("type") == "MOV" and not media.get("delivery"):
            yield task, row
        elif task.owner == DIRECTORY and task.state == "handled":
            yield None, row


def restore_copy(store, db, task, reason):
    media = json.loads(task.media)
    previous = media.pop("_copy")["state"]
    task.media = json.dumps(media, ensure_ascii=False)
    store.append(db, task, previous, reason)


def reconcile(store):
    with Session(store.engine) as db:
        if next(_changes(db), None) is None:
            return
    with store.writer() as db:
        for task, row in list(_changes(db)):
            if row is None:
                if task.state == "copying":
                    restore_copy(store, db, task, "复制中断，请重新核对")
                else:
                    store.append(db, task, "handled", "未识别记录已处理或移除")
                    task.unread = 0
                continue
            if task is None:
                task = Task(owner=DIRECTORY, created=int(time.time()), source=row.PATH)
                name = os.path.basename(row.PATH)
                media = {"type": "MOV", "title": name, "subscription": False, "tmdbid": "",
                         "resolution": resolution(name), "episode": ""}
                db.add(task)
            else:
                media = json.loads(task.media)
                apply_hash_media(db, task.digest, media)
                if media["type"] != "MOV":
                    continue
            media["_unknown"] = row.ID
            task.media = json.dumps(media, ensure_ascii=False)
            db.flush()
            store.append(db, task, "identify", "未能自动识别，请确认片名")

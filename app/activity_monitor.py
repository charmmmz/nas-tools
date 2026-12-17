"""Observe confirmed downloader and media-server state, independently of an open browser."""
import json
import os
import re
import stat
import time
from collections import defaultdict
from pathlib import Path

from sqlalchemy.orm import Session

from app.activity import ACTIVE, ActivityLog, Event, Task, hash_media, media_fields, optional
from app.db.models import DownloadFileIdentity, DownloadOrder, TRANSFERHISTORY
from app.download_media_identity import info_hash, tmdb_key
from app.utils.types import DownloaderType


def _snapshot(client, kind, ids):
    if not client or not ids:
        return {}
    qt = kind == DownloaderType.QB.value
    if qt:
        rows, failed = client.get_torrents(ids=ids)
    else:
        # Transmission numeric IDs are recycled. Index only by the immutable hash.
        rows, failed = client.get_torrents()
    if failed:
        raise ConnectionError("下载器不可用")
    result = {}
    for row in rows:
        if qt:
            digest = row.get("hash", "").lower()
            if digest not in ids:
                continue
            code = row.get("state", "")
            added = row.get("added_on")
            value = float(row.get("progress") or 0)
            speed = row.get("dlspeed")
            path = row.get("content_path")
            if not path and row.get("save_path") and row.get("name"):
                path = os.path.join(row["save_path"], row["name"])
            if code in ("error", "missingFiles"):
                state = "download_error"
            elif value >= 1 and code in ("uploading", "stalledUP", "forcedUP", "pausedUP", "stoppedUP", "queuedUP"):
                state = "complete"
            elif code in ("pausedDL", "stoppedDL"):
                state = "paused"
            elif code == "queuedDL":
                state = "queued"
            elif code in ("downloading", "forcedDL", "metaDL", "forcedMetaDL", "stalledDL", "checkingDL"):
                state = "running"
            else:
                result[digest] = None
                continue  # Checking or moving: present, but no definitive state yet.
        else:
            digest = row.hashString.lower()
            if digest not in ids:
                continue
            value, added, speed = row.get("percentDone", 0), row.get("addedDate"), row.get("rateDownload", 0)
            path = os.path.join(row.download_dir, row.name)
            if row.get("status") in (1, 2):
                result[digest] = None
                continue
            if row.get("error") == 3:
                state = "download_error"
            elif value >= 1:
                state = "complete"
            else:
                state = {0: "paused", 3: "queued"}.get(row.get("status"), "running")
        live = {"progress": min(100, max(0, round(value * 100, 1))),
                "speed": int(speed or 0), "at": int(time.time())}
        result[digest] = (state, added, client.get_replace_path(path) if path else None, live)
    return result


def _watch_matches(store, source):
    """Match the content path reported by the client, never a guessed release name."""
    roots = {str(p) for p in (source, *source.parents) if p.parent != p}
    with Session(store.engine) as db:
        jobs = db.query(Task).filter(
            Task.digest.isnot(None), Task.state.in_(ACTIVE + ("complete", "transfer_error", "identify")),
            Task.source.in_(roots) | (Task.source.is_(None) & Task.state.in_(ACTIVE))
        ).all()
    matches = set()
    pending = defaultdict(list)
    for job in jobs:
        media = json.loads(job.media)
        if not info_hash(job.digest) or media.get("delivery"):
            continue
        if job.source:
            matches.add((job.source, job.digest))
        elif tmdb_key(media.get("type"), media.get("tmdbid")):
            pending[job.client].append(job)
    # A small torrent can finish before the first scheduled progress update.
    for kind, tasks in pending.items():
        from app.downloader import Downloader
        snapshot = _snapshot(Downloader().activity_client(kind), kind, [t.digest for t in tasks])
        for task in tasks:
            row = snapshot.get(task.digest)
            if row and row[2] and (not row[1] or int(row[1]) >= task.created - 60):
                location = os.path.normpath(row[2])
                if location in roots:
                    matches.add((location, task.digest))
    from app.torrent_metadata import watch_matches
    return matches | watch_matches(roots)


@optional
def collection_identities(source, files, digest):
    """Never reuse the ID of one feature for another member of the same torrent."""
    store = ActivityLog()
    root = Path(source).absolute()
    if not digest:
        matches = _watch_matches(store, root)
        if len(matches) != 1:
            return
        location, digest = matches.pop()
        root = Path(location)
    digest = info_hash(digest)
    if not digest:
        return
    with Session(store.engine) as db:
        if hash_media(db, digest) != {}:
            return
        members = {row.path: row for row in db.query(DownloadFileIdentity).filter_by(digest=digest)}
    if not members:
        return
    found = {}
    for file in files:
        path = Path(file).absolute()
        if root not in path.parents:
            continue
        relative = path.relative_to(root).as_posix()
        rows = [members[key] for key in (relative, root.name + "/" + relative) if key in members]
        if len(rows) == 1 and path.stat().st_size == rows[0].size:
            found[file] = (rows[0].kind, rows[0].tmdbid)
    return found


@optional
def transfer_identity(path, digest=None):
    """Require an unambiguous torrent and a matching movie or TV identifier."""
    store = ActivityLog()
    root = os.path.abspath(path)
    if digest:
        digest = info_hash(digest)
        if not digest:
            return
    else:
        matches = _watch_matches(store, Path(root))
        if len(matches) != 1:
            return
        root, digest = matches.pop()
    with Session(store.engine) as db:
        saved = hash_media(db, digest)
        if saved is None:
            return
        # Older activity rows may predate the mapping. Conflicting IDs are ambiguous.
        keys = {(saved["type"], saved["tmdbid"])} if saved else set()
        for (raw,) in db.query(Task.media).filter(
                Task.digest == digest, Task.source == root,
                Task.state.in_(ACTIVE + ("complete", "transfer_error", "identify"))):
            media = json.loads(raw)
            key = tmdb_key(media.get("type"), media.get("tmdbid"))
            if key and not media.get("delivery"):
                keys.add(key)
        if len(keys) == 1:
            return (root, *keys.pop())


def _history(store, task):
    """Directory sync can finish between polls. Require both exact origin and media identity."""
    if not task.source:
        return
    media = json.loads(task.media)
    if not media["tmdbid"].isdigit():
        return
    folder, filename = os.path.split(task.source)
    since = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(task.created))
    with Session(store.engine) as db:
        rows = db.query(TRANSFERHISTORY).filter(
            TRANSFERHISTORY.DATE >= since, TRANSFERHISTORY.TMDBID == int(media["tmdbid"]),
            ((TRANSFERHISTORY.SOURCE_PATH == folder) & (TRANSFERHISTORY.SOURCE_FILENAME == filename))
            | (TRANSFERHISTORY.SOURCE_PATH == task.source)
        ).all()
        files = []
        for row in rows:
            if not row.DEST_FILENAME or not row.DEST_PATH or (row.TYPE == "电影") != (media["type"] == "MOV"):
                continue
            # A single episode in the directory is not evidence for a whole season.
            if media["type"] != "MOV" and (not media["episode"] or
                    (row.SEASON_EPISODE or "").replace(" ", "") != media["episode"]):
                continue
            files.append(os.path.join(row.DEST_PATH, row.DEST_FILENAME))
    if files:
        store.transfer(task.id, files)


def _matches_order(store, task, path):
    if not json.loads(task.media).get("delivery"):
        return True
    with Session(store.engine) as db:
        row = db.query(DownloadOrder).filter_by(task_id=task.id).first()
        return bool(row and path and os.path.normpath(path).startswith(row.directory + os.sep))


def monitor_client(store, client, kind, tasks):
    snapshot = _snapshot(client, kind, [t.digest for t in tasks])
    for task in tasks:
        info = snapshot.get(task.digest)
        if not info:
            if task.digest not in snapshot and time.time() - task.created > 120 and task.state in ACTIVE:
                store.observe(task.id, "missing")
            continue
        state, added, source, live = info
        if (added and int(added) < task.created - 60) or not _matches_order(store, task, source):
            store.observe(task.id, "unlinked")
            continue
        previous = json.loads(task.live or "{}")
        if (state == task.state or (state == "paused" and task.state == "awaiting")) and (
            live["progress"] == previous.get("progress") and live["speed"] == previous.get("speed")
            and task.source == source and time.time() - previous.get("at", 0) < 45
        ):
            continue
        if state != task.state or state in ACTIVE:
            store.observe(task.id, state, source, live if state in ACTIVE else None)


@optional
def monitor_activity():
    from app.downloader import Downloader
    from app.activity_review import reconcile
    store = ActivityLog()
    optional(reconcile)(store)
    by_client = defaultdict(list)
    with Session(store.engine) as db:
        # If a client timed out after accepting a request, reconcile the reserved
        # hash and per-task directory even if the browser never reconnects.
        pending = (Task.state == "manual") & Task.id.in_(db.query(DownloadOrder.task_id))
        for task in db.query(Task).filter(Task.state.in_(ACTIVE + ("missing", "download_error")) | pending,
                                          Task.digest.isnot(None)):
            if task.state in ACTIVE or time.time() - task.created < 3600:
                by_client[task.client].append(task)
        transfers = db.query(Task).join(Event, Task.latest == Event.id).filter(
            Task.state == "complete", Task.source.isnot(None), Event.time >= int(time.time()) - 86400
        ).all()
        stale = db.query(Task).filter(Task.state.in_(("manual", "match")),
                                      Task.created < int(time.time()) - 1800).all()
    for kind, tasks in by_client.items():
        client = Downloader().activity_client(kind)
        if client:
            for start in range(0, len(tasks), 100):
                optional(monitor_client)(store, client, kind, tasks[start:start + 100])
    for task in stale:
        store.submitted(task.id, False)
    for task in transfers:
        delivery = json.loads(task.media).get("delivery")
        if delivery == "save":
            continue
        if delivery == "link":
            from app.confirmed_download import finish_order
            optional(finish_order)(store, task, Downloader().filetransfer)
        else:
            optional(_history)(store, task)


@optional
def completed(client_type, jobs):
    """Capture the terminal state before a move can delete the torrent."""
    if not jobs:
        return
    store = ActivityLog()
    by_hash = {str(job.get("digest") or job.get("id")).lower(): job for job in jobs}
    with Session(store.engine) as db:
        tasks = db.query(Task).filter(Task.client == client_type.value, Task.digest.isnot(None),
                                      Task.state.in_(ACTIVE + ("missing", "download_error", "manual", "match"))).all()
    for task in tasks:
        job = by_hash.get(task.digest)
        if not job:
            continue
        if not job.get("added") or int(job["added"]) >= task.created - 60:
            store.observe(task.id, "complete", job["path"])


def same_file(local, remote):
    # A server mount may have a different prefix. Never accept a title/series alone.
    if not local or not remote:
        return False
    left, right = (p.replace("\\", "/").rstrip("/").split("/") for p in (local, remote))
    return len(left) >= 3 and len(right) >= 3 and left[-2:] == right[-2:]


def _fingerprint(path):
    info = os.stat(path, follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode) or os.path.realpath(path) != os.path.abspath(path):
        raise ValueError("文件已变更")
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]


def conflict_info(source, old, resolution):
    from config import RMT_MEDIAEXT
    source, old = os.path.abspath(source), os.path.abspath(old)
    a, b = _fingerprint(source), _fingerprint(old)
    suffix = os.path.splitext(source)[1]
    if suffix.lower() not in RMT_MEDIAEXT or a[:2] == b[:2] or a[0] != b[0]:
        return None
    quality = resolution if resolution in ("4K", "8K", "1080p", "720p") else "新版本"
    new = os.path.splitext(old)[0] + " - " + quality + suffix
    if os.path.lexists(new):
        return None
    return {"source": source, "old": old, "new": new, "before": [a, b],
            "oldSize": b[2], "newSize": a[2]}


@optional
def transferred(path, outputs, duplicates, failed, *, directory_movie=None, identified=None, digest=None):
    store = ActivityLog()
    with Session(store.engine) as db:
        query = db.query(Task).filter(Task.source == os.path.normpath(path),
                                      Task.state.in_(("complete", "transfer_error", "conflict", "identify")))
        if digest:
            query = query.filter(Task.digest == digest)
        matches = query.limit(2).all()
    if not matches and directory_movie and not failed and not outputs and len(duplicates) == 1:
        from app.activity_review import directory_conflict
        directory_conflict(store, directory_movie, *duplicates[0])
        return
    if len(matches) != 1:
        return
    task = matches[0]
    if duplicates and not failed and not outputs and len(duplicates) == 1:
        source, old = duplicates[0]
        try:
            info = conflict_info(source, old, json.loads(task.media)["resolution"])
        except (OSError, ValueError):
            info = None
        if info:
            store.transfer(task.id, conflict=info)
            return
    if failed or duplicates or not outputs:
        store.transfer(task.id, failure="文件已存在，请核对版本" if duplicates else "请核对识别结果和整理目录")
    else:
        store.transfer(task.id, files=outputs, identified=media_fields(identified, False) if identified else None)


@optional
def _notify_kept_movie(target):
    from app.mediaserver import MediaServer
    from app.utils.types import MediaServerType
    from config import Config

    config = Config().get_config("media") or {}
    if not config.get("refresh_mediaserver") or config.get("media_server") != "jellyfin":
        return
    roots = config.get("movie_path") or []
    roots = {Path(p) for p in ([roots] if isinstance(roots, str) else roots) if p}
    root = next((parent for parent in target.parents if parent in roots), None)
    if not root:
        return
    server = MediaServer()
    if server.get_type() == MediaServerType.JELLYFIN:
        server.refresh_library_by_items([{
            "target_path": str(root), "directory": str(target.parent), "filename": target.name,
        }])


def keep_both(store, task):
    """Only accept a recorded single-file conflict, with both inode identities unchanged."""
    if task.state != "conflict" or not task.conflict:
        return False
    info = json.loads(task.conflict)
    with store.writer() as db:
        current = db.get(Task, task.id)
        if current.latest != task.latest or current.conflict != task.conflict:
            return False
        if info != conflict_info(info["source"], info["old"], json.loads(task.media)["resolution"]):
            return False
        # Never replace a file. An existing destination fails atomically.
        os.link(info["source"], info["new"], follow_symlinks=False)
        current.files = json.dumps([info["new"]])
        current.conflict = None
        store.append(db, current, "sorted", "已保留两个版本")
    if json.loads(task.media).get("type") == "MOV":
        _notify_kept_movie(Path(info["new"]))
    return True


_DISC_MARKER = re.compile(r"(?<![a-z0-9])(?:cd|disc|disk)(\d{1,2})(?![a-z0-9])", re.I)


def _other_disc(first, target):
    """Only look up additional parts for a sibling of the indexed first disc."""
    if not first or not target:
        return False
    first = Path(first.replace("\\", "/"))
    target = Path(target.replace("\\", "/"))
    main = _DISC_MARKER.search(first.name)
    part = _DISC_MARKER.search(target.name)
    if not main or not part or int(main[1]) != 1 or int(part[1]) <= 1:
        return False
    expected = target.name[:part.start(1)] + main[1] + target.name[part.end(1):]
    return same_file(str(first), str(target.with_name(expected)))


def confirm_library(store, task, server, items):
    media, targets = json.loads(task.media), json.loads(task.files or "[]")
    if not targets or not media["tmdbid"]:
        return False
    movie = media["type"] == "MOV"
    paths = []
    for item in items:
        if str(item.get("tmdbid") or "") != media["tmdbid"]:
            continue
        kind = (item.get("type") or "").lower()
        if movie and kind == "movie":
            paths.append(item.get("path"))
            if (item.get("id") and hasattr(server, "activity_movie_parts")
                    and any(_other_disc(item.get("path"), dest) for dest in targets)):
                paths.extend(server.activity_movie_parts(item["id"]))
        elif not movie and kind in ("show", "series") and hasattr(server, "activity_episodes"):
            paths.extend(server.activity_episodes(item["id"], media["episode"]))
    if all(any(same_file(dest, remote) for remote in paths) for dest in targets):
        store.ready(task.id, task.latest, server.server_type)
        return True
    return False


@optional
def library_synced(server, snapshot):
    store = ActivityLog()
    with Session(store.engine) as db:
        tasks = db.query(Task).filter(Task.state == "sorted").all()
    if not tasks:
        return
    by_id = defaultdict(list)
    for item in snapshot:
        if item.get("tmdbid"):
            by_id[str(item["tmdbid"])].append(item)
    for task in tasks:
        mid = json.loads(task.media)["tmdbid"]
        if mid in by_id:
            optional(confirm_library)(store, task, server, by_id[mid])


def control_download(task, client, operation):
    if not task.digest or task.state not in ACTIVE:
        return False
    item = _snapshot(client, task.client, [task.digest]).get(task.digest)
    if not item or (item[1] and int(item[1]) < task.created - 60) or not _matches_order(ActivityLog(), task, item[2]):
        return False
    if operation == "pause" and item[0] in ("running", "queued"):
        return client.stop_torrents(ids=task.digest) is not False
    if operation == "resume" and item[0] == "paused":
        return client.start_torrents(ids=task.digest) is not False
    return False

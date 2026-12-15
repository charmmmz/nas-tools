"""Run the policy chosen at download confirmation, independent of the browser."""
import json
import os
import re
import stat
from pathlib import Path

from sqlalchemy.orm import Session

import log
from app.activity import ActivityLog, Task
from app.db.models import DownloadOrder
from app.utils.types import DownloaderType, MediaServerType, MediaType, RmtMode
from config import RMT_MEDIAEXT, RMT_SUBEXT


def managed_path(path):
    # Keep both folder monitors and the downloader's move/overwrite pass out.
    return bool(re.search(r"(?:^|[/\\])NAStool-[a-f0-9]{20}(?:[/\\]|$)", str(path or "")))


def occupied(stem):
    return next((stem + ext for ext in RMT_MEDIAEXT if os.path.lexists(stem + ext)), "")


def ordinary_jobs(client, jobs):
    """Exclude reserved jobs even if the client relocated their data."""
    jobs = [job for job in jobs or [] if not managed_path(job.get("path"))]
    def digest(job):
        return str(job.get("digest") or job.get("id")).lower()

    ids = [digest(job) for job in jobs if re.fullmatch("[a-f0-9]{40}", digest(job))]
    if not ids:
        return jobs
    claimed = {}
    with Session(ActivityLog().engine) as db:
        for start in range(0, len(ids), 500):
            for key, created in db.query(Task.digest, Task.created).join(
                    DownloadOrder, Task.id == DownloadOrder.task_id).filter(
                    Task.client == client, Task.digest.in_(ids[start:start + 500])):
                claimed.setdefault(key, []).append(created)
    return [job for job in jobs if not any(
        not job.get("added") or abs(int(job["added"]) - created) <= 120
        for created in claimed.get(digest(job), []))]


def safe_stem(root, stem):
    if not root or not stem or not os.path.isabs(root) or not os.path.isdir(root):
        return False
    parent, dest = os.path.realpath(root), os.path.abspath(stem)
    return (os.path.commonpath([parent, dest]) == parent and dest != parent
            and os.path.realpath(stem) == dest and os.path.basename(stem) not in ("", ".", ".."))


def _single_file(task, order, transfer):
    base = Path(order.directory)
    source = Path(task.source)
    if (not managed_path(str(base)) or not source.is_relative_to(base)
            or source.resolve() != source or base.resolve() != base):
        raise ValueError("下载目录已变化")
    files = source.rglob("*") if source.is_dir() else [source]
    matches = []
    for path in files:
        if path.suffix.lower() not in RMT_MEDIAEXT or path.suffix.lower() == ".strm":
            continue
        if path.resolve() != path or not stat.S_ISREG(path.lstat().st_mode):
            raise ValueError("源文件已变化")
        if not transfer.is_below_minimum_size(str(path)) and transfer.check_ignore([str(path)])[0]:
            matches.append(path)
        if len(matches) > 1:
            break
    if len(matches) != 1:
        raise ValueError("无法确认唯一正片")
    return matches[0]


def _record(task, transfer, source, target, root):
    from app.media.meta import MetaInfo
    fields = json.loads(task.media)
    kind = MediaType.MOVIE if fields["type"] == "MOV" else MediaType.TV
    media = MetaInfo(title=source.name, mtype=kind)
    media.set_tmdb_info(transfer.media.get_tmdb_info(mtype=kind, tmdbid=fields["tmdbid"]))
    if not media.tmdb_info:
        return
    if kind == MediaType.TV:
        episode = re.fullmatch(r"S(\d+)E(\d+)", fields["episode"], re.I)
        if episode:
            media.begin_season, media.begin_episode = map(int, episode.groups())
            media.end_season = media.end_episode = None
    transfer.dbhelper.insert_transfer_history(DownloaderType(task.client), RmtMode.LINK, str(source),
                                              str(target), root, media)
    return media


def finish_order(store, task, transfer):
    """Return False for ordinary jobs. Never fall back to the global transfer policy."""
    with Session(store.engine) as db:
        order = db.query(DownloadOrder).filter_by(task_id=task.id).first()
    if not order:
        return False
    if not order.stem:
        return True
    try:
        source = _single_file(task, order, transfer)
        root, stem = order.root, order.stem
        if not safe_stem(root, stem) or source.stat().st_dev != os.stat(root).st_dev:
            raise ValueError("目标目录已变化")
        target = Path(stem + source.suffix)
        existing = occupied(stem)
        if existing and existing != str(target):
            raise FileExistsError
        target.parent.mkdir(parents=True, exist_ok=True)
        if not safe_stem(root, stem):
            raise ValueError("目录已变化")
        try:
            os.link(source, target, follow_symlinks=False)
        except FileExistsError:
            # A restart between link() and the activity commit is recoverable.
            if target.is_symlink() or not target.samefile(source):
                raise
    except FileExistsError:
        from app.activity_monitor import conflict_info
        media = json.loads(task.media)
        conflict = None
        if media.get("type") == "MOV":
            try:
                conflict = conflict_info(source, existing or target, media.get("resolution"))
            except (OSError, ValueError):
                pass
        store.transfer(task.id, conflict=conflict, failure="入库目标已存在，保留两个文件，请手动核对")
        return True
    except (ValueError, OSError, RuntimeError):
        store.transfer(task.id, failure="无法安全硬链接，请核对下载文件和入库目录")
        return True
    store.transfer(task.id, files=[str(target)])
    # Auxiliary work cannot undo or overwrite a completed hard link.
    media = None
    try:
        for sub in source.parent.iterdir():
            if (sub.name.startswith(source.stem + ".") and sub.suffix.lower() in RMT_SUBEXT
                    and sub.is_file() and not sub.is_symlink()):
                try:
                    os.link(sub, stem + sub.name[len(source.stem):], follow_symlinks=False)
                except OSError:
                    continue
        media = _record(task, transfer, source, target, root)
    except Exception as exc:
        log.warn(f"【下载确认】已硬链接，整理记录未完成：{type(exc).__name__}")
    if transfer._refresh_mediaserver:
        try:
            # The destination is already known even when TMDB cannot be reached.
            item = {"target_path": root, "directory": str(target.parent), "filename": target.name}
            if media:
                item.update(type=media.type, category=media.category, title=media.title, year=media.year)
            if media or transfer.mediaserver.get_type() == MediaServerType.JELLYFIN:
                transfer.mediaserver.refresh_library_by_items([item])
        except Exception as exc:
            log.warn(f"【下载确认】已硬链接，媒体库刷新未完成：{type(exc).__name__}")
    return True

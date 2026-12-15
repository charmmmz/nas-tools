"""Preview and publish selected local media. The browser cannot supply an output path."""

import json
import os
import re
import time
from contextlib import ExitStack
from pathlib import Path
from shutil import disk_usage

from flask import current_app, request, session
from itsdangerous import URLSafeTimedSerializer
from sqlalchemy.orm import Session

import log
from app.activity import ACTIVE, ActivityLog, Task
from app.db.models import CONFIGSYNCPATHS, TRANSFERHISTORY, TRANSFERUNKNOWN
from app.downloader import Downloader
from app.filetransfer import FileTransfer
from app.helper import ThreadHelper
from app.library_subtitle import LibrarySubtitleService
from app.media.meta import MetaInfo
from app.utils.types import MediaType, SyncType
from config import RMT_MEDIAEXT, RMT_SUBEXT
from web.backend.activity_review import METHODS, STALE, _file, _folder, _stage, _unlink_ours
from web.backend.download_confirmation import ReviewError, fingerprint
from web.backend.download_manager import verify
from web.security import account_key, is_admin

VIDEO = set(RMT_MEDIAEXT) - {".strm"}
MEDIA = {"MOV": MediaType.MOVIE, "TV": MediaType.TV, "ANIME": MediaType.ANIME}


def roots(store, transfer):
    with Session(store.engine) as db:
        candidates = [r.SOURCE for r in db.query(CONFIGSYNCPATHS).filter_by(ENABLED=1)]
    candidates += list(Downloader().get_download_visit_dirs() or []) + list(transfer._unknown_path or [])

    def valid(items):
        output = {}
        for raw in items:
            if not raw:
                continue
            path = Path(raw)
            if path.is_absolute() and path.parent != path and path.is_dir() and path.resolve() == path:
                output[fingerprint(str(path))[:20]] = path
        return output

    return valid(candidates), {
        k: valid(v or [])
        for k, v in (
            ("MOV", transfer._movie_path),
            ("TV", transfer._tv_path),
            ("ANIME", transfer._anime_path),
        )
    }


def check_path(root, rel):
    if not root or not isinstance(rel, str) or not rel or len(rel) > 2048 or "\\" in rel or "\x00" in rel:
        raise ReviewError("无效的媒体位置", 400)
    path = Path(rel)
    if path.is_absolute() or any(p.startswith(".") or p in ("..", "") for p in path.parts):
        raise ReviewError("请选择下载目录中的媒体", 400)
    full = root / path
    if full.resolve() != full or not full.exists():
        raise ReviewError(STALE)
    return full


def disc(path):
    return path.is_dir() and any((path / d).is_dir() for d in ("BDMV", "VIDEO_TS"))


def browse(store, transfer, data):
    sources, libraries = roots(store, transfer)

    def options(roots):
        return [{"id": key, "name": str(p), "free": disk_usage(p).free} for key, p in roots.items()]

    result = {
        "sources": options(sources),
        "targets": {k: options(v) for k, v in libraries.items()},
        "entries": [],
        "folder": ".",
    }
    if not sources:
        return result
    key = data.get("source") or next(iter(sources))
    root = sources.get(key)
    directory = check_path(root, data.get("folder") or ".")
    if not directory.is_dir() or disc(directory):
        raise ReviewError("请整体选择原盘目录")
    result.update(source=key, folder=str(directory.relative_to(root)))
    for p in directory.iterdir():
        if p.is_symlink() or p.name.startswith(".") or "\\" in p.name:
            continue
        if p.is_dir():
            kind = "disc" if disc(p) else "folder"
        elif p.suffix.lower() in VIDEO and p.is_file():
            kind = "video"
        else:
            continue
        result["entries"].append(
            {
                "name": p.name,
                "key": str(p.relative_to(root)),
                "kind": kind,
                "size": p.stat().st_size if kind == "video" else None,
            }
        )
    result["entries"].sort(
        key=lambda v: (v["kind"] != "folder", re.sub(r"\d+", lambda m: m[0].zfill(12), v["name"].lower()))
    )
    return result


def disc_files(folder, target):
    # Keep the disc tree intact. No symlinks, executables or unrelated files.
    pairs = []
    for part in ("BDMV", "CERTIFICATE", "VIDEO_TS", "AUDIO_TS"):
        top = folder / part
        if top.is_symlink():
            raise ReviewError("原盘包含符号链接")
        if not top.is_dir():
            continue
        for src in sorted(top.rglob("*")):
            if src.is_symlink() or src.suffix.lower() in {".exe", ".sh", ".bat", ".cmd", ".lnk", ".strm"}:
                raise ReviewError("原盘包含不支持的文件")
            if src.is_dir():
                continue
            pairs.append((src, target / src.relative_to(folder)))
    if not any(s.suffix.lower() in (".m2ts", ".vob") for s, _ in pairs):
        raise ReviewError("未找到蓝光或 DVD 视频流", 422)
    return pairs


def _mount_id(path):
    # Linux forbids hard links across distinct bind mounts of the same device.
    # O_PATH also works for directories and does not read the media itself.
    if not hasattr(os, "O_PATH"):
        return None
    try:
        fd = os.open(path, os.O_PATH | os.O_NOFOLLOW)
        try:
            with open(f"/proc/self/fdinfo/{fd}") as info:
                for line in info:
                    if line.startswith("mnt_id:"):
                        return line.split(":", 1)[1].strip()
        finally:
            os.close(fd)
    except OSError:
        pass
    return None


def plan(store, transfer, data):
    sources, libraries = roots(store, transfer)
    selected, kind, mid = (data.get(k) for k in ("files", "kind", "tmdbid"))
    if (
        not isinstance(selected, list)
        or not 1 <= len(selected) <= 80
        or not isinstance(kind, str)
        or kind not in MEDIA
        or not re.fullmatch(r"[1-9]\d{0,9}", str(mid))
        or data.get("method") not in METHODS
        or data.get("clash") not in ("skip", "keep")
    ):
        raise ReviewError("请核对作品、文件和整理方式", 400)
    source = sources.get(data.get("source"))
    target = libraries[kind].get(data.get("target"))
    if not source or not target or source == target or source in target.parents or target in source.parents:
        raise ReviewError("请使用独立的下载和片库目录")
    tv = kind != "MOV"
    season = data.get("season")
    if tv and (type(season) is not int or not 0 <= season <= 999):
        raise ReviewError("请核对季号", 400)
    info = transfer.media.get_tmdb_info(mtype=MediaType.TV if tv else MediaType.MOVIE, tmdbid=str(mid))
    if not info or str(info.get("id")) != str(mid):
        raise ReviewError("无法核对作品资料", 422)
    outputs, entries, snapshots, used = [], [], {}, set()
    mode = data["method"]
    target_device = target.stat().st_dev
    target_mount = _mount_id(target) if mode == "link" else None
    for item in selected:
        if not isinstance(item, dict):
            raise ReviewError("文件选择无效", 400)
        src = check_path(source, item.get("key"))
        is_disc = disc(src)
        if (
            src == source
            or str(src) in used
            or (is_disc and tv)
            or any(
                p.upper() in ("BDMV", "CERTIFICATE", "VIDEO_TS", "AUDIO_TS")
                for p in src.relative_to(source).parts
            )
            or not is_disc
            and (not src.is_file() or src.suffix.lower() not in VIDEO)
        ):
            raise ReviewError("请核对所选影片或整张原盘")
        used.add(str(src))
        if not is_disc and (
            transfer.is_below_minimum_size(str(src)) or not transfer.check_ignore([str(src)])[0]
        ):
            raise ReviewError("文件未达到最小大小或被整理规则排除")
        meta = MetaInfo(title=src.name, mtype=MEDIA[kind])
        meta.set_tmdb_info(info)
        meta.type = MEDIA[kind]
        if not meta.title:
            raise ReviewError("无法核对作品名称")
        ep = item.get("episode")
        if tv:
            if type(ep) is not int or not 1 <= ep <= 9999:
                raise ReviewError("请核对每个文件的集号", 400)
            meta.begin_season, meta.begin_episode = season, ep
            meta.end_season = meta.end_episode = None
        directory = Path(transfer.get_dest_path_by_info(str(target), meta))
        name = (transfer.get_tv_dest_path(meta) if tv else transfer.get_moive_dest_path(meta))[-1]
        if not name or Path(name).name != name or name.startswith("."):
            raise ReviewError("无法生成安全的文件名，请检查命名规则")
        dest = directory if is_disc else directory / (name + src.suffix)
        if target not in dest.parents or dest.resolve() != dest:
            raise ReviewError("目标超出媒体库目录")
        conflict = os.path.lexists(dest) or (
            not is_disc and any(os.path.lexists(directory / (name + ext)) for ext in VIDEO)
        )
        skip = conflict and data["clash"] == "skip"
        if conflict and not skip:
            dest = dest.with_name(
                dest.name + " - 新版本" if is_disc else dest.stem + " - 新版本" + dest.suffix
            )
            if os.path.lexists(dest):
                raise ReviewError("另存版本也已存在，请重新核对")
        if is_disc:
            mode = "copy"
            pairs = disc_files(src, dest)
        else:
            pairs = [(src, dest)]
            if data.get("subtitles") is True:
                for track in LibrarySubtitleService(media_paths=[]).scan_existing_subtitles(str(src)):
                    side = Path(track["path"])
                    if side.suffix.lower() in RMT_SUBEXT and not side.is_symlink():
                        pairs.append((side, dest.with_name(dest.stem + side.name[len(src.stem):])))
        size = 0
        for path, dst in pairs:
            stamp = _file(path)
            size += stamp[2]
            if not skip and mode == "link" and (
                stamp[0] != target_device or (target_mount is not None and _mount_id(path) != target_mount)
            ):
                mode = "copy"
            snapshots[str(path)] = stamp
            if skip:
                continue
            if dst.resolve() != dst or str(dst) in used or os.path.lexists(dst):
                raise ReviewError("文件或字幕重名，请调整选择")
            used.add(str(dst))
            outputs.append((path, dst))
        review = item.get("review")
        if review is not None:
            if not isinstance(review, dict):
                raise ReviewError(STALE)
            from web.backend.file_tools import checked_task
            with Session(store.engine) as db:
                task = checked_task(store, db, account_key(), review.get("id"), review.get("revision"))
                if task.source != str(src):
                    raise ReviewError(STALE)
                review = {"id": task.id, "revision": task.latest}
        entries.append(
            dict(
                review=review,
                source=str(src),
                dest=str(dest),
                size=size,
                skipped=skip,
                disc=is_disc,
                count=len(pairs),
                episode=f"S{season:02}E{ep:02}" if tv else "",
                conflict=conflict,
            )
        )
    required = sum(snapshots[str(p)][2] for p, _ in outputs) if mode == "copy" else 0
    if required and disk_usage(target).free < required:
        raise ReviewError("目标盘空间不足，未开始复制")
    return dict(
        mode=mode,
        root=str(target),
        entries=entries,
        required=required,
        snapshots=snapshots,
        title=meta.title,
        year=meta.year,
        kind=kind,
        mid=str(mid),
        category=meta.category,
        outputs=[(str(p), str(t)) for p, t in outputs],
    )


def publish(store, transfer, job, leases):
    root = Path(job["root"])
    last = time.monotonic()

    def renew():
        nonlocal last
        if time.monotonic() - last < 45:
            return
        with store.writer() as db:
            for tid, revision in leases.values():
                task = db.get(Task, tid)
                if not task or task.latest != revision:
                    raise ReviewError(STALE)
                media = json.loads(task.media)
                media["_copy"]["at"] = int(time.time())
                task.media = json.dumps(media)
        last = time.monotonic()

    with ExitStack() as cleanup, ExitStack() as rollback:
        staged, dirs = [], {}
        for origin, output in job["outputs"]:
            src, dst = Path(origin), Path(output)
            if root.resolve() != root or _file(src) != job["snapshots"][origin]:
                raise ReviewError(STALE)
            if dst.parent not in dirs:
                fd = _folder(root, dst.parent)
                cleanup.callback(os.close, fd)
                dirs[dst.parent] = fd
            fd = dirs[dst.parent]
            temp, ident = (
                _stage(fd, src, cleanup, renew)
                if job["mode"] == "copy"
                else (origin, job["snapshots"][origin])
            )
            staged.append((src, dst, fd, temp, ident))
        with store.writer() as db:
            for src, dst, fd, temp, ident in staged:
                if (
                    dst.resolve() != dst
                    or _file(src) != job["snapshots"][str(src)]
                    or not os.path.samestat(os.fstat(fd), dst.parent.stat())
                ):
                    raise ReviewError(STALE)
                os.link(
                    temp,
                    dst.name,
                    src_dir_fd=fd if job["mode"] == "copy" else None,
                    dst_dir_fd=fd,
                    follow_symlinks=False,
                )
                rollback.callback(_unlink_ours, fd, dst.name, ident)
                st = os.stat(dst.name, dir_fd=fd, follow_symlinks=False)
                if not (st.st_dev, st.st_ino) == tuple(ident[:2]):
                    raise ReviewError(STALE)
            for item in job["entries"]:
                if item["skipped"]:
                    continue
                src, dst = Path(item["source"]), Path(item["dest"])
                tid, revision = leases[str(src)]
                task = db.get(Task, tid)
                if not task or task.latest != revision:
                    raise ReviewError(STALE)
                media = json.loads(task.media)
                media.pop("_copy")
                if item.get("review"):
                    rid = media.pop("_unknown", None)
                    row = rid and db.get(TRANSFERUNKNOWN, rid)
                    if not row or row.PATH != str(src) or row.STATE != "N":
                        raise ReviewError(STALE)
                    media.update(title=job["title"], year=job["year"], tmdbid=job["mid"],
                                 type="MOV" if job["kind"] == "MOV" else "TV", episode=item["episode"])
                task.media = json.dumps(media)
                task.files = json.dumps([str(dst)])
                store.append(db, task, "sorted", METHODS[job["mode"]] + " · 手动整理")
                db.query(TRANSFERUNKNOWN).filter_by(PATH=str(src), STATE="N").update({"STATE": "Y"})
                db.add(
                    TRANSFERHISTORY(
                        MODE=METHODS[job["mode"]],
                        TYPE=MEDIA[job["kind"]].value,
                        CATEGORY=job["category"],
                        TMDBID=int(job["mid"]),
                        TITLE=job["title"],
                        YEAR=job["year"],
                        SEASON_EPISODE=item["episode"],
                        SOURCE=SyncType.MAN.value,
                        SOURCE_PATH=str(src.parent),
                        SOURCE_FILENAME=src.name,
                        DEST=str(root),
                        DEST_PATH=str(dst.parent),
                        DEST_FILENAME=dst.name,
                        DATE=time.strftime("%Y-%m-%d %H:%M:%S"),
                    )
                )
        rollback.pop_all()
    if transfer._refresh_mediaserver:
        try:
            destinations = {
                (Path(item["dest"]), item["disc"]) for item in job["entries"] if not item["skipped"]
            }
            transfer.mediaserver.refresh_library_by_items(
                [
                    {
                        "type": MEDIA[job["kind"]],
                        "category": job["category"],
                        "title": job["title"],
                        "year": job["year"],
                        "target_path": str(root),
                        "directory": str(dst if disc else dst.parent),
                        "filename": None if disc else dst.name,
                    }
                    for dst, disc in sorted(destinations)
                ]
            )
        except Exception as error:
            log.warn(f"【手动整理】媒体库刷新未确认：{type(error).__name__}")


def run_job(store, transfer, job, leases):
    try:
        publish(store, transfer, job, leases)
    except Exception as error:
        log.warn(f"【手动整理】未完成：{type(error).__name__}")
        with store.writer() as db:
            for tid, rev in leases.values():
                task = db.get(Task, tid)
                if not task or task.latest != rev:
                    continue
                media = json.loads(task.media)
                prior = media.pop("_copy", {}).get("state", "transfer_error")
                task.media = json.dumps(media)
                store.append(db, task, prior, "文件或目录发生变化，未能完成整理")


def reserve(store, owner, job):
    leases = {}
    with store.writer() as db:
        for item in job["entries"]:
            if item["skipped"]:
                continue
            src = item["source"]
            paths = [src] + [str(p) for p in Path(src).parents]
            blockers = db.query(Task).filter(
                Task.source.in_(paths), Task.state.in_(ACTIVE + ("copying", "identify", "conflict")))
            task = None
            if item.get("review"):
                from web.backend.file_tools import checked_task
                ref = item["review"]
                task = checked_task(store, db, owner, ref["id"], ref["revision"])
                if task.source != src:
                    raise ReviewError(STALE)
                blockers = blockers.filter(Task.id != task.id)
            if blockers.first():
                raise ReviewError("文件仍在下载、整理或待确认，请在动态中核对")
            if task:
                media = json.loads(task.media)
                media["_copy"] = {"state": "identify", "at": int(time.time())}
            else:
                media = {
                    "type": "MOV" if job["kind"] == "MOV" else "TV",
                    "tmdbid": job["mid"],
                    "title": job["title"],
                    "year": job["year"],
                    "subscription": False,
                    "episode": item["episode"],
                    "_copy": {"state": "transfer_error", "at": int(time.time())},
                }
                task = (
                    db.query(Task)
                    .filter_by(source=src, owner=owner, state="transfer_error", digest=None)
                    .order_by(Task.id.desc())
                    .first()
                )
            if not task:
                task = Task(owner=owner, created=int(time.time()), source=src)
                db.add(task)
            task.media = json.dumps(media)
            db.flush()
            store.append(db, task, "copying", "已提交" + METHODS[job["mode"]])
            leases[src] = (task.id, task.latest)
    return leases


def register(ui, access):
    @ui.post("/api/web/files/<operation>")
    @access("媒体整理")
    def organize_selection(operation):
        owner = account_key()
        if not owner or not is_admin():
            return {"msg": "仅管理员可浏览并整理共享目录"}, 403
        signer = URLSafeTimedSerializer(current_app.secret_key, salt="batch:" + session["_ui_csrf"])
        try:
            data = request.json
            store, transfer = ActivityLog(), FileTransfer()
            if operation in ("locate", "pending", "links", "rename-preview", "rename", "remove-preview", "remove"):
                from web.backend.file_tools import handle
                return handle(store,transfer,operation,data,signer,owner)
            if operation == "browse":
                return browse(store, transfer, data)
            if operation not in ("preview", "commit"):
                raise ReviewError("无效操作", 400)
            job = plan(store, transfer, data)
            stamp = [owner, fingerprint(job)]
            if operation == "preview":
                return {
                    "ticket": signer.dumps(stamp),
                    **{k: job[k] for k in ("mode", "required", "title", "year", "entries")},
                }
            verify(signer, data.get("ticket"), stamp)
            if not job["outputs"]:
                raise ReviewError("没有可以整理的文件")
            leases = reserve(store, owner, job)
            ThreadHelper().start_thread(run_job, (store, transfer, job, leases))
            return {"submitted": len(leases), "task": next(iter(leases.values()))[0]}, 202
        except ReviewError as error:
            return {"msg": str(error)}, error.status
        except Exception as error:
            log.warn(f"【手动整理】核对失败：{type(error).__name__}")
            return {"msg": "无法核对目录、文件或影片资料，请刷新后重试"}, 422

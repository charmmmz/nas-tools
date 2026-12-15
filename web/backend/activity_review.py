"""One movie per confirmation. All paths come from the current server record."""
import json
import os
import re
import stat
import time
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from itsdangerous import BadData
from sqlalchemy.orm import Session

import log
from app.activity import Task, _image
from app.activity_monitor import conflict_info
from app.activity_review import restore_copy
from app.db.media_db import MediaDb
from app.db.models import CONFIGSYNCPATHS, TRANSFERHISTORY, TRANSFERUNKNOWN
from app.filetransfer import FileTransfer
from app.helper import ThreadHelper
from app.library_specs import resolution, source_specs
from app.library_subtitle import LibrarySubtitleService
from app.media.meta import MetaInfo
from app.subtitle_files import local_video
from app.utils.types import MediaType, RmtMode, SyncType
from config import Config, RMT_MEDIAEXT, RMT_SUBEXT
from web.backend.download_confirmation import ReviewError, fingerprint

STALE = "任务、文件或整理规则已变化，请重新核对"
METHODS = {"link": RmtMode.LINK.value, "copy": RmtMode.COPY.value}


def _file(path):
    if not path.is_absolute() or path.resolve() != path:
        raise ReviewError("文件路径无效或包含符号链接")
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode):
        raise ReviewError("只支持单个常规文件")
    return [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns]


def _settings(db, source, row):
    # Use the closest enabled directory rule. A manual override never changes it.
    rules = db.query(CONFIGSYNCPATHS).filter_by(ENABLED=1)
    rule = max((r for r in rules if r.SOURCE and Path(r.SOURCE) in source.parents),
               key=lambda r: len(Path(r.SOURCE).parts), default=None)
    raw = (rule.MODE if rule else None) or (row.MODE if row else None) or "link"
    mode = next((k for k, v in METHODS.items() if raw in (k, v)), None)
    if not mode:
        raise ReviewError("当前目录的整理方式不受支持。请让管理员核对目录规则，选择硬链接或复制。", 422)
    return mode, rule.DEST if rule else None, row.DEST if row else None, row.MODE if row else None


def _root(transfer, target):
    roots = [Path(r) for r in transfer._movie_path or [] if r]
    root = next((r for r in roots if r in target.parents and r.parent != r), None)
    if not root or not root.is_dir() or root.resolve() != root or target.resolve() != target:
        raise ReviewError("目标不在可用的电影库内，请检查目录映射", 422)
    return root


def _spec(path, size, mid=None):
    spec = source_specs({"Size": size}, [], path.name)
    if mid:
        # A title can have multiple editions. Only use the exact synchronized file.
        server = (Config().get_config("media") or {}).get("media_server")
        if server in ("emby", "jellyfin"):
            rows = MediaDb().film_rows(server.capitalize(), ["Movie", "movie"], tmdbid=mid)
            for row in rows:
                if row.PATH and local_video(row.PATH, "MOV") == path:
                    specs = json.loads(row.SHELF_SPECS or "[]")
                    if len(specs) == 1:
                        spec.update({k: specs[0][k] for k in spec if specs[0].get(k)})
                    break
    return {"name": path.name, "folder": str(path.parent), "bytes": size, "spec": spec}


def _existing(target):
    if not target.parent.exists():
        return []
    return sorted(str(p) for p in target.parent.iterdir()
                  if p.stem == target.stem and p.suffix.lower() in RMT_MEDIAEXT)


def _record(db, task):
    media = json.loads(task.media)
    if media.get("type") != "MOV" or task.state not in ("identify", "conflict"):
        raise ReviewError(STALE)
    row = None
    if media.get("_unknown"):
        row = db.get(TRANSFERUNKNOWN, media["_unknown"])
        if not row or row.STATE != "N" or row.PATH != task.source:
            raise ReviewError(STALE)
    if task.state == "identify" and not row:
        raise ReviewError(STALE)
    conflict = json.loads(task.conflict) if task.state == "conflict" and task.conflict else None
    if task.state == "conflict" and not conflict:
        raise ReviewError(STALE)
    source = Path(conflict["source"] if conflict else task.source)
    if source.suffix.lower() not in RMT_MEDIAEXT or source.suffix.lower() in (".iso", ".strm"):
        raise ReviewError("这里只能核对单个本地视频。目录和原盘可由管理员在「文件与整理」中预览，流媒体链接暂不支持。", 422)
    return media, source, conflict, row, _settings(db, source, row)


@dataclass
class Plan:
    task: Task
    media: dict
    source: Path
    root: Path
    target: Path
    old: Path | None
    snapshots: dict
    subtitles: list
    rule: tuple
    category: str

    def signature(self):
        return fingerprint(self.task.id, self.task.latest, self.task.owner, self.task.source,
                           self.task.conflict, self.media, str(self.root), str(self.target),
                           self.snapshots, self.rule)

    def check(self, db, revision):
        current = db.get(Task, self.task.id)
        if not current or current.latest != revision or current.owner != self.task.owner \
                or current.source != self.task.source or current.conflict != self.task.conflict:
            raise ReviewError(STALE)
        row = db.get(TRANSFERUNKNOWN, self.media["_unknown"]) if self.media.get("_unknown") else None
        if self.media.get("_unknown") and (not row or row.STATE != "N" or row.PATH != current.source):
            raise ReviewError(STALE)
        if _settings(db, self.source, row) != self.rule:
            raise ReviewError(STALE)
        if self.target.resolve() != self.target or any(_file(Path(p)) != v for p, v in self.snapshots.items()):
            raise ReviewError(STALE)
        return current, row

    def public(self, signer):
        src = _spec(self.source, self.snapshots[str(self.source)][2])
        return {
            "source": src, "method": self.rule[0], "movie": {
                k: self.media.get(k) for k in ("title", "original_title", "year", "image", "backdrop", "tmdbid")
            },
            "old": _spec(self.old, self.snapshots[str(self.old)][2], self.media.get("tmdbid")) if self.old else None,
            "target": {"folder": str(self.target.parent), "name": self.target.name},
            "subtitles": [dst.name for _, dst in self.subtitles],
            "ticket": signer.dumps([self.task.id, self.task.latest, self.media["tmdbid"], self.signature()]),
        }


def _plan(transfer, task, tmdb, record):
    media, source, recorded, row, rule = record
    identity = _file(source)
    if recorded:
        old = Path(recorded["old"])
        if recorded != conflict_info(source, old, media.get("resolution")):
            raise ReviewError(STALE)
        target = Path(recorded["new"])
        category = ""
    else:
        assert row
        resolved = transfer.preview_movie_destination(str(source), rule[1] or row.DEST, tmdb)
        target = Path(resolved["destination"])
        media.update(title=resolved["title"], year=str(resolved.get("year") or ""), tmdbid=tmdb,
                     image=_image(resolved.get("image")), backdrop=_image(resolved.get("backdrop")),
                     original_title=resolved.get("original_title", ""))
        category = resolved.get("category", "")
        old = Path(resolved["conflict"]) if resolved.get("conflict") else None
        if old:
            quality = source_specs({}, [], source.name)["resolution"] or media.get("resolution")
            pair = conflict_info(source, old, quality)
            if not pair:
                raise ReviewError("无法为新版本确定独立文件名。请先核对同名文件，再选择另存或跳过。")
            target = Path(pair["new"])
    if old:
        quality = resolution(source.name) or media.get("resolution")
        if quality in ("4K", "8K", "1080p", "720p", "480p", "576p"):
            # An edition suffix on the old copy belongs to that file only.
            stem = re.sub(r"(?i)[ ._-]+(?:[48]k|4320p|2160p|1080[pi]|720p|576p|480p)$", "", old.stem)
            suffix = {"4K": "2160p", "8K": "4320p"}.get(quality, quality)
            edition = old.with_name(f"{stem} - {suffix}{source.suffix}")
            target = (old.with_name(f"{stem} - {suffix} (2){source.suffix}")
                      if _existing(edition) else edition)
    root = _root(transfer, target)
    if identity[0] != root.stat().st_dev:
        if task.state == "conflict":
            raise ReviewError("文件位于不同磁盘，无法直接保留两版。请核对库内文件并联系管理员检查目标目录。", 422)
        raise ReviewError("来源和目标位于不同磁盘。请由管理员在「文件与整理」中预览跨盘复制。", 422)
    snapshots = {str(source): identity}
    if old:
        if old.parent != target.parent:
            raise ReviewError(STALE)
        snapshots[str(old)] = _file(old)
    if _existing(target):
        raise ReviewError("预计文件名已被占用，请重新核对")
    subtitles = []
    for track in LibrarySubtitleService(media_paths=[]).scan_existing_subtitles(str(source)):
        side = Path(track["path"])
        if side.suffix.lower() in RMT_SUBEXT and not side.is_symlink():
            snapshots[str(side)] = _file(side)
            subtitles.append((side, target.with_name(target.stem + side.name[len(source.stem):])))
    return Plan(task, media, source, root, target, old, snapshots, subtitles, rule, category)


def _folder(root, path):
    """Open an absolute directory without following symlinks, including new ancestors."""
    fd = os.open(root, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in path.relative_to(root).parts:
            if part in (".", ".."):
                raise ReviewError(STALE)
            try:
                os.mkdir(part, dir_fd=fd)
            except FileExistsError:
                pass
            sub = os.open(part, os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = sub
        return fd
    except BaseException:
        os.close(fd)
        raise


def _unlink_ours(fd, name, identity):
    try:
        st = os.stat(name, dir_fd=fd, follow_symlinks=False)
        if (st.st_dev, st.st_ino) == tuple(identity[:2]):
            os.unlink(name, dir_fd=fd)
    except FileNotFoundError:
        pass


def _stage(fd, path, cleanup, renew):
    # Copy potentially large files outside the database transaction. Publish
    # the finished bytes using a non-overwriting link in the same directory.
    name = ".row9-" + uuid4().hex + ".part"
    src = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(src, "rb") as reader:
        raw = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644, dir_fd=fd)
        with os.fdopen(raw, "wb") as out:
            st = os.fstat(raw)
            cleanup.callback(_unlink_ours, fd, name, (st.st_dev, st.st_ino))
            while chunk := reader.read(4 * 1024 * 1024):
                out.write(chunk)
                renew()
            out.flush()
            os.fsync(raw)
    return name, (st.st_dev, st.st_ino)


def _finish(store, plan, revision, method, include, transfer):
    files = (plan.subtitles if include else []) + [(plan.source, plan.target)]
    last = time.monotonic()

    def renew():
        nonlocal last
        if time.monotonic() - last > 60:
            with store.writer() as db:
                task = db.get(Task, plan.task.id)
                if task.latest != revision:
                    raise ReviewError(STALE)
                media = json.loads(task.media)
                media["_copy"]["at"] = int(time.time())
                task.media = json.dumps(media, ensure_ascii=False)
            last = time.monotonic()

    with ExitStack() as cleanup, ExitStack() as rollback:
        if _root(transfer, plan.target) != plan.root:
            raise ReviewError(STALE)
        fd = _folder(plan.root, plan.target.parent)
        cleanup.callback(os.close, fd)
        if any(os.path.lexists(dst) for _, dst in files):
            raise ReviewError("文件已存在，请重新核对或取消一并整理字幕")
        staged = []
        for src, dst in files:
            tmp, ident = (_stage(fd, src, cleanup, renew) if method == "copy"
                          else (str(src), plan.snapshots[str(src)]))
            staged.append((tmp, dst.name, ident))
        with store.writer() as db:
            task, row = plan.check(db, revision)
            if not os.path.samestat(os.fstat(fd), plan.target.parent.stat()) or _existing(plan.target):
                raise ReviewError(STALE)
            for src, name, ident in staged:
                os.link(src, name, src_dir_fd=fd if method == "copy" else None, dst_dir_fd=fd, follow_symlinks=False)
                rollback.callback(_unlink_ours, fd, name, ident)
                st = os.stat(name, dir_fd=fd, follow_symlinks=False)
                if (st.st_dev, st.st_ino) != tuple(ident[:2]) or not stat.S_ISREG(st.st_mode):
                    raise ReviewError(STALE)
            if row:
                row.STATE = "Y"
            task.media = json.dumps(plan.media, ensure_ascii=False)
            task.files = json.dumps([str(plan.target)], ensure_ascii=False)
            task.conflict, task.unread, task.read_batch = None, 0, None
            detail = ("已保留两版 · " if plan.old else "已确认片名 · ") + METHODS[method]
            store.append(db, task, "sorted", detail)
            db.add(TRANSFERHISTORY(
                MODE=METHODS[method], TYPE=MediaType.MOVIE.value, CATEGORY=plan.category,
                TMDBID=int(plan.media["tmdbid"]), TITLE=plan.media["title"], YEAR=plan.media.get("year"),
                SEASON_EPISODE="", SOURCE=SyncType.MAN.value, SOURCE_PATH=str(plan.source.parent),
                SOURCE_FILENAME=plan.source.name, DEST=str(plan.root), DEST_PATH=str(plan.target.parent),
                DEST_FILENAME=plan.target.name, DATE=time.strftime("%Y-%m-%d %H:%M:%S")))
        rollback.pop_all()
    if transfer._refresh_mediaserver:
        try:
            transfer.mediaserver.refresh_library_by_items([{
                "type": MediaType.MOVIE, "category": plan.category, "title": plan.media["title"],
                "year": plan.media.get("year"), "target_path": str(plan.root), "directory": str(plan.target.parent),
                "filename": plan.target.name,
            }])
        except Exception as exc:
            log.warn(f"【动态】影片已整理，媒体服务器刷新失败 {type(exc).__name__}")


def _failed(store, task_id, revision):
    with store.writer() as db:
        task = db.get(Task, task_id)
        if task and task.latest == revision and task.state == "copying":
            restore_copy(store, db, task, "复制失败，请检查磁盘空间、权限及同名文件")


def _copy(store, plan, revision, include):
    try:
        _finish(store, plan, revision, "copy", include, FileTransfer())
    except Exception as exc:
        log.warn(f"【动态】复制未完成 {type(exc).__name__}")
        _failed(store, plan.task.id, revision)


def handle(store, owner, admin, signer, operation, data, search):
    fields = {"inspect": set(), "preview": {"tmdbid"}, "commit": {"ticket", "decision", "method", "subtitles"}}
    if (operation not in fields or set(data) != {"id", "revision"} | fields[operation]
            or not all(type(data[k]) is int and 0 < data[k] < 2**63 for k in ("id", "revision"))):
        raise ReviewError("整理请求无效", 400)
    with Session(store.engine) as db:
        task = store.scope(db, owner, admin, directory=True).filter(
            Task.id == data["id"], Task.latest == data["revision"]).first()
        if not task:
            raise ReviewError(STALE)
        if task.state == "identify" and not search:
            raise ReviewError("确认电影需要资源搜索权限", 403)
        record = _record(db, task)
        media, source, conflict, _, _ = record
    if operation == "inspect" and not conflict:
        info = _spec(source, _file(source)[2])
        if re.fullmatch(r"[1-9][0-9]{0,9}", str(media.get("tmdbid") or "")):
            return {"source": info, "query": str(media["tmdbid"])}
        name = MetaInfo(title=source.name, mtype=MediaType.MOVIE).get_name()
        return {"source": info, "query": name[:100]}
    if operation == "preview" and conflict:
        raise ReviewError(STALE)
    mid = media.get("tmdbid") if conflict else data.get("tmdbid")
    if operation == "commit":
        try:
            saved_id, saved_revision, mid, signature = signer.loads(data["ticket"], max_age=300)
        except (BadData, TypeError, ValueError, AttributeError):
            raise ReviewError("本次确认已过期，请重新核对")
        if saved_id != task.id or saved_revision != task.latest:
            raise ReviewError(STALE)
    if not isinstance(mid, str) or not re.fullmatch(r"[1-9]\d{0,15}", mid):
        raise ReviewError("请选择有效的电影", 400)
    transfer = FileTransfer()
    plan = _plan(transfer, task, mid, record)
    if operation != "commit":
        return plan.public(signer)
    decision, method, include = data["decision"], data["method"], data["subtitles"]
    if (signature != plan.signature() or method not in ("link", "copy") or type(include) is not bool
            or decision not in (("both", "skip") if plan.old else ("import",))):
        raise ReviewError(STALE)
    if decision == "skip":
        with store.writer() as db:
            current, row = plan.check(db, task.latest)
            if row:
                row.STATE = "Y"
            current.media = json.dumps(plan.media, ensure_ascii=False)
            current.conflict, current.unread, current.read_batch = None, 0, None
            store.append(db, current, "skipped", "保留下载文件，未修改片库")
        return {"state": "skipped"}
    if method == "copy":
        with store.writer() as db:
            current, _ = plan.check(db, task.latest)
            attributes = json.loads(current.media)
            attributes["_copy"] = {"at": int(time.time()), "state": current.state}
            current.media = json.dumps(attributes, ensure_ascii=False)
            store.append(db, current, "copying", "保留下载文件")
            revision = current.latest
        try:
            ThreadHelper().start_thread(_copy, (store, plan, revision, include))
        except Exception:
            _failed(store, task.id, revision)
            raise
        return {"state": "copying"}, 202
    _finish(store, plan, task.latest, method, include, transfer)
    return {"state": "sorted"}

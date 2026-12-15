"""Scoped file tools. Resolve all paths again at confirmation time."""

import json
import os
import time
from pathlib import Path
from sqlalchemy import func, or_
from sqlalchemy.orm import Session
from app.activity import Task
from app.db.models import TRANSFERHISTORY, TRANSFERUNKNOWN
from app.transfer_history_paths import (
    exact_history_path,
    history_delete_plan,
    history_delete_token,
    load_path_audit,
    delete_planned_files,
)
from app.downloader import Downloader
from config import Config, RMT_SUBEXT
from web.backend.activity_review import _file, STALE
from web.backend.download_confirmation import ReviewError, fingerprint
from web.backend.download_manager import verify
from web.backend.file_manager import roots, check_path, VIDEO, disc


def ids(data):
    values = data.get("ids")
    if (
        not isinstance(values, list)
        or not 0 < len(values) <= 80
        or not all(type(k) == int and 0 < k < 2**63 for k in values)
    ):
        raise ReviewError("每批请选择 1 至 80 条记录", 400)
    return list(dict.fromkeys(values))


def pending(store, owner, data):
    """Resolve the same issue filter against visible tasks, never by filename alone."""
    query = data.get("q", "")
    if not isinstance(query, str) or len(query) > 120:
        raise ReviewError("筛选条件无效", 400)
    with Session(store.engine) as db:
        rows = store.scope(db, owner, True, directory=True).filter(Task.state == "identify")
        if query:
            fields = ("title", "original_title", "year", "episode", "resolution")
            rows = rows.filter(or_(*(func.json_extract(Task.media, "$." + key).contains(
                query, autoescape=True) for key in fields)))
        rows = rows.join(TRANSFERUNKNOWN, TRANSFERUNKNOWN.ID == func.json_extract(Task.media, "$._unknown"))
        rows = rows.filter(TRANSFERUNKNOWN.PATH == Task.source, TRANSFERUNKNOWN.STATE == "N")
        return {"items": [
            {"task": task, "revision": version, "id": rid, "path": path}
            for task, version, rid, path in rows.with_entities(
                Task.id, Task.latest, TRANSFERUNKNOWN.ID, Task.source).order_by(Task.latest.desc())
        ]}


def checked_task(store, db, owner, task_id, revision):
    if any(type(v) is not int or not 0 < v < 2**63 for v in (task_id, revision)):
        raise ReviewError(STALE)
    task = store.scope(db, owner, True, directory=True).filter(
        Task.id == task_id, Task.latest == revision, Task.state == "identify"
    ).first()
    rid = task and json.loads(task.media).get("_unknown")
    row = rid and db.get(TRANSFERUNKNOWN, rid)
    if not row or row.STATE != "N" or not row.PATH or row.PATH != task.source:
        raise ReviewError(STALE)
    return task


def locate(store, owner, data, sources):
    with store.writer() as db:
        keys = ids(data)
        kind = data.get("from")
        paths, reviews = [], {}
        versions = data.get("revisions")
        if kind == "batch" and (not isinstance(versions, list) or len(keys) != len(versions)):
            raise ReviewError(STALE)
        for index, k in enumerate(keys):
            if kind == "unknown":
                row = db.get(TRANSFERUNKNOWN, k)
                if not row or row.STATE != "N" or not row.PATH:
                    raise ReviewError(STALE)
                paths.append(Path(row.PATH))
            elif kind == "history":
                row = db.get(TRANSFERHISTORY, k)
                if not row:
                    raise ReviewError(STALE)
                paths.append(exact_history_path(row.as_dict(), "SOURCE"))
            elif kind == "batch":
                task = checked_task(store, db, owner, k, versions[index])
                reviews[Path(task.source)] = {"id": k, "revision": task.latest}
                paths.append(Path(task.source))
            elif kind == "task":
                task = (
                    store.scope(db, owner, True, directory=True)
                    .filter(Task.id == k, Task.latest == data.get("revision"))
                    .first()
                )
                if not task or not task.source or task.state not in ("identify", "transfer_error"):
                    raise ReviewError("当前任务请在待处理里核对")
                if task.state == "identify":
                    checked_task(store, db, owner, k, data.get("revision"))
                    reviews[Path(task.source)] = {"id": k, "revision": task.latest}
                paths.append(Path(task.source))
            else:
                raise ReviewError(STALE)
    rootid = next(
        (
            k
            for k, r in sorted(sources.items(), key=lambda pair: -len(pair[1].parts))
            if all(r in path.parents or path == r for path in paths)
        ),
        None,
    )
    if rootid is None:
        raise ReviewError("来源不在可用目录中。请核对下载目录、监控目录和路径映射后重新打开。")
    root = sources[rootid]
    for p in paths:
        check_path(root, str(p.relative_to(root)))
    folder = paths[0].parent
    if len(paths) == 1 and paths[0].is_dir() and not disc(paths[0]):
        folder = paths[0]
        paths = [
            p
            for p in folder.iterdir()
            if p.is_file() and not p.is_symlink() and not p.name.startswith(".") and p.suffix.lower() in VIDEO
        ]
    if (
        len(paths) > 80
        or any(p.parent != folder for p in paths)
        or (len(paths) > 1 and any(p.is_dir() for p in paths))
    ):
        raise ReviewError("请按同一目录分批选择，原盘需单独整理")
    if any(not disc(p) and (not p.is_file() or p.suffix.lower() not in VIDEO) for p in paths):
        raise ReviewError("包含暂不支持的文件类型")
    return dict(
        source=rootid,
        folder=str(folder.relative_to(root)),
        chosen=[str(p.relative_to(root)) for p in paths],
        reviews={str(p.relative_to(root)): ref for p, ref in reviews.items()},
        movie=len(paths) == 1,
    )


def contained(path, which):
    return (
        any(root in path.parents for root in which.values())
        and path.resolve() == path
        and not any(p.startswith(".") for p in path.parts)
    )


def subtitles(p):
    entries = list(p.parent.iterdir())
    # A longer video stem owns its sidecars, e.g. Film.4K.zh.srt.
    versions = tuple(x.stem + "." for x in entries if x.name.startswith(p.stem + ".")
                     and x.suffix.lower() in VIDEO and x.stem != p.stem)
    return sorted(
        x
        for x in entries
        if x.name.startswith(p.stem + ".")
        and not x.name.startswith(versions)
        and x.suffix.lower() in RMT_SUBEXT
        and not x.is_symlink()
        and x.is_file()
    )


def rename_stamp(p, owner, subs):
    return [
        "rename",
        owner,
        str(p),
        _file(p),
        p.stat().st_nlink,
        fingerprint([(str(x), _file(x)) for x in subs]),
    ]


def links(data, sources, library, signer, owner):
    root = sources.get(data.get("source"))
    path = check_path(root, data.get("key"))
    if path.is_dir():
        if disc(path):
            raise ReviewError("请选择视频文件所在目录")
        selected = [
            p
            for p in path.iterdir()
            if p.suffix.lower() in VIDEO and not p.name.startswith(".") and p.is_file() and not p.is_symlink()
        ]
        if not 1 <= len(selected) <= 80:
            raise ReviewError("此目录需包含 1 至 80 个视频，请进入子目录或单选文件")
    elif path.is_file() and path.suffix.lower() in VIDEO:
        selected = [path]
    else:
        raise ReviewError("请选择视频文件")
    paths = {}
    counts = {}
    for p in selected:
        st = p.stat()
        inode = (st.st_dev, st.st_ino)
        paths.setdefault(inode, set()).add(p)
        counts[inode] = st.st_nlink
    start = time.monotonic()
    incomplete = False

    def on_error(_):
        nonlocal incomplete
        incomplete = True

    wanted = {key for key, v in paths.items() if len(v) < counts[key]}
    for base in {**sources, **library}.values():
        if not wanted:
            break
        for folder, dirs, files in os.walk(base, onerror=on_error):
            if not wanted:
                break
            if time.monotonic() - start > 6:
                incomplete = True
                break
            dirs[:] = [d for d in dirs if not d.startswith(".") and not (Path(folder) / d).is_symlink()]
            for name in files:
                other = Path(folder) / name
                if name.startswith(".") or other.suffix.lower() not in VIDEO:
                    continue
                try:
                    st = other.lstat()
                    inode = (st.st_dev, st.st_ino)
                    if inode in wanted and other.resolve() == other:
                        paths[inode].add(other)
                        if len(paths[inode]) >= counts[inode]:
                            wanted.discard(inode)
                except OSError:
                    incomplete = True
    items = []
    for inode, found in paths.items():
        for f in sorted(found):
            if tuple(_file(f)[:2]) != inode:
                raise ReviewError(STALE)
            destination = contained(f, library) and not contained(f, sources)
            subs = subtitles(f)
            items.append(
                dict(
                    path=str(f),
                    name=f.name,
                    library=destination,
                    subtitles=[x.name for x in subs],
                    ticket=signer.dumps(rename_stamp(f, owner, subs)) if destination else None,
                )
            )
    return dict(items=items, count=sum(counts.values()), partial=incomplete or bool(wanted))


def rename(data, sources, library, signer, owner, *, preview=False):
    from web.action import history_delete_lock

    p = Path(str(data.get("path", "")))
    name = data.get("name")
    if not contained(p, library) or contained(p, sources) or p.suffix.lower() not in VIDEO:
        raise ReviewError("仅允许重命名片库中的文件")
    if (
        not isinstance(name, str)
        or not name.strip()
        or name.startswith(".")
        or Path(name).name != name
        or "\\" in name
        or Path(name).suffix != p.suffix
        or len(name.encode()) > 255
        or any(ord(c) < 32 for c in name)
    ):
        raise ReviewError("请保留扩展名，且不要包含路径")
    with history_delete_lock:
        subs = subtitles(p)
        stamp = rename_stamp(p, owner, subs)
        dst = p.with_name(name)
        if dst == p:
            raise ReviewError("请输入新的文件名")
        moves = {p: dst}
        if data.get("subtitles") is True:
            moves.update({s: s.with_name(dst.stem + s.name[len(p.stem) :]) for s in subs})
        entries = [
            {"source": str(src), "target": str(dest), "conflict": os.path.lexists(dest)}
            for src, dest in moves.items()
        ]
        if any(len(os.fsencode(d.name)) > 255 for d in moves.values()):
            raise ReviewError("新文件名或字幕文件名过长")
        blocked = any(entry["conflict"] for entry in entries)
        plan = ["rename-plan", stamp, fingerprint(entries)]
        if preview:
            verify(signer, data.get("ticket"), stamp)
            return {"moves": entries, "ticket": None if blocked else signer.dumps(plan)}
        if blocked:
            raise ReviewError("已有同名文件，请重新预览")
        verify(signer, data.get("ticket"), plan)
        stamps = {src: _file(src) for src in moves}
        staged = {}
        try:
            for src, dest in moves.items():
                os.link(src, dest, follow_symlinks=False)
                staged[src] = dest
            for src, dest in staged.items():
                if _file(dest) != stamps[src] or _file(src) != stamps[src]:
                    raise ReviewError(STALE)
                src.unlink()
        except Exception:
            for src, dest in staged.items():
                if _file(dest) != stamps[src]:
                    continue
                if not os.path.lexists(src):
                    os.link(dest, src, follow_symlinks=False)
                if _file(src) == stamps[src]:
                    dest.unlink()
            raise
    return {"message": f"已重命名 {len(moves)} 个文件，下载源与其他硬链接保持原名。"}


def check_downloads(paths):
    client = Downloader().default_client
    if not client or not hasattr(client, "get_replace_path"):
        raise ReviewError("无法核实下载任务，请保留下载源")
    jobs, failed = client.get_torrents()
    if failed or jobs is None:
        raise ReviewError("无法读取下载任务，请保留下载源")
    for job in jobs:
        root = job.get("save_path") or job.get("downloadDir")
        if not root:
            raise ReviewError("下载路径不明确，请保留下载源")
        base = Path(client.get_replace_path(root) or root)
        if any(base == p or base in p.parents for p in paths):
            raise ReviewError("此目录仍有下载或做种任务，请保留下载源")


def remove(store, op, data, signer, owner, sources, library):
    from web.action import history_delete_lock

    keys = ids(data)
    mode = data.get("mode")
    with history_delete_lock, store.writer() as db:
        model = TRANSFERUNKNOWN if mode == "unknown" else TRANSFERHISTORY
        rows = [db.get(model, k) for k in keys]
        if not all(rows):
            raise ReviewError(STALE)
        if mode == "unknown":
            if any(row.STATE != "N" or not row.PATH for row in rows):
                raise ReviewError(STALE)
            paths = [r.PATH for r in rows]
            if db.query(Task).filter(Task.source.in_(paths), Task.state == "copying").first():
                raise ReviewError("正在整理，请稍后再试")
            refs = data.get("reviews")
            reviewed = []
            if refs is not None:
                if not isinstance(refs, list) or len(refs) != len(keys):
                    raise ReviewError(STALE)
                for ref, row in zip(refs, rows):
                    if not isinstance(ref, dict):
                        raise ReviewError(STALE)
                    task = checked_task(store, db, owner, ref.get("id"), ref.get("revision"))
                    if task.source != row.PATH or json.loads(task.media)["_unknown"] != row.ID:
                        raise ReviewError(STALE)
                    reviewed.append(task)
            digest = fingerprint(keys, paths, refs)
        else:
            records = [r.as_dict() for r in rows]
            audit, mounts = load_path_audit(Config().get_config_path())
            plan = history_delete_plan(records, mode, audit, mounts)
            if not plan or any(
                not contained(p, {**sources, **library}) or p.suffix.lower() not in VIDEO | {".nfo"}
                for p in plan
            ):
                raise ReviewError("存在未授权目录、符号链接或非媒体文件，请重新核对")
            protected = [p for p in plan if contained(p, sources)]
            if protected:
                check_downloads(protected)
            paths = list(map(str, plan))
            digest = history_delete_token(records, mode, plan)
        stamp = [owner, "delete", mode, digest]
        if op == "remove-preview":
            return {"paths": paths, "ticket": signer.dumps(stamp)}
        verify(signer, data.get("ticket"), stamp)
        if mode != "unknown":
            delete_planned_files(plan)
        else:
            for task in reviewed:
                store.append(db, task, "handled", "已清理未识别记录，保留源文件")
                task.unread = 0
        for row in rows:
            db.delete(row)
    return {"message": "已移除未识别记录，文件保留" if mode == "unknown" else "已删除预览中的文件和整理记录"}


def handle(store, transfer, op, data, signer, owner):
    if op == "pending":
        return pending(store, owner, data)
    sources, groups = roots(store, transfer)
    library = {k: v for g in groups.values() for k, v in g.items()}
    try:
        if op == "locate":
            return locate(store, owner, data, sources)
        if op == "links":
            return links(data, sources, library, signer, owner)
        if op in ("rename", "rename-preview"):
            return rename(data, sources, library, signer, owner, preview=op == "rename-preview")
        return remove(store, op, data, signer, owner, sources, library)
    except ValueError as exc:
        raise ReviewError(str(exc)) from exc

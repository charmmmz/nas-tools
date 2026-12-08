import hashlib
import json
import os
import stat
import tempfile
from pathlib import Path

import log


DELETE_FIELDS = {
    "del_source": ("SOURCE",),
    "del_dest": ("DEST",),
    "del_all": ("SOURCE", "DEST"),
}


def history_path(history, field):
    directory = history.get(f"{field}_PATH")
    name = history.get(f"{field}_FILENAME")
    return os.path.join(directory, name) if directory and name else directory or name


def load_path_audit(directory):
    try:
        with (Path(directory) / "transfer-history-paths.json").open(encoding="utf-8") as file:
            audit = json.load(file)
        records = audit["records"]
        mounts = audit.get("mounts", {})
        if not isinstance(records, list) or not isinstance(mounts, dict) or any(
                not isinstance(key, str) or not isinstance(value, str) for key, value in mounts.items()):
            raise ValueError("路径补录文件格式无效")
        by_id = {int(record["id"]): record for record in records}
        if len(by_id) != len(records):
            raise ValueError("路径补录文件包含重复的整理记录 ID")
        return by_id, mounts
    except FileNotFoundError:
        return {}, {}
    except (OSError, TypeError, ValueError, KeyError) as error:
        log.error(f"【History】无法读取路径补录预览：{error}")
        return {}, {}


def audited_paths(history, audit):
    entry = audit.get(history["ID"])
    if not entry or (entry.get("source"), entry.get("destination")) != (
            history_path(history, "SOURCE"), history_path(history, "DEST")):
        return None
    for key in ("jellyfin", "jellyfin_host", "old_host_paths"):
        paths = entry.get(key, [])
        if not isinstance(paths, list) or any(not isinstance(path, str) or not path for path in paths):
            return None
    counts = entry.get("link_counts", [])
    jellyfin = entry.get("jellyfin", [])
    if (not isinstance(counts, list) or not jellyfin
            or len(counts) != len(jellyfin) or len(jellyfin) != len(entry.get("jellyfin_host", []))
            or any(type(count) is not int or count < 1 for count in counts)
            or any(not Path(path).is_absolute() or ".." in Path(path).parts for path in entry["jellyfin_host"])):
        return None
    return entry


def mounted_path(path, mounts, *, require_mount=False):
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("路径不是绝对文件路径")
    for original, mounted in sorted(mounts.items(), key=lambda pair: -len(pair[0])):
        root, target = Path(original), Path(mounted)
        if not root.is_absolute() or not target.is_absolute() or ".." in target.parts:
            raise ValueError("挂载路径配置无效")
        if path.is_relative_to(root):
            return target / path.relative_to(root)
    if require_mount:
        raise ValueError("NAS-Tool 未挂载此文件所在目录")
    return path


def current_library_paths(entry, mounts):
    return [mounted_path(path, mounts) for path in entry["jellyfin_host"]]


def current_path_preview(history, audit, mounts):
    entry = audited_paths(history, audit)
    if not entry:
        raise ValueError("此条目需要重新核对当前媒体库路径")
    try:
        verified = all(stat.S_ISREG(path.lstat().st_mode) for path in current_library_paths(entry, mounts))
    except OSError:
        verified = False
    return {
        "id": history["ID"],
        "title": history.get("TITLE") or "",
        "jellyfin": entry["jellyfin"],
        "verified": verified,
        "message": "" if verified else "NAS-Tool 暂时无法读取当前媒体库文件",
    }


def reclaim_space_preview(history, audit, mounts):
    entry = audited_paths(history, audit)
    if not entry or entry.get("reclaim_preview") is not True:
        raise ValueError("此条记录未启用释放空间预览")
    old_paths = entry.get("old_host_paths", [])
    if entry["link_counts"] != [2] or len(old_paths) != 1:
        raise ValueError("需要重新核对当前和旧媒体库的硬链接")
    current, = entry["jellyfin_host"]
    legacy, = old_paths
    current_mount = mounted_path(current, mounts, require_mount=True)
    legacy_mount = mounted_path(legacy, mounts, require_mount=True)
    if current_mount == legacy_mount:
        raise ValueError("当前和旧媒体库路径必须是两个不同的文件入口")
    try:
        current_info = current_mount.lstat()
        legacy_info = legacy_mount.lstat()
    except FileNotFoundError as error:
        raise ValueError("当前或旧媒体库文件已找不到，请重新核对") from error
    if (not stat.S_ISREG(current_info.st_mode) or not stat.S_ISREG(legacy_info.st_mode)
            or not os.path.samestat(current_info, legacy_info)
            or current_info.st_nlink != 2 or legacy_info.st_nlink != 2):
        raise ValueError("无法核实这两条路径是此文件仅有的硬链接")
    blocks = getattr(current_info, "st_blocks", None)
    preview = {"current_path": current, "legacy_path": legacy,
               "allocated_bytes": blocks * 512 if blocks is not None else None}
    # Keep the current library link available to the normal delete workflow if the second unlink fails.
    plan = {legacy_mount: stat_signature(legacy_info), current_mount: stat_signature(current_info)}
    return preview, plan


def stat_signature(info):
    return info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns


def file_signature(path, *, regular_only=False):
    info = path.lstat()
    if not (stat.S_ISREG(info.st_mode) or (not regular_only and stat.S_ISLNK(info.st_mode))):
        raise ValueError(f"{path} 不是可单独删除的文件")
    return stat_signature(info)


def exact_history_path(history, field):
    directory = history.get(f"{field}_PATH")
    name = history.get(f"{field}_FILENAME")
    if not directory or not name or Path(name).name != name or name in (".", ".."):
        raise ValueError(f"整理记录 {history['ID']} 缺少准确的文件路径")
    path = Path(directory) / name
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError(f"整理记录 {history['ID']} 的文件路径无效")
    return path


def mapped_delete_files(history, fields, entry, mounts):
    if not entry or len(entry["jellyfin_host"]) != 1:
        raise ValueError(f"整理记录 {history['ID']} 需要重新核对当前媒体库路径")
    current = mounted_path(entry["jellyfin_host"][0], mounts, require_mount=True)
    try:
        current_signature = file_signature(current, regular_only=True)
    except FileNotFoundError as error:
        raise ValueError(f"整理记录 {history['ID']} 的当前媒体库文件不存在：{current}") from error
    files = {"DEST": (current, current_signature)}
    if "SOURCE" in fields:
        source = mounted_path(exact_history_path(history, "SOURCE"), mounts, require_mount=True)
        try:
            source_signature = file_signature(source, regular_only=True)
        except FileNotFoundError as error:
            raise ValueError(f"整理记录 {history['ID']} 的源文件不存在，可单独删除媒体库文件") from error
        if source == current or source_signature[:2] != current_signature[:2]:
            raise ValueError(f"整理记录 {history['ID']} 的源文件与当前媒体库文件不匹配，可单独删除媒体库文件")
        files["SOURCE"] = (source, source_signature)
    return [files[field] for field in fields]


def historical_delete_files(history, fields):
    for field in fields:
        path = exact_history_path(history, field)
        try:
            yield path, file_signature(path)
        except FileNotFoundError as error:
            raise ValueError(f"历史文件不存在：{path}") from error


def history_delete_plan(histories, flag, audit, mounts):
    fields = DELETE_FIELDS.get(flag) if isinstance(flag, str) else None
    if not fields:
        raise ValueError("请选择要删除的历史文件")
    files = {}
    for history in histories:
        if history["ID"] in audit:
            planned = mapped_delete_files(history, fields, audited_paths(history, audit), mounts)
        else:
            planned = historical_delete_files(history, fields)
        for path, signature in planned:
            files[path] = signature
            nfo = path.with_suffix(".nfo")
            try:
                files[nfo] = file_signature(nfo)
            except FileNotFoundError:
                pass
    return files


def history_delete_token(histories, flag, plan):
    records = [(history["ID"], history.get("DATE"), history_path(history, "SOURCE"), history_path(history, "DEST"))
               for history in histories]
    preview = (records, flag, [(str(path), sig) for path, sig in plan.items()])
    return hashlib.sha256(json.dumps(preview, ensure_ascii=False).encode()).hexdigest()


def restore_staged_files(staged):
    errors = []
    for source, target in reversed(staged):
        try:
            os.link(target, source, follow_symlinks=False)
            target.unlink()
            target.parent.rmdir()
        except OSError as error:
            log.error(f"【History】恢复 {source} 失败，暂存路径为 {target}：{error}")
            errors.append(str(target))
    return errors


def delete_planned_files(plan, *, shared_links=None):
    staged = []
    try:
        for source, signature in plan.items():
            if file_signature(source) != signature:
                raise ValueError(f"文件已变化，请重新预览：{source}")
            directory = Path(tempfile.mkdtemp(prefix=".nastool-delete-", dir=source.parent))
            target = directory / source.name
            try:
                source.rename(target)
            except OSError:
                directory.rmdir()
                raise
            staged.append((source, target))
            if file_signature(target) != signature:
                raise ValueError(f"文件已变化，请重新预览：{source}")
        if shared_links is not None and any(target.lstat().st_nlink != shared_links for _, target in staged):
            raise ValueError("硬链接数已变化，请重新预览")
    except (OSError, ValueError) as error:
        restore_errors = restore_staged_files(staged)
        if restore_errors:
            raise ValueError(f"{error}。请检查暂存路径：{', '.join(restore_errors)}") from error
        raise

    for index, (_, target) in enumerate(staged):
        try:
            if shared_links is not None and target.lstat().st_nlink != shared_links - index:
                raise ValueError("硬链接数已变化，请重新预览")
            target.unlink()
        except (OSError, ValueError) as error:
            restore_errors = restore_staged_files(staged[index:])
            suffix = f"。请检查暂存路径：{', '.join(restore_errors)}" if restore_errors else ""
            raise ValueError(f"已删除 {index} 个文件。其余文件删除失败：{error}{suffix}") from error
        try:
            target.parent.rmdir()
        except OSError as error:
            log.warning(f"【History】无法清理空暂存目录 {target.parent}：{error}")

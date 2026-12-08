import os
from contextlib import ExitStack
from copy import copy
from pathlib import PurePosixPath
from shutil import disk_usage
from threading import Lock

import log
from config import Config


_switch_lock = Lock()
_request_timeout = {"timeout": (3, 5)}


def download_disks(config):
    disks = (config.get("qbittorrent") or {}).get("download_disks") or {}
    if not isinstance(disks, dict):
        return {}
    return {
        name: disk for name, disk in disks.items()
        if isinstance(name, str) and isinstance(disk, dict)
        and all(isinstance(disk.get(key), str) and _relative_path(disk[key], disk[key]) is not None for key in ("qb", "nas"))
    }


def _relative_path(path, root):
    if not isinstance(path, str) or not path or not isinstance(root, str) or not root:
        return None
    path = PurePosixPath(path)
    root = PurePosixPath(root)
    if not root.is_absolute() or root == PurePosixPath("/") or ".." in (*path.parts, *root.parts):
        return None
    return path.relative_to(root) if path.is_relative_to(root) else None


def _disk_name_for_path(disks, path):
    return max(
        (name for name, disk in disks.items() if _relative_path(path, disk["qb"]) is not None),
        key=lambda name: len(PurePosixPath(disks[name]["qb"]).parts),
        default="",
    )


def qbit_access_path(path):
    disks = download_disks(Config().get_config())
    name = _disk_name_for_path(disks, path)
    if not name:
        return path
    disk = disks[name]
    return str(PurePosixPath(disk["nas"]) / _relative_path(path, disk["qb"]))


def storage_status(api, config):
    prefs = api.app_preferences(requests_args=_request_timeout)
    path = prefs["save_path"]
    disks = download_disks(config)
    active = _disk_name_for_path(disks, path)
    choices = []
    for name, disk in disks.items():
        try:
            free = disk_usage(disk["nas"]).free if os.path.isdir(disk["nas"]) else None
        except OSError:
            free = None
        choices.append({"name": name, "free_bytes": free})
    return {"active": active, "path": path, "disk_root": disks[active]["qb"] if active else None,
            "disks": choices,
            "temp_path": prefs.get("temp_path") if prefs.get("temp_path_enabled") else None}


def _switch_path(path, old_root, new_root):
    rel = _relative_path(path, old_root)
    if rel is not None:
        return str(PurePosixPath(new_root) / rel)
    return path


def _require_writable(path):
    if not os.path.isdir(path) or not os.access(path, os.W_OK | os.X_OK):
        raise ValueError(f"NAS-Tool 无法写入目录 {path}")


def _retarget_rules(rules, source, target):
    updated = copy(rules)
    for index, rule in enumerate(rules):
        rel = _relative_path(rule.get("save_path"), source["qb"])
        if rel is not None:
            access = str(PurePosixPath(target["nas"]) / rel)
            _require_writable(access)
            rule = copy(rule)
            rule["save_path"] = str(PurePosixPath(target["qb"]) / rel)
            rule["container_path"] = access
            updated[index] = rule
    return updated


def switch_storage(api, name, expected_path):
    with _switch_lock:
        _switch_storage(api, name, expected_path)


def _switch_storage(api, name, expected_path):
    config = Config().get_config()
    disks = download_disks(config)
    target = disks.get(name)
    if not target:
        raise ValueError("请选择已配置的下载盘")

    prefs = api.app_preferences(requests_args=_request_timeout)
    old_path = prefs["save_path"]
    active = _disk_name_for_path(disks, old_path)
    if active == name:
        return
    if old_path != expected_path:
        raise ValueError("当前下载盘已变化，请刷新后重试")
    if not active:
        raise ValueError("请先把当前 qBittorrent 默认目录加入下载盘配置")
    source = disks[active]
    save_subdir = _relative_path(old_path, source["qb"])
    _require_writable(PurePosixPath(target["nas"]) / save_subdir)

    old_rules = config.get("downloaddir") or []
    new_rules = _retarget_rules(old_rules, source, target)
    categories = api.torrents_categories(requests_args=_request_timeout)
    old_categories = {
        label: entry["savePath"] for label, entry in categories.items()
        if _relative_path(entry.get("savePath"), source["qb"]) is not None
    }
    new_categories = {
        label: _switch_path(path, source["qb"], target["qb"]) for label, path in old_categories.items()
    }
    old_prefs = {"save_path": old_path}
    new_prefs = {"save_path": str(PurePosixPath(target["qb"]) / save_subdir)}
    old_temp = prefs.get("temp_path")
    new_temp = _switch_path(old_temp, source["qb"], target["qb"])
    if prefs.get("temp_path_enabled"):
        temp_subdir = _relative_path(old_temp, source["qb"])
        if temp_subdir is None:
            raise ValueError("请先将临时下载目录设在当前下载盘内")
        _require_writable(PurePosixPath(target["nas"]) / temp_subdir)
    if new_temp != old_temp:
        old_prefs["temp_path"] = old_temp
        new_prefs["temp_path"] = new_temp

    for torrent in api.torrents_info(requests_args=_request_timeout):
        if torrent.get("auto_tmm"):
            raise ValueError("当前有自动管理的种子。为保留已有任务的路径和管理方式，请先结束自动管理后再切盘。")

    restore = ExitStack()
    try:
        for label, path in new_categories.items():
            restore.callback(api.torrents_edit_category, name=label, save_path=old_categories[label],
                             requests_args=_request_timeout)
            api.torrents_edit_category(name=label, save_path=path, requests_args=_request_timeout)
        restore.callback(api.app_set_preferences, prefs=old_prefs, requests_args=_request_timeout)
        api.app_set_preferences(prefs=new_prefs, requests_args=_request_timeout)
        actual_prefs = api.app_preferences(requests_args=_request_timeout)
        actual_categories = api.torrents_categories(requests_args=_request_timeout)
        if any(PurePosixPath(actual_prefs[key]) != PurePosixPath(path) for key, path in new_prefs.items()) or any(
                PurePosixPath(actual_categories[label]["savePath"]) != PurePosixPath(path)
                for label, path in new_categories.items()):
            raise ValueError("qBittorrent 返回的目录与所选盘不一致")
        if new_rules != old_rules:
            updated_config = copy(config)
            updated_config["downloaddir"] = new_rules
            restore.callback(Config().save_config, config)
            Config().save_config(updated_config)
    except Exception as error:
        try:
            restore.close()
        except Exception:
            log.error("【qBittorrent】下载盘切换后恢复目录配置失败")
            raise ValueError("切换失败且部分设置未能恢复，请核对 qBittorrent 和 NAS-Tool 的下载目录") from error
        raise
    restore.pop_all()

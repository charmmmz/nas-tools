# -*- coding: utf-8 -*-

import hashlib
import json
import os
import re
import sqlite3
import uuid
from datetime import datetime
from threading import RLock


_SEARCH_TASKS = {}
_TASK_LOCK = RLock()


def new_search_id():
    """
    生成一次资源搜索的结果集标识。
    """
    return uuid.uuid4().hex


def build_search_result_key(content, ident_flag=True, filters=None, tmdbid=None, media_type=None):
    """
    生成可重复的搜索结果归属标识，用于同一媒体新结果覆盖旧结果。
    """
    media_type_key = normalize_media_type(media_type)
    tmdbid_value = str(tmdbid).strip() if tmdbid else ""
    if tmdbid_value and tmdbid_value != "0" and media_type_key:
        return f"tmdb:{media_type_key}:{tmdbid_value}"

    payload = {
        "content": _normalize_text(content),
        "ident": bool(ident_flag),
        "filters": _normalize_for_key(filters or {}),
        "media_type": media_type_key,
    }
    raw_key = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "query:%s" % hashlib.sha1(raw_key.encode("utf-8")).hexdigest()


def build_search_meta(search_word, filters=None, unident=False, tmdbid=None,
                      media_type=None, search_key=None, source=None, media_info=None,
                      result_status=None):
    """
    生成搜索历史与结果页复用的搜索元数据。
    """
    search_meta = {
        "search_word": search_word,
        "filters": filters or {},
        "unident": bool(unident),
        "tmdbid": str(tmdbid or ""),
        "media_type": normalize_media_type(media_type),
        "search_key": search_key,
    }
    if source:
        search_meta["source"] = source
    if result_status:
        search_meta["result_status"] = result_status
    poster = _media_info_image(media_info, "get_poster_image")
    if poster:
        search_meta["poster"] = poster
    backdrop = _media_info_image(media_info, "get_backdrop_image",
                                 default=False, original=True)
    if backdrop:
        search_meta["backdrop"] = backdrop
    return search_meta


def _media_info_image(media_info, method_name, **kwargs):
    if not media_info:
        return ""
    method = getattr(media_info, method_name, None)
    if not callable(method):
        return ""
    try:
        return method(**kwargs) if kwargs else method()
    except TypeError:
        try:
            return method()
        except Exception:
            return ""
    except Exception:
        return ""


def normalize_media_type(media_type):
    """
    将媒体类型统一成搜索结果表里使用的 MOV/TV/ANI。
    """
    if not media_type:
        return ""

    candidates = [
        getattr(media_type, "name", None),
        getattr(media_type, "value", None),
        media_type,
    ]
    mapping = {
        "MOVIE": "MOV",
        "MOV": "MOV",
        "电影": "MOV",
        "MOVIES": "MOV",
        "TV": "TV",
        "电视剧": "TV",
        "SERIES": "TV",
        "ANIME": "ANI",
        "ANI": "ANI",
        "动漫": "ANI",
    }
    for candidate in candidates:
        if candidate is None:
            continue
        value = str(candidate).strip()
        if not value:
            continue
        if "." in value:
            value = value.rsplit(".", 1)[-1]
        normalized = mapping.get(value.upper()) or mapping.get(value)
        if normalized:
            return normalized
    return str(media_type).strip().upper()


def _normalize_text(value):
    return re.sub(r"\s+", " ", str(value or "")).strip().lower()


def _normalize_for_key(value):
    if isinstance(value, dict):
        return {str(key): _normalize_for_key(value[key]) for key in sorted(value, key=lambda key: str(key))}
    if isinstance(value, (list, tuple, set)):
        normalized = [_normalize_for_key(item) for item in value]
        return sorted(normalized, key=lambda item: json.dumps(item, ensure_ascii=False, sort_keys=True))
    if isinstance(value, str):
        return _normalize_text(value)
    return value


def build_search_history(items):
    """
    按搜索结果集聚合搜索历史，包括未搜索到资源的记录。
    """
    histories = {}
    ordered_items = sorted(
        items or [],
        key=lambda item: (getattr(item, "SEARCH_TIME", None) or "", getattr(item, "ID", 0) or 0),
        reverse=True,
    )

    for item in ordered_items:
        search_id = getattr(item, "SEARCH_ID", None)
        if not search_id:
            continue
        search_meta = _decode_search_meta(getattr(item, "SEARCH_META", None))
        item_status = search_meta.get("result_status") or "success"
        item_has_results = item_status != "no_result"

        history = histories.setdefault(search_id, {
            "search_id": search_id,
            "search_key": getattr(item, "SEARCH_KEY", None) or "",
            "search_meta": search_meta,
            "latest_id": getattr(item, "ID", 0) or 0,
            "search_time": getattr(item, "SEARCH_TIME", None) or "",
            "torrent_count": 0,
            "media_count": 0,
            "site_count": 0,
            "sites": [],
            "has_results": item_has_results,
            "result_status": item_status,
            "title": "",
            "poster": getattr(item, "POSTER", None) or search_meta.get("poster", "") or "",
            "backdrop": getattr(item, "IMAGE", None) or search_meta.get("backdrop", "") or "",
            "_media_keys": set(),
            "_media_identity_keys": [],
            "_media_identity_seen": set(),
            "_sites": set(),
            "_first_title": _format_search_history_title(item),
        })

        history["latest_id"] = max(history["latest_id"], getattr(item, "ID", 0) or 0)
        item_search_time = getattr(item, "SEARCH_TIME", None) or ""
        if item_search_time > history["search_time"]:
            history["search_time"] = item_search_time

        if not item_has_results:
            continue

        history["has_results"] = True
        history["result_status"] = "success"
        history["torrent_count"] += 1

        media_key = (
            getattr(item, "TITLE", None) or "",
            getattr(item, "YEAR", None) or "",
            getattr(item, "TYPE", None) or "",
            getattr(item, "TMDBID", None) or "",
        )
        if media_key not in history["_media_keys"]:
            history["_media_keys"].add(media_key)
            history["media_count"] += 1
        media_identity = {
            "title": media_key[0],
            "year": media_key[1],
            "type": media_key[2],
            "tmdbid": media_key[3],
        }
        identity_key = tuple(media_identity.values())
        if any(media_identity.values()) and identity_key not in history["_media_identity_seen"]:
            history["_media_identity_seen"].add(identity_key)
            history["_media_identity_keys"].append(media_identity)

        site = getattr(item, "SITE", None)
        if site:
            history["_sites"].add(site)

        if not history["poster"]:
            history["poster"] = getattr(item, "POSTER", None) \
                or history["search_meta"].get("poster", "") or ""
        if not history["backdrop"]:
            history["backdrop"] = getattr(item, "IMAGE", None) \
                or history["search_meta"].get("backdrop", "") or ""

    result = []
    for history in histories.values():
        first_title = history.pop("_first_title") or history["search_id"]
        history.pop("_media_keys", None)
        history["media_keys"] = history.pop("_media_identity_keys", [])
        history.pop("_media_identity_seen", None)
        sites = sorted(history.pop("_sites", set()))
        history["sites"] = sites
        history["site_count"] = len(sites)
        if history["media_count"] > 1:
            history["title"] = f"{first_title} 等 {history['media_count']} 个媒体"
        else:
            history["title"] = first_title
        result.append(history)

    return sorted(
        result,
        key=lambda item: (item.get("search_time") or "", item.get("latest_id") or 0),
        reverse=True,
    )


def _format_search_history_title(item):
    title = getattr(item, "TITLE", None) or getattr(item, "TORRENT_NAME", None) or ""
    year = getattr(item, "YEAR", None)
    if title and year:
        return f"{title} ({year})"
    return title


def _decode_search_meta(search_meta):
    if not search_meta:
        return {}
    try:
        return json.loads(search_meta)
    except Exception:
        return {}


def is_search_history_marker(item):
    """
    判断记录是否只是用于保留零结果搜索历史的标记行。
    """
    search_meta = _decode_search_meta(getattr(item, "SEARCH_META", None))
    return search_meta.get("result_status") == "no_result"


def ensure_search_result_scope_schema(db_location):
    """
    兜底保证旧库具备按搜索轮次隔离结果所需的字段和索引。
    """
    if not db_location or not os.path.exists(db_location):
        return

    with sqlite3.connect(db_location) as conn:
        table = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='SEARCH_RESULT_INFO'"
        ).fetchone()
        if not table:
            return

        columns = {row[1] for row in conn.execute("PRAGMA table_info('SEARCH_RESULT_INFO')")}
        missing_columns = {
            "OWNER_KEY": 'ALTER TABLE "SEARCH_RESULT_INFO" ADD COLUMN "OWNER_KEY" TEXT',
            "SEARCH_ID": 'ALTER TABLE "SEARCH_RESULT_INFO" ADD COLUMN "SEARCH_ID" TEXT',
            "SEARCH_TIME": 'ALTER TABLE "SEARCH_RESULT_INFO" ADD COLUMN "SEARCH_TIME" TEXT',
            "SEARCH_KEY": 'ALTER TABLE "SEARCH_RESULT_INFO" ADD COLUMN "SEARCH_KEY" TEXT',
            "SEARCH_META": 'ALTER TABLE "SEARCH_RESULT_INFO" ADD COLUMN "SEARCH_META" TEXT',
        }
        for column, sql in missing_columns.items():
            if column not in columns:
                conn.execute(sql)

        conn.execute('CREATE INDEX IF NOT EXISTS ix_SEARCH_RESULT_INFO_OWNER_KEY '
                     'ON SEARCH_RESULT_INFO (OWNER_KEY)')
        conn.execute(
            'CREATE INDEX IF NOT EXISTS "ix_SEARCH_RESULT_INFO_SEARCH_ID" '
            'ON "SEARCH_RESULT_INFO" ("SEARCH_ID")'
        )
        conn.execute(
            'CREATE INDEX IF NOT EXISTS "ix_SEARCH_RESULT_INFO_SEARCH_TIME" '
            'ON "SEARCH_RESULT_INFO" ("SEARCH_TIME")'
        )
        conn.execute(
            'CREATE INDEX IF NOT EXISTS "ix_SEARCH_RESULT_INFO_SEARCH_KEY" '
            'ON "SEARCH_RESULT_INFO" ("SEARCH_KEY")'
        )


def search_result_matches(item, search_id=None):
    """
    判断搜索结果记录是否属于指定结果集。
    """
    if not search_id:
        return True
    return getattr(item, "SEARCH_ID", None) == search_id


def should_record_query_history(in_from, interactive_search_types=None):
    """
    判断 search_one_media 触发的搜索是否需要进入 Query 历史。
    """
    if in_from in (interactive_search_types or []):
        return True
    return _search_type_name(in_from) == "RSS"


def _search_type_name(search_type):
    if search_type is None:
        return ""
    name = getattr(search_type, "name", None)
    if name:
        return str(name)
    value = getattr(search_type, "value", None)
    if value:
        return str(value)
    return str(search_type)


def start_search_task(search_id, keyword=None, *, owner=None):
    """
    记录一个后台 Web 搜索任务已开始。
    """
    with _TASK_LOCK:
        # A mobile repeat may reuse its ID. Keep newest submissions first when
        # reading the active list, independently of the result history.
        _SEARCH_TASKS.pop((owner, search_id), None)
        _SEARCH_TASKS[owner, search_id] = {
            "search_id": search_id,
            "keyword": keyword,
            "started_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "state": "running",
            "code": None,
            "msg": "",
        }


def running_searches(*, owner):
    """Return only the caller's waiting rows, without fetching any search results."""
    if not owner:
        return []
    with _TASK_LOCK:
        return [
            {"search_id": task["search_id"], "title": task["keyword"] or "资源搜索",
             "started_at": task["started_at"]}
            for (user, _), task in reversed(_SEARCH_TASKS.items())
            if user == owner and task["state"] == "running"
        ]


def finish_search_task(search_id, code=0, msg="", *, owner=None):
    """
    记录一个后台 Web 搜索任务已结束。
    """
    with _TASK_LOCK:
        task = _SEARCH_TASKS.setdefault((owner, search_id), {
            "search_id": search_id,
            "keyword": None,
        })
        task.update({
            "state": "finished",
            "code": code,
            "msg": msg or "",
        })


def get_search_task(search_id, *, owner=None):
    """
    查询后台 Web 搜索任务状态。
    """
    with _TASK_LOCK:
        task = _SEARCH_TASKS.get((owner, search_id))
        return dict(task) if task else None

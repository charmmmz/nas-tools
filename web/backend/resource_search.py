"""Account-scoped resource history, with no tracker addresses or credentials in responses."""
import json
import re
from threading import Lock

from sqlalchemy import func

from app.db import MainDb
from app.db.models import SEARCHRESULTINFO as Result
from app.search_result_scope import finish_search_task, get_search_task


# A request already handed to an indexer may continue running. The worker
# surrenders its cancellation handle before touching history, so accepting
# a stop always means no results will be saved or replaced.
_active = set()
_lock = Lock()


def enable_stop(owner, search_id):
    if owner and search_id and (get_search_task(search_id, owner=owner) or {}).get("state") == "running":
        with _lock:
            _active.add((owner, search_id))


def can_stop(owner, search_id):
    with _lock:
        return (owner, search_id) in _active


def stop_search(owner, search_id):
    with _lock:
        if (owner, search_id) not in _active:
            return False
        _active.remove((owner, search_id))
        finish_search_task(search_id, code=-2, msg="搜索已停止", owner=owner)
        return True


def stopped(owner, search_id, *, close=False):
    if not owner or not search_id:
        return False
    with _lock:
        if close:
            _active.discard((owner, search_id))
        return (get_search_task(search_id, owner=owner) or {}).get("code") == -2


def stored_search(owner, search_id):
    """A no-result marker is a valid search. Deleted/expired results have no row."""
    if not owner or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", search_id):
        return None
    row = MainDb().query(Result.SEARCH_META, Result.TITLE).filter_by(
        OWNER_KEY=owner, SEARCH_ID=search_id
    ).order_by(Result.ID.desc()).first()
    if row is None:
        return None
    try:
        meta = json.loads(row.SEARCH_META or "{}")
    except (TypeError, ValueError):
        meta = {}
    if not isinstance(meta, dict):
        meta = {}
    return {**meta, "search_word": meta.get("search_word") or row.TITLE or ""}


def replay(meta):
    """Only replay search criteria saved by the server, never opaque URLs or caller-supplied IDs."""
    word = meta.get("search_word")
    if not isinstance(word, str) or not 0 < len(word.strip()) <= 250:
        return None
    params = {"async": True, "search_word": word.strip(), "unident": bool(meta.get("unident"))}
    if isinstance(meta.get("filters"), dict):
        params["filters"] = meta["filters"]
    mid = str(meta.get("tmdbid") or "")
    if not params["unident"] and re.fullmatch(r"(DB:)?[1-9]\d{0,15}", mid) and meta.get("media_type") in ("TV", "MOV", "ANI"):
        params.update(tmdbid=mid, media_type=meta["media_type"])
    return params


def upgrade_index(owner):
    """One latest search per exact movie or episode, no packs or loose title matches."""
    if not owner:
        return []
    db = MainDb()
    newest = db.query(func.max(Result.ID)).filter(
        Result.OWNER_KEY == owner, Result.SEARCH_ID.isnot(None), Result.TMDBID.isnot(None),
        Result.ENCLOSURE.isnot(None), Result.ENCLOSURE != "", Result.TYPE.in_(("MOV", "TV", "ANI"))
    ).group_by(Result.TYPE, Result.TMDBID, Result.ES_STRING)
    rows = db.query(Result.SEARCH_ID, Result.SEARCH_TIME, Result.TMDBID, Result.TYPE, Result.ES_STRING).filter(
        Result.OWNER_KEY == owner, Result.ID.in_(newest)
    ).order_by(Result.ID.desc())
    items = {}
    for row in rows:
        if (not re.fullmatch(r"[1-9]\d{0,15}", row.TMDBID or "")
                or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", row.SEARCH_ID or "")):
            continue
        kind = "MOV" if row.TYPE == "MOV" else "TV"
        season = episode = 0
        if kind == "TV":
            match = re.fullmatch(r"S(\d{1,3})\s*E(\d{1,4})", row.ES_STRING or "", re.I)
            if not match:
                continue
            season, episode = map(int, match.groups())
            if not season or not episode:
                continue
        key = f"{kind}:{row.TMDBID}"
        items.setdefault((key, season, episode), {"key": key, "search": row.SEARCH_ID,
                                                   "date": row.SEARCH_TIME, "season": season, "episode": episode})
    return list(items.values())

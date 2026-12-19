"""Warm public title translations for identified downloads before Jellyfin indexes them."""
import re
import time
import unicodedata

from sqlalchemy import func
from sqlalchemy.orm import Session

from app import library_search
from app.activity import ActivityLog, ISSUES, Task, WORKING, optional
from app.download_media_identity import tmdb_key
from app.utils.types import MediaServerType, MediaType
from config import Config

# Only the scheduler writes. Publish a snapshot so requests never wait for TMDB.
_titles = {}


def _fold(text):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())


def _language():
    return (Config().get_config("app") or {}).get("tmdb_language") or "zh-CN"


def matching_titles(query, years):
    suffix = re.fullmatch(r"(.+?)\s+((?:18|19|20)\d{2})", query) if years else None
    words = [word for token in (suffix[1] if suffix else query).split() if (word := _fold(token))]
    if not words:
        return []
    full_title = _fold(query) if suffix else None
    language = _language()
    return [key for (lang, key), (_, year, names) in _titles.items()
            if lang == language and any(
                (full_title and full_title in title) or
                ((not suffix or year == suffix[2]) and all(word in title for word in words))
                for title in names)]


@optional
def refresh_titles():
    from app.media import Media
    from app.mediaserver import MediaServer

    global _titles
    if (library_search.settings()["engine"] != "meilisearch"
            or MediaServer().get_type() != MediaServerType.JELLYFIN):
        _titles = {}
        return
    kind = func.json_extract(Task.media, "$.type")
    mid = func.json_extract(Task.media, "$.tmdbid")
    with Session(ActivityLog().engine) as db:
        rows = (db.query(kind, mid).filter(Task.state.in_(WORKING + ISSUES), mid != "")
                .group_by(kind, mid).order_by(func.max(Task.latest).desc()).limit(256).all())
    language = _language()
    pending = [(language, ":".join(key)) for row in rows if (key := tmdb_key(*row))]
    snapshot = {key: _titles[key] for key in pending if key in _titles}
    now = time.monotonic()
    due = [key for key in pending if key not in snapshot or snapshot[key][0] <= now]
    if due:
        media = Media()
        if not media.tmdb:
            _titles = {}
            return
        for key in due[:3]:
            kind, mid = key[1].split(":")
            movie = kind == "MOV"
            mtype = MediaType.MOVIE if movie else MediaType.TV
            try:
                data = media.get_tmdb_info(mtype=mtype, tmdbid=mid, chinese=False)
            except (OSError, ValueError, TypeError):
                data = None
            if not data or str(data.get("id")) != mid:
                snapshot[key] = (now + 600, "", ())
                continue
            field = "title" if movie else "name"
            year = (data.get("release_date" if movie else "first_air_date") or "")[:4]
            names = media.alternative_names(mtype, data) + [data.get(field), data.get("original_" + field)]
            snapshot[key] = (now + 86400, year, frozenset(_fold(name) for name in names if name))
    _titles = snapshot

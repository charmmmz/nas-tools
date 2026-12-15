"""Build the browser's film rows without exposing file paths or search history."""

import re
from collections import defaultdict

from app.library_specs import resolution, synced_movie_spec
from app.conf import ModuleConf
from app.db.media_db import MediaDb
from app.download_media_identity import build_download_identity_index, download_lookup_id, find_download_identity_for_torrent
from app.helper import DbHelper
from app.mediaserver import MediaServer
from app.search_result_scope import normalize_media_type
from web.backend.web_utils import WebUtils


GENRES = {
    kind: {g["value"]: g["name"] for g in ModuleConf.DISCOVER_FILTER_CONF[key]["with_genres"]["options"]}
    for kind, key in (("MOV", "tmdb_movie"), ("TV", "tmdb_tv"))
}


def search_films(keyword, source, page):
    media = WebUtils.search_media_infos(keyword=keyword, source=source, page=page)
    items = {}
    for row, film in WebUtils.rank_media_search(media, keyword, source):
        kind, mid = row["type"], str(row["tmdbid"])
        key = f"{kind}:{mid}"
        if kind not in GENRES or not re.fullmatch(r"(DB:)?[1-9]\d{0,15}", mid) or key in items:
            continue
        info = getattr(film, "tmdb_info", None) or {}
        genres = [g["name"] for g in info.get("genres") or [] if g.get("name")]
        if not genres:
            genres = [GENRES[kind][str(g)] for g in info.get("genre_ids") or [] if str(g) in GENRES[kind]]
        items[key] = {
            **{k: row[k] for k in ("title", "original_title", "type", "year", "image", "overview")},
            "key": key, "tmdbid": mid, "genres": genres, "backdrop": getattr(film, "backdrop_path", "") or "",
        }
        if kind == "TV" and getattr(film, "begin_season", None):
            items[key]["season"] = film.begin_season
        if row["vote"]:
            items[key]["rating"] = {"label": "豆瓣" if source == "douban" else "TMDB",
                                    "display": str(row["vote"])}
    # Both providers slice the matched media into pages of 20 before ranking.
    return list(items.values()), len(media) == 20


def add_library(items):
    media = MediaServer()
    server_type = media.get_type()
    if not server_type:
        return
    server = server_type.value
    ids = {item["tmdbid"] for item in items if item["tmdbid"].isdigit()}
    names = {name for item in items for name in (item["title"], item["original_title"]) if name}
    candidates = MediaDb().search_candidates(server, ids, names)
    for item in items:
        movie = item["type"] == "MOV"
        types = ("movie",) if movie else ("series", "show")
        rows = [r for r in candidates if (r.ITEM_TYPE or "").lower() in types]
        mid = item["tmdbid"] if item["tmdbid"].isdigit() else None
        matches = [r for r in rows if mid and str(r.TMDBID) == mid]
        if not matches and item["year"]:
            # Never override a conflicting TMDB id or mix movie and TV namespaces.
            titles = {item["title"], item["original_title"]} - {""}
            matches = [r for r in rows if (not mid or not r.TMDBID)
                       and str(r.YEAR) == item["year"] and titles.intersection((r.TITLE, r.ORGIN_TITLE))]
            if len({r.TMDBID for r in matches if r.TMDBID}) > 1:
                continue
        item["local"] = bool(matches)
        if matches:
            row = matches[0]
            item.update(media_server=server.lower(), item_id=row.ITEM_ID,
                        media_server_url=media.get_web_item_url(row.ITEM_ID) if row.ITEM_ID else "")
            if movie:
                item["resolution"] = synced_movie_spec(row).get("resolution", "")
                if server in ("Jellyfin", "Emby"):
                    item["library_id"] = row.ID


def add_subscriptions(items, details=False):
    db = DbHelper()
    for kind in ("MOV", "TV"):
        selected = {f["tmdbid"]: f for f in items if f["type"] == kind and
                    (f["tmdbid"].isdigit() or (details and re.fullmatch("DB:[1-9][0-9]{0,15}", f["tmdbid"])))}
        if not selected:
            continue
        for item in selected.values():
            item["subscriptions"] = []
        for row in db.search_subscriptions(kind, list(selected)):
            entry = {"id": row.ID}
            if details:
                entry.update(state=row.STATE, resolution=row.FILTER_PIX or "", upgrade=bool(row.OVER_EDITION))
            if kind == "TV":
                entry.update(season=row.SEASON, total=row.TOTAL, lack=row.LACK)
                if row.LACK and 0 < row.LACK <= (9999 if details else 5):
                    try:
                        missing = db.get_rss_tv_episodes(row.ID)
                    except (ValueError, TypeError):
                        missing = []
                    if missing and len(missing) == row.LACK:
                        entry["missing"] = sorted(missing)
            selected[str(row.TMDBID)]["subscriptions"].append(entry)


def add_task_identity(tasks):
    """Enrich a copy of the feed delta. A similar title is not evidence of a match."""
    if not tasks:
        return
    db = DbHelper()
    records = []
    for start in range(0, len(tasks), 400):
        batch = tasks[start:start + 400]
        records.extend(db.get_download_media_identities(
            download_ids=[download_lookup_id(t) for t in batch], torrent_names=[t.get("name") for t in batch],
        ))
    index = build_download_identity_index(records)
    # Automatic subscriptions can have a history entry but no search-result mapping.
    names = [task["name"] for task in tasks
             if task.get("name") and not find_download_identity_for_torrent(task, index)]
    history = defaultdict(set)
    for start in range(0, len(names), 400):
        for name, kind, mid in db.search_task_history(names[start:start + 400]):
            history[name].add((normalize_media_type(kind), mid))
    for task in tasks:
        name = task.get("name") or ""
        record = find_download_identity_for_torrent(task, index)
        if record:
            lookup_id = download_lookup_id(task)
            if record.DOWNLOAD_ID and str(record.DOWNLOAD_ID).lower() != lookup_id.lower():
                continue
            if lookup_id.isdigit() and len(lookup_id) < 40 and record.TORRENT_NAME != name:
                # Transmission can reuse numeric queue ids.
                continue
            kind, mid = normalize_media_type(record.TYPE), record.TMDBID
        elif len(history[name]) == 1:
            kind, mid = next(iter(history[name]))
        else:
            continue
        if not mid or kind not in ("MOV", "TV", "ANI"):
            continue
        task["film_key"] = f"{'MOV' if kind == 'MOV' else 'TV'}:{mid}"
        task["target"] = resolution(record.RESPIX if record else None) or resolution(name)
        if kind != "MOV":
            episode = re.search(r"(?i)(?:S(\d{1,3})[ ._-]*)?E(?:P)?(\d{1,4})(?:-E?(\d{1,4}))?", name)
            if episode:
                task["season"] = int(episode[1]) if episode[1] else None
                task["target"] = f"E{int(episode[2]):02}" + (f"–{int(episode[3]):02}" if episode[3] else "")

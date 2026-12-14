"""Read-only film detail projections for the Vue interface."""

import re
from pathlib import PurePosixPath

import log
from app.db.media_db import MediaDb
from app.media import DouBan, Media
from app.mediaserver import MediaServer
from app.utils.types import MediaType
from app.library_specs import source_specs


def _names(values, limit):
    names = [v if isinstance(v, str) else v.get("name") for v in values or []]
    return list(dict.fromkeys(n for n in names if isinstance(n, str) and n))[:limit]


def _art(path, size="w500"):
    if isinstance(path, str) and re.fullmatch(r"/[\w-]+\.(?:jpg|png|webp)", path):
        return "https://image.tmdb.org/t/p/" + size + path
    return ""


def _related(info, kind, mid):
    related = []
    for row in (info.get("recommendations") or {}).get("results") or []:
        title = row.get("title") or row.get("name")
        rid = str(row.get("id"))
        if not title or not rid.isdigit() or rid == mid:
            continue
        related.append({
            "key": f"{kind}:{rid}", "type": kind, "tmdbid": rid, "title": title,
            "original_title": row.get("original_title") or row.get("original_name"),
            "year": (row.get("release_date") or row.get("first_air_date") or "")[:4],
            "image": _art(row.get("poster_path")), "backdrop": _art(row.get("backdrop_path"), "w780"),
            "overview": row.get("overview"),
        })
        if len(related) == 3:
            break
    return related


def catalog(kind, mid):
    media_type = MediaType.MOVIE if kind == "MOV" else MediaType.TV
    if mid.startswith("DB:"):
        info = DouBan().get_douban_detail(doubanid=mid[3:], mtype=media_type)
        if not info:
            return None
        return {
            "title": info.get("title"), "original_title": info.get("original_title"),
            "year": info.get("year"), "overview": info.get("intro"),
            "genres": _names(info.get("genres"), 3), "directors": _names(info.get("directors"), 3),
            "cast": _names(info.get("actors"), 5), "vote": (info.get("rating") or {}).get("value"),
        }
    info = Media().get_tmdb_info(mtype=media_type, tmdbid=mid,
                                 append_to_response="credits,recommendations,alternative_titles")
    if not info or str(info.get("id")) != mid:
        return None
    credits = info.get("credits") or {}
    creators = info.get("created_by") or [r for r in credits.get("crew") or [] if r.get("job") == "Director"]
    last = info.get("last_episode_to_air") or {}
    seasons = [
        {"number": row["season_number"], "total": row.get("episode_count"), "date": row.get("air_date")}
        for row in info.get("seasons") or [] if (row.get("season_number") or 0) > 0
    ]
    return {
        "title": info.get("title") or info.get("name"),
        "original_title": info.get("original_title") or info.get("original_name"),
        "year": (info.get("release_date") or info.get("first_air_date") or "")[:4],
        "overview": info.get("overview"), "genres": _names(info.get("genres"), 3),
        "runtime_minutes": info.get("runtime") or (info.get("episode_run_time") or [None])[0],
        "vote": info.get("vote_average"), "directors": _names(creators, 3),
        "cast": _names(credits.get("cast"), 5), "seasons": seasons,
        "last_aired": {"season": last.get("season_number"), "episode": last.get("episode_number")} if last else None,
        "image": _art(info.get("poster_path")), "backdrop": _art(info.get("backdrop_path"), "w1280"),
        "related": _related(info, kind, mid),
    }


def _local_path(path):
    # Remote streams may contain signed URLs or credentials.
    path = str(path or "").replace("\\", "/")
    return path if re.match(r"^(?:[a-zA-Z]:)?/(?!/)", path) and "?" not in path and "#" not in path else ""


def _track(stream):
    name = stream.get("DisplayTitle") or stream.get("Language") or stream.get("Codec")
    if not name or "://" in name or "/" in name or "\\" in name:
        return "未标注"
    return name[:100]


def _versions(info, path, url, expose_paths):
    sources = info.get("MediaSources") or [info]
    for source in sources:
        streams = source.get("MediaStreams")
        if streams is None and len(sources) == 1:
            streams = info.get("MediaStreams")
        file = _local_path(source.get("Path") or ((info.get("Path") or path) if len(sources) == 1 else ""))
        video = next((s for s in streams or [] if s.get("Type") == "Video" and not s.get("IsExternal")), {})
        dynamic_range = str(video.get("VideoRangeType") or video.get("VideoRange") or "")
        spec = source_specs(source, streams, file)
        yield {
            **spec,
            "file": PurePosixPath(file).name if file else "",
            "folder": str(PurePosixPath(file).parent) if file and expose_paths else "",
            "url": url, "range": dynamic_range if re.fullmatch(r"[\w .+-]{1,45}", dynamic_range) else "",
            "languages": list(dict.fromkeys(
                s.get("Language", "").lower() for s in streams or [] if s.get("Type") == "Audio"
                and re.fullmatch(r"[a-zA-Z]{2,3}", s.get("Language") or "")
            )),
            "audio": [_track(s) for s in streams or [] if s.get("Type") == "Audio"],
            "subtitles": [{"label": _track(s), "external": bool(s.get("IsExternal"))}
                          for s in streams or [] if s.get("Type") == "Subtitle"] if streams is not None else None,
        }


def _episode_items(media, row, season):
    payload = media.server.film_episodes(row.ITEM_ID, season)
    episodes = payload.get("Items")
    if not isinstance(episodes, list) or (payload.get("TotalRecordCount") or 0) > len(episodes):
        raise ValueError("剧集列表不完整")
    for item in episodes:
        if item.get("IsMissing") or item.get("LocationType") == "Virtual":
            continue
        if item.get("ParentIndexNumber", season) != season:
            raise ValueError("季号不一致")
        n = item.get("IndexNumber")
        end = item.get("IndexNumberEnd") or n
        if type(n) is not int or not 0 < n <= end <= 9999 or end - n > 500:
            raise ValueError("集号不明确")
        for episode in range(n, end + 1):
            yield episode, item


def holdings(kind, mid, item_id, season, expose_paths, types):
    media = MediaServer()
    server = media.get_type()
    if not server:
        raise RuntimeError("未配置媒体服务器")
    matches = MediaDb().film_rows(server.value, types, tmdbid=mid if mid.isdigit() else None, item_id=item_id)
    matches.sort(key=lambda r: r.ITEM_ID != item_id)
    result = {"server": server.value.lower(), "versions": [], "episodes": {}, "local": bool(matches),
              "url": "", "complete": bool(matches) and server.value in ("Emby", "Jellyfin")}
    # The synchronized database can contain several copies in different libraries.
    for row in matches:
        if not re.fullmatch(r"[a-zA-Z0-9-]+", row.ITEM_ID or ""):
            result["complete"] = False
            continue
        url = media.get_web_item_url(row.ITEM_ID)
        result["url"] = result["url"] or url
        try:
            if kind == "TV":
                if server.value not in ("Jellyfin", "Emby"):
                    continue
                for number, item in _episode_items(media, row, season):
                    eid = str(item.get("Id") or "")
                    link = media.get_web_item_url(eid) if re.fullmatch(r"[a-zA-Z0-9-]+", eid) else ""
                    versions = result["episodes"].setdefault(str(number), [])
                    versions.extend(_versions(item, item.get("Path"), link, expose_paths))
                continue
            info = media.get_iteminfo(row.ITEM_ID) if server.value in ("Jellyfin", "Emby") else {}
            if not info:
                result["complete"] = False
            result["versions"].extend(_versions(info or {}, row.PATH, url, expose_paths))
        except Exception as exc:
            log.warn(f"【影片详情】无法读取完整馆藏：{type(exc).__name__}")
            result["complete"] = False
            if kind == "MOV":
                result["versions"].extend(_versions({}, row.PATH, url, expose_paths))
    return result

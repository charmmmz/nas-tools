"""Group the current server's shelf without returning paths, stream IDs or user data."""

import json
import re
from collections import defaultdict

from app.library_specs import source_specs


def shelf(rows, server, movie_types):
    works = {}
    files = defaultdict(lambda: defaultdict(list))
    missing = False
    for row in rows:
        mid = str(row.TMDBID or "")
        if not re.fullmatch(r"[1-9][0-9]{0,15}", mid):
            mid = ""
        kind = "MOV" if row.ITEM_TYPE in movie_types else "TV"
        item_id = str(row.ITEM_ID or "")
        if not re.fullmatch(r"[a-zA-Z0-9-]{1,128}", item_id):
            item_id = ""
        key = f"{kind}:{mid or 'local-' + str(row.ID)}"
        if key not in works:
            works[key] = {
                "key": key, "title": row.TITLE or row.ORGIN_TITLE or "未命名", "original_title": row.ORGIN_TITLE,
                "year": row.YEAR, "tmdbid": mid, "type": kind, "local": True,
                "item_id": item_id, "media_server": server.lower(),
                "image": f"/mediaserver/image?item_id={item_id}&image_type=Primary"
                if item_id and server in ("Jellyfin", "Emby") else "",
            }
        specs = json.loads(row.SHELF_SPECS or "[]")
        if not specs and kind == "MOV":
            specs = [source_specs({}, None, row.PATH)]
        if server in ("Jellyfin", "Emby") and (
                not row.SHELF_SPECS or any("lossless_surround" not in s for s in specs)):
            missing = True
        for spec in specs:
            files[key][(spec.get("season", 0), spec.get("episode", 0))].append(spec)

    for key, work in works.items():
        # For series, keep one example per distinct filter combination per season.
        # Never combine resolution, HDR or subtitles from different files.
        choices = {}
        seasons = defaultdict(int)
        for (season, episode), versions in sorted(files[key].items(), key=lambda pair: (-pair[0][0], pair[0][1])):
            if season:
                seasons[season] += 1
            for spec in versions:
                entry = {k: spec.get(k) for k in (
                    "resolution", "sound", "carrier", "effect", "chinese", "enhanced",
                    "lossless_surround", "default_audio", "best_audio",
                )}
                entry.update(count=len(versions), season=season, episode=episode)
                group = (season, spec.get("resolution"), spec.get("effect"), spec.get("chinese"), len(versions),
                         spec.get("lossless_surround"), spec.get("sound"), spec.get("carrier"))
                if not season:
                    entry["size"] = spec.get("size")
                    group = len(choices)
                choices.setdefault(group, entry)
        work.update(seasons=dict(seasons), choices=list(choices.values()))
    return {"server": server, "items": list(works.values()), "needsIndex": missing}

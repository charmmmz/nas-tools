"""Display the advertised picture until import, then only the matching library files."""
import json
import re
from collections import defaultdict

from app.db.media_db import MediaDb
from app.library_specs import file_match, resolution
from app.version_specs import dynamic_range


def declared_formats(media):
    result = {}
    pixels = resolution(media.get("resolution") or "")
    if pixels:
        result["resolution"] = pixels
    effect = media.get("effect") or ""
    if effect.lower() in ("vision", "plus"):
        result["effect"] = effect.lower()
    elif value := dynamic_range(effect):
        result["effect"] = value.split(" / ")[0]
    return result


def _verified(spec):
    if spec.get("basis") != "server":
        return {}
    inferred = spec.get("inferred") or []
    result = {}
    if spec.get("resolution") and ("resolution" not in inferred or spec.get("measured")):
        result["resolution"] = spec["resolution"]
    if spec.get("effect") and "range" not in inferred:
        result["effect"] = spec["effect"]
    if spec.get("enhanced") and "enhanced" not in inferred:
        result["enhanced"] = True
    if "audio" not in inferred:
        result.update({k: spec[k] for k in ("sound", "carrier") if spec.get(k)})
    return result


def _common(matches):
    # Treat the audio format and its carrier as a pair, including for season packs.
    first = matches[0]
    result = {key: value for key, value in first.items() if all(m.get(key) == value for m in matches)}
    if any((m.get("sound"), m.get("carrier")) != (first.get("sound"), first.get("carrier")) for m in matches):
        result.pop("sound", None)
        result.pop("carrier", None)
    return result


def library_formats(items, destinations):
    """One scoped lookup per inbox page. No live probes or changes to history/read state."""
    from app.mediaserver.media_server import MediaServer
    from app.utils.types import MediaServerType

    server = MediaServer().get_type()
    if server != MediaServerType.JELLYFIN:
        return
    ready = [item for item in items if item["id"] in destinations and item["events"]
             and item["events"][0]["detail"] == server.value]
    if not ready:
        return
    indexed = defaultdict(list)
    episodes = defaultdict(list)
    for row in MediaDb.activity_specs(server.value, {str(item["tmdbid"]) for item in ready}):
        try:
            specs = json.loads(row.SHELF_SPECS)
        except (TypeError, ValueError):
            continue
        if not isinstance(specs, list) or row.ITEM_TYPE not in ("Movie", "Series"):
            continue
        kind = "MOV" if row.ITEM_TYPE == "Movie" else "TV"
        for spec in specs:
            if not isinstance(spec, dict):
                continue
            key = spec.get("file_match")
            # Old single-version movie rows have an exact file path on the parent.
            if "file_match" not in spec and kind == "MOV" and len(specs) == 1:
                key = file_match(row.PATH)
            if key:
                indexed[kind, row.TMDBID, key].append(_verified(spec))
            elif "file_match" not in spec and kind == "TV":
                episodes[row.TMDBID, spec.get("season"), spec.get("episode")].append(_verified(spec))

    for item in ready:
        targets = destinations[item["id"]]
        if not targets:
            continue
        mid = str(item["tmdbid"])
        matches = []
        for path in targets:
            candidates = indexed.get((item["type"], mid, file_match(path)), [])
            # Legacy episodes lack file keys. Require one identifiable episode and one version.
            if not candidates and item["type"] == "TV" and len(targets) == 1:
                episode = re.fullmatch(r"S(\d+)E(\d+)", item.get("episode") or "", re.I)
                name = path.replace("\\", "/").rsplit("/", 1)[-1]
                if episode and re.search(r"(?i)(?<![a-z0-9])" + episode[0] + r"(?![a-z0-9])", name):
                    legacy = episodes.get((mid, int(episode[1]), int(episode[2])), [])
                    if len(legacy) == 1:
                        candidates = legacy
            if not candidates:
                break
            matches.extend(candidates)
        else:
            item["formats"] = _common(matches)

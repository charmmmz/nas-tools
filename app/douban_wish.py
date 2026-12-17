"""Selection rules for new Douban wishes. Stored once on the shared subscription."""
import json
import re

from app.version_specs import dynamic_range, medium, resolution_hint

CHOICES = {
    "source": ("Blu-ray", "WEB-DL", "REMUX"),
    "hdr": ("Dolby Vision", "HDR10+", "HDR10"),
    "audio": ("TrueHD", "DTS-HD MA", "Atmos"),
}
DEFAULTS = {
    "film": dict(target="2160", fallback="wait", library="skip", source=["Blu-ray"],
                 hdr=["Dolby Vision", "HDR10+"], audio=["TrueHD", "DTS-HD MA"]),
    "tv": dict(target="1080", fallback="wait", library="skip", source=["WEB-DL"],
               hdr=["HDR10+"], audio=["Atmos"]),
}
LOWER = {"2160": "1080", "1080": "720"}
PIX = {"2160": "4k", "1080": "1080p", "0": None}


def valid_rule(rule):
    return (isinstance(rule, dict) and set(rule) == set(DEFAULTS["film"])
            and rule["target"] in ("2160", "1080", "0")
            and rule["fallback"] in ("wait", "lower") and rule["library"] in ("skip", "upgrade")
            and all(isinstance(rule[k], list) and len(rule[k]) <= len(options)
                    and all(v in options for v in rule[k]) and len(set(rule[k])) == len(rule[k])
                    for k, options in CHOICES.items()))


def valid_preferences(value):
    return (isinstance(value, dict) and set(value) == {"enabled", "film", "tv"}
            and type(value["enabled"]) is bool and all(valid_rule(value[k]) for k in DEFAULTS))


def stored_rule(raw):
    if raw is None:
        return None
    try:
        value = json.loads(raw)
        if valid_rule(value):
            return value
    except (ValueError, TypeError):
        pass
    # Never turn an unreadable snapshot into an unrestricted download.
    return {}


def edited_rule(row, quality, upgrade=None):
    """An explicit per-title selection supersedes fallback, without changing the account preset."""
    raw = row.WISH_RULE
    rule = stored_rule(raw)
    if not rule:
        return raw
    if quality != row.FILTER_PIX:
        target = next((k for k, value in PIX.items() if value == quality), None)
        if target is None:
            # An advanced filter outside the wish picker uses the normal subscription matcher.
            return None
        rule.update(target=target, fallback="wait")
    if upgrade is not None:
        rule["library"] = "upgrade" if upgrade else "skip"
    return json.dumps(rule, ensure_ascii=False)


def rank(rule, resolution, source, hdr, audio, minimum=0):
    """Target beats fallback. Each preference category contributes at most one match."""
    if not rule or (minimum and int(resolution or 0) <= minimum):
        return None
    target = rule["target"]
    primary = target == "0" or resolution == target
    if not primary and (rule["fallback"] != "lower" or resolution != LOWER[target]):
        return None
    return (int(primary), sum((source in rule["source"], bool(set(rule["hdr"]).intersection(hdr)),
                               bool(set(rule["audio"]).intersection(audio)))))


def match_release(item, rule, minimum=0):
    name = (item.org_string or "").replace("_", " ")
    res = resolution_hint(name) or resolution_hint(getattr(item, "resource_pix", "") or "")
    if not res and (match := re.search(r"(?i)\d{3,4}x(720|1080|2160)\b", name)):
        res = match[1] + "p"
    source = medium(name, res).removeprefix("UHD ").replace("Remux", "REMUX")
    hdr = dynamic_range(name).replace("DV", "Dolby Vision").split(" / ")
    audio = [key for key, pattern in (("Atmos", r"\batmos\b"), ("TrueHD", r"\btrue[ .-]?hd\b"),
                                      ("DTS-HD MA", r"\bdts[ .-]?hd[ .-]?ma\b"))
             if re.search(pattern, name, re.I)]
    result = rank(rule, res.removesuffix("p") if res.endswith("p") else "", source, hdr, audio, minimum)
    if result is None:
        return False
    item._wish_rank = result
    return True


def library_pixels(server, media, season=None):
    """Highest verified resolution per episode (movie key 0), scoped to the exact library ID."""
    from app.db.media_db import MediaDb
    from app.library_specs import verified_resolution

    current = server.get_type()
    if not media.tmdb_id or not current:
        return {}
    found = {}
    types = ("Series", "series", "show") if season else ("Movie", "movie")
    for row in MediaDb().film_rows(current.value, types, tmdbid=str(media.tmdb_id)):
        try:
            specs = json.loads(row.SHELF_SPECS)
        except (ValueError, TypeError):
            return {}
        if not isinstance(specs, list) or not specs:
            return {}
        for spec in specs:
            if not isinstance(spec, dict) or (season and spec.get("season") != season):
                continue
            episode = spec.get("episode") if season else 0
            label = verified_resolution(spec)
            pixels = {"4K": 2160, "8K": 4320, "1080p": 1080, "1080i": 1080,
                      "720p": 720, "576p": 576, "480p": 480}.get(label)
            # An unverified second copy might already be the best version.
            found[episode] = max(found.get(episode, 0), pixels or 9999)
    return found


def library_check(downloader, media, rule, season=None, total=None):
    """Return presence, missing episodes and the resolution floor for an upgrade."""
    kwargs = {"total_ep": {season: total}} if season else {}
    exists, missing, _ = downloader.check_exists_medias(meta_info=media, **kwargs)
    if not rule or rule["library"] != "upgrade" or exists is None:
        return exists, missing, 0
    limit = int(rule["target"]) or 4320
    if not season:
        if not exists:
            return False, missing, 0
        floor = library_pixels(downloader.mediaserver, media).get(0)
        return not floor or floor >= limit, missing, floor or 0
    # Keep missing episodes eligible. Only upgrade an entire season when every
    # episode has a measured lower resolution, never replace a better episode.
    if not exists or not total:
        return exists, missing, 0
    known = library_pixels(downloader.mediaserver, media, season)
    floor = max(known.get(i, 9999) for i in range(1, int(total) + 1))
    if floor >= limit:
        return True, missing, 0
    return False, {media.tmdb_id: [dict(season=season, episodes=[], total_episodes=total)]}, floor

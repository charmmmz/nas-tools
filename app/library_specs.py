"""Technical metadata shared by the shelf index and live file inspector."""

import json
import re
from collections import defaultdict


def resolution(value):
    match = re.search(r"(?i)(?<![a-z0-9])(8k|4320p|4k|2160p|1080[pi]|720p|576p|480p)(?!\d)", value or "")
    if not match:
        return ""
    size = match[1].lower()
    return {"2160p": "4K", "4k": "4K", "4320p": "8K", "8k": "8K"}.get(size, size)


def video_specs(info):
    """Keep only the primary video's display values, never UserData or stream URLs."""
    from app.activity import display_media_size
    source = next(iter(info.get("MediaSources") or []), {})
    streams = source.get("MediaStreams") or info.get("MediaStreams") or []
    video = next((s for s in streams if s.get("Type") == "Video" and not s.get("IsExternal")), {})
    width, height = video.get("Width") or 0, video.get("Height") or 0
    size = source.get("Size") or info.get("Size")
    codec = str(video.get("Codec") or "").upper()
    return {
        "resolution": next((label for w, h, label in (
            (7680, 4320, "8K"), (3840, 2160, "4K"), (1920, 1080, "1080p"), (1280, 720, "720p")
        ) if width >= w or height >= h), ""),
        "codec": codec if re.fullmatch(r"[A-Z0-9._-]{1,24}", codec) else "",
        "size": display_media_size(size),
    }


def _words(stream):
    return " ".join(str(stream.get(k) or "") for k in ("Codec", "Profile", "Title", "DisplayTitle", "Language"))


def _chinese(subtitles):
    unknown = False
    for track in subtitles:
        if re.search(r"(?i)中文|中字|简中|繁中|簡中|简体|繁体|簡體|繁體|汉语|漢語|"
                     r"(?<![a-z])(zh|zho|chi|chs|cht|hans|hant|chinese|cmn|yue)(?![a-z])", _words(track)):
            return True
        lang = str(track.get("Language") or "").lower()
        if not re.fullmatch(r"[a-z]{2,3}([-_][a-z0-9]+)*", lang) or lang in ("und", "mul", "mis"):
            unknown = True
    return None if unknown else False


def _audio(label):
    label = label.replace("_", " ")
    if re.search(r"dts[ ._-]*:?[ ._-]*x\b", label, re.I):
        return "dtsx"
    if re.search(r"\batmos\b", label, re.I):
        return "atmos"
    if re.search(r"true[ ._-]*hd", label, re.I):
        return "thd"
    if re.search(r"dts[ ._-]*hd[ ._-]*(ma\b|master)|dtsma\b", label, re.I):
        return "ma"
    if re.search(r"e-?ac-?3|ddp|dd\+|digital[ ._-]*(plus|\+)", label, re.I):
        return "ddp"
    return ""


def _range(label):
    if re.search(r"dolby[ ._-]*vision|dovi|(?<![a-z])dv(?![a-z])", label, re.I):
        return "vision"
    if re.search(r"hdr[ ._-]*10[ ._-]*(plus|\+)", label, re.I):
        return "plus"
    if re.search(r"hdr[ ._-]*10", label, re.I):
        return "hdr"
    if re.search(r"(?<![a-z])sdr(?![a-z])", label, re.I):
        return "sdr"
    return ""


def source_specs(source, streams, path):
    """One file at a time. Unknown subtitle languages never establish a negative."""
    name = re.split(r"[/\\]", path or "")[-1] if not re.search(r"://|[?#]", path or "") else ""
    video = next((s for s in streams or [] if s.get("Type") == "Video" and not s.get("IsExternal")), {})
    audios = [s for s in streams or [] if s.get("Type") == "Audio"]
    subtitles = [s for s in streams or [] if s.get("Type") == "Subtitle"]
    spec = video_specs({"MediaSources": [source], "MediaStreams": streams})
    effect = str(video.get("VideoRangeType") or video.get("VideoRange") or "")
    audio = [_audio(_words(s)) for s in audios] if audios else [_audio(name)]
    tags = [tag for tag in ("atmos", "dtsx", "thd", "ma", "ddp") if tag in audio]
    # Atmos may be carried by TrueHD or DD+. Keep the transport of the same track.
    primary = audios[audio.index(tags[0])] if audios and tags else {}
    chosen = _words(primary) if audios else name
    carrier = _audio(re.sub("atmos", "", chosen, flags=re.I))
    return {
        **spec,
        "resolution": spec["resolution"] or resolution(name),
        "effect": _range(effect) or _range(_words(video)) or ("" if effect else _range(name)),
        "sound": tags[0] if tags else "",
        "carrier": carrier or (tags[0] if tags else ""),
        "chinese": _chinese(subtitles) if streams else None,
        "enhanced": bool(re.search(r"(?i)imax[ ._-]*enhanced", name)),
        "source": next((text for expr, text in (
            (r"remux", "原盘封装"), (r"blu[ ._-]*ray|bdrip", "蓝光"), (r"web[ ._-]*dl", "WEB-DL"),
            (r"web[ ._-]*rip", "WEBRip")
        ) if re.search(expr, name, re.I)), ""),
    }


def index_tracks(snapshot, fetch, progress):
    """Page streams separately from discovery; only persist the whitelisted summary."""
    versions = defaultdict(list)
    seen = set()
    expected = None
    offset = 0
    while True:
        data = fetch({
            "Recursive": True, "IncludeItemTypes": "Movie,Episode", "IsMissing": False,
            "EnableImages": False, "EnableUserData": False, "EnableTotalRecordCount": True,
            "Fields": "Path,MediaSources,MediaStreams", "StartIndex": offset, "Limit": 100,
            "SortBy": "SortName,DateCreated", "SortOrder": "Ascending",
        })
        items, total = data.get("Items"), data.get("TotalRecordCount")
        if (not isinstance(items, list) or type(total) is not int or (not items and offset < total)
                or offset + len(items) > total or (expected is not None and expected != total)):
            raise ValueError("规格列表不完整")
        expected = total
        for item in items:
            if not item.get("Id") or item["Id"] in seen:
                raise ValueError("规格分页重复或缺少编号")
            seen.add(item["Id"])
            tv = item.get("Type") == "Episode"
            key = str(item.get("SeriesId" if tv else "Id") or "")
            row = snapshot.get(key)
            if (not row or row["type"] != ("Series" if tv else "Movie")
                    or item.get("IsMissing") or item.get("LocationType") == "Virtual"):
                continue
            season, episode = (item.get("ParentIndexNumber"), item.get("IndexNumber")) if tv else (0, 0)
            end = (item.get("IndexNumberEnd") or episode) if tv else 0
            if tv and not (type(season) is int and 1 <= season <= 999
                           and type(episode) is int and type(end) is int and 1 <= episode <= end <= 9999
                           and end - episode <= 500):
                continue
            sources = item.get("MediaSources") or [item]
            for source in sources:
                streams = source.get("MediaStreams")
                if streams is None and len(sources) == 1:
                    streams = item.get("MediaStreams")
                path = source.get("Path") or (item.get("Path") if len(sources) == 1 else "")
                spec = source_specs(source, streams, path)
                for number in range(episode, end + 1):
                    versions[key].append({**spec, "season": season, "episode": number})
        offset += len(items)
        progress.update(ptype="mediasync", value=60 + round(39 * offset / max(total, 1), 1),
                        text=f"正在核对影音规格 {offset} / {total}")
        if offset >= total:
            break
    for key, row in snapshot.items():
        row["shelf_specs"] = json.dumps(versions[key], ensure_ascii=False, separators=(",", ":"))

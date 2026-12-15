"""One comparison vocabulary for media-server versions and unverified releases."""

import re


def pixels(value):
    return {"4K": "2160p", "8K": "4320p"}.get(value, value)


def resolution_hint(text):
    match = re.search(r"(?i)(?<![a-z0-9])(8k|4320p|4k|2160p|1080[pi]|720p|576p|480p)(?!\d)", text)
    return pixels(match[1].upper() if match[1].lower().endswith("k") else match[1].lower()) if match else ""


def medium(text, res):
    text = text.replace("_", " ").lower()
    uhd = bool(re.search(r"\buhd\b", text)) or res == "2160p"
    if re.search(r"\bremux\b", text):
        return "UHD Remux" if uhd else "Remux"
    if re.search(r"\b(?:blu[ .-]?ray|bd(?:25|50|66|100)?|bdmv)\b", text):
        return "UHD Blu-ray" if uhd else "Blu-ray"
    if re.search(r"\bweb[ .-]?dl\b", text):
        return "WEB-DL"
    if re.search(r"\bweb[ .-]?rip\b", text):
        return "WEBRip"
    if re.search(r"\b(?:bd|br)rip\b", text):
        return "BDRip"
    other = re.search(r"\b(web|hdtv|uhdtv|dvd|dvdrip|hdrip)\b", text)
    return other[1].upper() if other else ""


def dynamic_range(text):
    text = text.lower().replace("_", " ")
    dv = re.search(r"\b(?:dv|dovi|dolby[ .-]?vision)(?:with\w+)?\b|杜比视界", text)
    if re.search(r"hdr10(?:\+|plus)", text):
        hdr = "HDR10+"
    elif "hdr10" in text:
        hdr = "HDR10"
    elif re.search(r"\bhdr\b", text):
        hdr = "HDR"
    elif "hlg" in text:
        hdr = "HLG"
    else:
        hdr = ""
    if dv:
        return "DV / " + hdr if hdr else "DV"
    return hdr or ("SDR" if re.search(r"\bsdr\b", text) else "")


def video_codec(text):
    text = text.replace("_", " ").lower()
    if re.search(r"\b(hevc|[xh][. ]?265)\b", text):
        return "HEVC"
    if re.search(r"\b(avc|[xh][. ]?264)\b", text):
        return "H.264"
    other = re.search(r"\b(av1|vp9|vc-?1|mpeg-?2)\b", text)
    return other[1].upper() if other else ""


def depth_hint(text):
    match = re.search(r"(?i)\b(8|10|12)[ .-]?bit\b", text.replace("_", " "))
    return int(match[1]) if match else None


def codec_label(codec, depth):
    value = video_codec(codec) or codec
    return f"{value} · {depth} bit" if value and depth else value


def _subtitle_hint(name):
    if re.search(r"无(?:中|字)|无内嵌|no[ ._-]?subs?", name, re.I):
        return ""
    if re.search(r"中英双字|中英字幕", name):
        return "标注中英"
    simplified = re.search(r"简中|简体字幕|\bchs\b", name, re.I)
    traditional = re.search(r"繁中|繁体字幕|\bcht\b", name, re.I)
    if "简繁" in name or (simplified and traditional):
        return "标注简繁"
    if simplified or traditional:
        return "标注简中" if simplified else "标注繁中"
    return "标注中字" if re.search(r"中文字幕|中字", name) else ""


def release_specs(row):
    """Claims only. A release name cannot confirm the actual streams or their defaults."""
    name = (row.get("torrent_name") or "").replace("_", " ")
    res = resolution_hint(row.get("respix") or "") or resolution_hint(name)
    codec = row.get("video_encode") or ""
    tags = [t for t in row.get("audio_tags") or [] if t and t != "未标注"]
    audio = " / ".join(tags)
    if len(tags) == 1:
        channels = re.search(
            r"(?i)(?:true[ .-]?hd|atmos|dts(?:[ .:-]*x|[ .-]*hd(?:[ .-]*ma)?)?|dd[p+]?|e?ac-?3|aac|flac|l?pcm)"
            r"[ .-]*([1257]\.[01])(?!\d)", name)
        if channels:
            audio += " " + channels[1]
    return {
        "basis": "release", "res": res, "hdr": dynamic_range((row.get("reseffect") or "") + " " + name),
        "source": medium((row.get("restype") or "") + " " + name, res),
        "codec": codec_label(video_codec(codec) or video_codec(name), depth_hint(codec + " " + name)),
        "audio": audio, "subs": _subtitle_hint(name),
    }


def library_comparison(version):
    subs = version["subtitles"]
    subtitle = "" if subs is None else " / ".join(
        t["label"] + (" · 外挂" if t["external"] and not re.search(r"外挂|external", t["label"], re.I) else "")
        for t in subs) or "无字幕"
    audio = " / ".join(t["label"] for t in version["audio_tracks"])
    default, best = version["default_audio"], version["best_audio"]
    if default or best:
        audio = "默认 · " + (default or "未标注")
        if best:
            audio += "\n最佳 · " + ("同默认音轨" if any(t["is_default"] and t["is_best"]
                                                     for t in version["audio_tracks"]) else best)
    return {
        "basis": version["basis"], "res": pixels(version["resolution"]), "hdr": version["range"],
        "source": version["medium"], "codec": codec_label(version["codec"], version["bit_depth"]),
        "audio": audio, "subs": subtitle,
    }

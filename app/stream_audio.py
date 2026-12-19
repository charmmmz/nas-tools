"""Normalize one media source at a time. A spatial extension is not a codec."""

import re


def number(value, *, integer=True):
    if isinstance(value, bool):
        return None
    try:
        n = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if 0 < n < 2**53 and (not integer or n.is_integer()):
        return int(n) if integer else round(n, 3)
    return None


def display_label(stream):
    display = str(stream.get("DisplayTitle") or "").strip()
    title = str(stream.get("Title") or "").strip()
    if title and display == title:
        return ""
    return display.removeprefix(title + " - ") if title else display


def bitrate_text(rate):
    if not rate:
        return ""
    return f"{rate / 1e6:.2f} Mbps" if rate >= 1000000 else f"{rate / 1000:.0f} kbps"


_CODECS = {
    "dca": "DTS", "dts": "DTS", "dtsma": "DTS-HD MA", "dtshdma": "DTS-HD MA",
    "truehd": "TrueHD", "mlp": "MLP", "eac3": "DD+", "ac3": "Dolby Digital",
    "flac": "FLAC", "alac": "ALAC", "pcm": "PCM", "lpcm": "PCM", "opus": "Opus",
    "aac": "AAC", "aaclatm": "AAC", "mp3": "MP3", "vorbis": "Vorbis",
}
_LOSSLESS = {"DTS-HD MA", "TrueHD", "FLAC", "ALAC", "PCM", "MLP"}
_LOSSY = {"AAC", "DD+", "Dolby Digital", "MP3", "Opus", "Vorbis", "DTS-HD HRA"}
_MARKS = {"DTS-HD MA": "ma", "TrueHD": "thd", "DD+": "ddp", "Dolby Digital": "dd"}
_SPATIAL = {"Dolby Atmos": "atmos", "DTS:X": "dtsx"}
_LANG = {"eng": "英语", "en": "英语", "chi": "中文", "zho": "中文", "zh": "中文",
         "cmn": "普通话", "yue": "粤语", "jpn": "日语", "ja": "日语", "kor": "韩语",
         "fra": "法语", "fre": "法语", "por": "葡萄牙语", "spa": "西班牙语", "ita": "意大利语",
         "deu": "德语", "ger": "德语", "rus": "俄语"}


def _codec_hint(text):
    text = text.lower().replace("_", " ")
    for pattern, name in (
        (r"dts[ .-]*(?:hd[ .-]*)?(?:ma\b|master)", "DTS-HD MA"),
        (r"dts[ .-]*hd[ .-]*(?:hra|high res)", "DTS-HD HRA"),
        (r"true[ .-]*hd", "TrueHD"), (r"e-?ac-?3|ddp|dd\+|digital[ .-]*plus", "DD+"),
        (r"ac-?3|dolby digital", "Dolby Digital"), (r"\bl?pcm\b", "PCM"),
        (r"\bdts\b", "DTS"),
    ):
        if re.search(pattern, text):
            return name
    other = re.search(r"\b(aac|flac|alac|opus|vorbis|mp3)\b", text)
    return _CODECS[other[1]] if other else ""


def _codec(stream, profile, label):
    raw = str(stream.get("Codec") or "").strip().lower()
    key = re.sub(r"[-_ .]", "", raw)
    if key in ("", "unknown", "und", "none"):
        return _codec_hint(profile) or _codec_hint(label)
    if key in ("dts", "dca", "dtshd", "dtsx"):
        # A core DTS stream does not by itself establish Master Audio.
        for field in (profile, label):
            hint = _codec_hint(field)
            if hint.startswith("DTS"):
                return hint
        return "DTS"
    if re.fullmatch(r"pcm(?:[suf]\d+(?:le|be)?|bluray|dvd)?", key):
        return "PCM"
    return _CODECS.get(key, raw.upper() if re.fullmatch(r"[a-z0-9._-]{1,24}", raw) else "")


def _spatial(stream, profile, label, codec):
    value = str(stream.get("AudioSpatialFormat") or "").lower()
    if value not in ("", "unknown"):
        return {"dolbyatmos": "Dolby Atmos", "atmos": "Dolby Atmos", "dtsx": "DTS:X",
                "dtsximax": "DTS:X"}.get(value, "")
    for field in (profile, str(stream.get("Codec") or ""), label):
        if codec in ("", "DD+", "TrueHD") and re.search(r"(?i)\batmos\b", field):
            return "Dolby Atmos"
        if (not codec or codec.startswith("DTS")) and re.search(r"(?i)dts[ ._:-]*x\b", field):
            return "DTS:X"
    return ""


def _audio_track(stream, position):
    profile = str(stream.get("Profile") or "")
    label = display_label(stream)
    if not label and not stream.get("Codec") and not profile:
        label = str(stream.get("Title") or "")
    codec = _codec(stream, profile, label)
    spatial = _spatial(stream, profile, label, codec)
    language = str(stream.get("Language") or "").lower()
    if not re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})?", language) or language in ("und", "mul", "mis"):
        language = ""
    layout = str(stream.get("ChannelLayout") or "").strip()
    if not re.fullmatch(r"(?i)(?:\d{1,2}\.\d(?:\.\d)?(?:\([a-z]+\))?|mono|stereo|quad|surround)", layout):
        layout = ""
    channels = number(stream.get("Channels"))
    if not layout:
        hint = re.search(r"(?i)\b([1-9]\.[01]|stereo|mono)\b", label)
        if hint:
            candidate = hint[1].lower()
            count = {"mono": 1, "stereo": 2}.get(candidate)
            count = count or sum(map(int, candidate.split(".")))
            if not channels or channels == count:
                layout = candidate
    if not channels:
        channels = {"mono": 1, "stereo": 2, "quad": 4}.get(layout.lower())
        if re.match(r"^\d+\.", layout):
            channels = sum(map(int, layout.split("(")[0].split(".")))
    channel_label = {"mono": "1.0", "stereo": "2.0"}.get(layout.lower(), layout.split("(")[0])
    if not channel_label and channels:
        channel_label = f"{channels} 声道"
    rate = number(stream.get("BitRate"))
    lossless = stream.get("IsLossless")
    if type(lossless) is not bool:
        lossless = True if codec in _LOSSLESS else False if codec in _LOSSY else None
    surround = channels >= 6 if channels else None
    text = " ".join(str(stream.get(k) or "") for k in ("Title", "DisplayTitle"))
    commentary = stream.get("IsCommentary") is True or bool(re.search(
        r"(?i)\bcommentary\b|评论音轨|解说音轨|講評", text))
    score = not commentary and bool(re.search(r"(?i)\bisolated (?:score|music)\b|独立配乐", text))
    role = "评论音轨" if commentary else "独立配乐" if score else ""
    fields = [_LANG.get(language, language), role, codec, spatial, channel_label,
              "无损" if lossless else "", bitrate_text(rate)]
    index = stream.get("Index")
    return {
        "id": position, "index": index if type(index) is int and index >= 0 else None,
        "language": language, "codec": codec, "spatial": spatial,
        "channels": channels, "layout": layout, "channel_label": channel_label,
        "bitrate": rate, "lossless": lossless,
        "commentary": commentary, "isolated_score": score, "surround": surround,
        "is_default": False, "is_best": False,
        "file_default": stream.get("IsDefault") is True,
        "label": " · ".join(filter(None, fields)) or f"音轨 {position + 1}",
    }


def _rank(track):
    lossless, surround = bool(track["lossless"]), bool(track["surround"])
    return (lossless and surround, surround, lossless, bool(track["spatial"]), track["channels"] or 0,
            track["bitrate"] or 0, track["is_default"])


def audio_marks(fields):
    """Use exact fields of one normalized track, including older shelf labels."""
    if "评论音轨" in fields or "独立配乐" in fields:
        return "", ""
    carrier = next((_MARKS[f] for f in fields if f in _MARKS), "")
    return next((_SPATIAL[f] for f in fields if f in _SPATIAL), carrier), carrier


def audio_specs(source, audios, filename):
    tracks = [_audio_track(stream, i) for i, stream in enumerate(audios)]
    preferred = source.get("DefaultAudioStreamIndex")
    default = next((t for t in tracks if type(preferred) is int and t["index"] == preferred), None)
    if default is None:
        marked = [t for t, s in zip(tracks, audios) if s.get("IsDefault") is True]
        default = marked[0] if len(marked) == 1 else None
    if default:
        default["is_default"] = True
    candidates = [t for t in tracks if not t["commentary"] and not t["isolated_score"]
                  and (t["codec"] or t["spatial"] or t["channels"])]
    best = max(candidates, key=_rank, default=None)
    if best:
        best["is_best"] = True

    # All main tracks with a known format participate in ranking.
    primary = best
    if not tracks and filename:
        primary = _audio_track({"DisplayTitle": filename}, 0)
    sound, carrier = audio_marks((primary["codec"], primary["spatial"])) if primary else ("", "")
    return {
        "audio_tracks": tracks, "sound": sound, "carrier": carrier,
        "default_audio": default["label"] if default else None,
        "best_audio": best["label"] if best else None,
        "lossless_surround": any(t["lossless"] and t["surround"] for t in candidates),
    }

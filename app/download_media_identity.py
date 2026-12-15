# -*- coding: utf-8 -*-

import datetime
import json
import re
import sqlite3

from app.search_result_scope import normalize_media_type


def info_hash(value):
    """Transmission's queue number and qBittorrent's add acknowledgement are not hashes."""
    value = str(value or "").strip().lower()
    return value if re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", value) else ""


def tmdb_key(kind, mid):
    kind = normalize_media_type(kind)
    mid = str(mid or "").strip()
    if kind in ("MOV", "TV", "ANI") and re.fullmatch(r"[1-9][0-9]{0,15}", mid):
        # Animation and series share the TV namespace. Movies have their own IDs.
        return ("MOV" if kind == "MOV" else "TV", mid)


def download_payload(media, digest, search_result=None):
    """Preserve search details, but use the actual accepted torrent as the key."""
    payload = build_download_media_identity_payload(search_result) if search_result is not None else {}
    if not tmdb_key(payload.get("media_type"), payload.get("tmdbid")):
        payload.update(
            media_type=normalize_media_type(media.type), tmdbid=_value(media, "tmdb_id"),
            title=_value(media, "title"), year=_value(media, "year"),
            poster=_value(media, "poster_path"), image=_value(media, "backdrop_path"),
            overview=_value(media, "overview"),
        )
    payload["download_id"] = digest
    payload["torrent_name"] = payload.get("torrent_name") or _value(media, "org_string")
    for key, attr in (("respix", "resource_pix"), ("restype", "resource_type"),
                      ("poster", "poster_path"), ("image", "backdrop_path"),
                      ("effect", "resource_effect"), ("video_codec", "video_encode")):
        if not payload.get(key):
            payload[key] = _value(media, attr)
    return payload


def ensure_download_media_identity_schema(db_location):
    """
    Create the download-to-media identity table for existing SQLite databases.
    """
    if not db_location:
        return

    conn = sqlite3.connect(db_location)
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS DOWNLOAD_MEDIA_IDENTITY (
                ID INTEGER NOT NULL,
                DOWNLOAD_ID TEXT,
                TORRENT_NAME TEXT,
                TITLE TEXT,
                YEAR TEXT,
                TYPE TEXT,
                TMDBID TEXT,
                POSTER TEXT,
                IMAGE TEXT,
                OVERVIEW TEXT,
                RESPIX TEXT,
                RESTYPE TEXT,
                EFFECT TEXT,
                VIDEO_CODEC TEXT,
                AUDIO_CODEC TEXT,
                SEARCH_ID TEXT,
                SEARCH_RESULT_ID TEXT,
                CREATE_TIME TEXT,
                NOTE TEXT,
                PRIMARY KEY (ID)
            )
        """)
        _ensure_columns(conn, "DOWNLOAD_MEDIA_IDENTITY", {
            "RESPIX": "ALTER TABLE DOWNLOAD_MEDIA_IDENTITY ADD COLUMN RESPIX TEXT",
            "RESTYPE": "ALTER TABLE DOWNLOAD_MEDIA_IDENTITY ADD COLUMN RESTYPE TEXT",
            "EFFECT": "ALTER TABLE DOWNLOAD_MEDIA_IDENTITY ADD COLUMN EFFECT TEXT",
            "VIDEO_CODEC": "ALTER TABLE DOWNLOAD_MEDIA_IDENTITY ADD COLUMN VIDEO_CODEC TEXT",
            "AUDIO_CODEC": "ALTER TABLE DOWNLOAD_MEDIA_IDENTITY ADD COLUMN AUDIO_CODEC TEXT",
        })
        conn.execute("""
            CREATE INDEX IF NOT EXISTS ix_DOWNLOAD_MEDIA_IDENTITY_DOWNLOAD_ID
            ON DOWNLOAD_MEDIA_IDENTITY (DOWNLOAD_ID)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS ix_DOWNLOAD_MEDIA_IDENTITY_TORRENT_NAME
            ON DOWNLOAD_MEDIA_IDENTITY (TORRENT_NAME)
        """)
        conn.commit()
    finally:
        conn.close()


def extract_download_id(download_result):
    """
    Normalize downloader return shapes into a string id when one is available.
    """
    if download_result is None or isinstance(download_result, bool):
        return ""
    if isinstance(download_result, (str, int)):
        return str(download_result)
    if isinstance(download_result, dict):
        for key in ("id", "hash", "download_id", "gid"):
            value = _clean(download_result.get(key))
            if value:
                return value
        return ""
    for attr in ("id", "hash", "download_id", "gid"):
        value = _clean(getattr(download_result, attr, None))
        if value:
            return value
    return ""


def build_download_media_identity_payload(search_result, download_result=None):
    """
    Build a DbHelper-friendly payload from a SEARCH_RESULT_INFO row.
    """
    metadata = _metadata_from_search_result(search_result)
    return {
        "download_id": extract_download_id(download_result),
        "torrent_name": _value(search_result, "TORRENT_NAME", "torrent_name"),
        "title": _value(search_result, "TITLE", "title"),
        "year": _value(search_result, "YEAR", "year"),
        "media_type": normalize_media_type(_value(search_result, "TYPE", "type", "media_type")),
        "tmdbid": _value(search_result, "TMDBID", "tmdbid"),
        "poster": _value(search_result, "POSTER", "poster"),
        "image": _value(search_result, "IMAGE", "image"),
        "overview": _value(search_result, "OVERVIEW", "overview"),
        "respix": metadata.get("respix", ""),
        "restype": metadata.get("restype", ""),
        "effect": metadata.get("effect", ""),
        "video_codec": metadata.get("video_codec", ""),
        "audio_codec": metadata.get("audio_codec", ""),
        "search_id": _value(search_result, "SEARCH_ID", "search_id"),
        "search_result_id": _value(search_result, "ID", "id"),
        "create_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def build_download_identity_index(records):
    """
    Build lookup maps for active download tasks. Newer records should be passed first.
    """
    index = {
        "by_id": {},
        "by_name": {},
    }
    for record in records or []:
        download_id = _normalize_key(_value(record, "DOWNLOAD_ID", "download_id"))
        torrent_name = _normalize_key(_value(record, "TORRENT_NAME", "torrent_name"))
        if download_id:
            index["by_id"].setdefault(download_id, record)
        if torrent_name:
            index["by_name"].setdefault(torrent_name, record)
    return index


def download_lookup_id(torrent):
    """Keep the numeric Transmission id for controls, and use the hash for media."""
    explicit = info_hash(_value(torrent, "_digest", "hash", "hashString"))
    identifier = _value(torrent, "id", "hash", "download_id", "gid")
    return explicit or info_hash(identifier) or identifier


def find_download_identity_for_torrent(torrent, index):
    """
    Locate identity by downloader id/hash first, then by the raw torrent task name.
    """
    if not torrent or not index:
        return None
    download_id = _normalize_key(download_lookup_id(torrent))
    if download_id and download_id in index.get("by_id", {}):
        return index["by_id"][download_id]
    torrent_name = _normalize_key(_value(torrent, "name", "TORRENT_NAME", "torrent_name"))
    if torrent_name:
        record = index.get("by_name", {}).get(torrent_name)
        known_hash = info_hash(_value(record, "DOWNLOAD_ID", "download_id"))
        if not known_hash or known_hash == download_id:
            return record
    return None


def merge_download_identity(torrent, identity):
    """
    Add media identity fields to a downloading torrent dict in-place.
    """
    if not torrent or not identity:
        return torrent

    tmdbid = _value(identity, "TMDBID", "tmdbid")
    media_type = normalize_media_type(_value(identity, "TYPE", "media_type", "type"))
    title = _value(identity, "TITLE", "title")
    year = _value(identity, "YEAR", "year")
    poster = _value(identity, "POSTER", "poster")
    backdrop = _value(identity, "IMAGE", "image")
    overview = _value(identity, "OVERVIEW", "overview")
    respix = _value(identity, "RESPIX", "respix")
    restype = _value(identity, "RESTYPE", "restype")
    effect = _value(identity, "EFFECT", "effect")
    video_codec = _value(identity, "VIDEO_CODEC", "video_codec")
    audio_codec = _value(identity, "AUDIO_CODEC", "audio_codec")

    if tmdbid:
        torrent["tmdbid"] = tmdbid
    if media_type:
        torrent["type"] = media_type
        torrent["media_type"] = media_type
    if year:
        torrent["year"] = year
    if title:
        torrent["title"] = _format_title(title, year)
    if poster or backdrop:
        torrent["image"] = poster or backdrop
    if backdrop:
        torrent["backdrop"] = backdrop
    if overview:
        torrent["overview"] = overview
    if respix:
        torrent["respix"] = respix
    if restype:
        torrent["restype"] = restype
    if effect:
        torrent["effect"] = effect
    if video_codec:
        torrent["video_codec"] = video_codec
    if audio_codec:
        torrent["audio_codec"] = audio_codec
    return torrent


def _format_title(title, year):
    if not title or not year:
        return title
    suffix = f"({year})"
    if str(title).strip().endswith(suffix):
        return title
    return f"{title} {suffix}"


def _value(source, *keys):
    for key in keys:
        value = None
        if isinstance(source, dict):
            value = source.get(key)
        else:
            value = getattr(source, key, None)
        value = _clean(value)
        if value:
            return value
    return ""


def _ensure_columns(conn, table_name, column_sql):
    columns = {
        row[1]
        for row in conn.execute("PRAGMA table_info('%s')" % table_name)
    }
    for column, sql in column_sql.items():
        if column not in columns:
            conn.execute(sql)


def _metadata_from_search_result(search_result):
    res_type = _decode_json(_value(search_result, "RES_TYPE", "res_type"))
    search_meta = _decode_json(_value(search_result, "SEARCH_META", "search_meta"))
    torrent_name = _value(search_result, "TORRENT_NAME", "torrent_name")
    metadata = {
        "respix": _first_value(res_type.get("respix"), search_meta.get("respix"), search_meta.get("pix"),
                              ""),
        "restype": _first_value(res_type.get("restype"), search_meta.get("restype"), ""),
        "effect": _first_value(res_type.get("reseffect"), res_type.get("effect"), search_meta.get("effect"),
                               ""),
        "video_codec": _first_value(res_type.get("video_encode"), res_type.get("video_codec"),
                                    search_meta.get("video_codec"), ""),
        "audio_codec": _first_value(res_type.get("audio_encode"), res_type.get("audio_codec"),
                                    search_meta.get("audio_codec"), ""),
    }
    if any(not value for value in metadata.values()):
        parsed = _parse_media_metadata(torrent_name)
        for key, value in parsed.items():
            if not metadata.get(key) and value:
                metadata[key] = value
    return metadata


def _decode_json(value):
    if not value:
        return {}
    try:
        decoded = json.loads(value)
    except (TypeError, ValueError):
        return {}
    return decoded if isinstance(decoded, dict) else {}


def _parse_media_metadata(title):
    if not title:
        return {}
    try:
        from app.media.meta import MetaInfo
        media_info = MetaInfo(title=title)
    except BaseException:
        return {}
    return {
        "respix": _clean(getattr(media_info, "resource_pix", None)),
        "restype": _clean(getattr(media_info, "resource_type", None)),
        "effect": _clean(getattr(media_info, "resource_effect", None)),
        "video_codec": _clean(getattr(media_info, "video_encode", None)),
        "audio_codec": _clean(getattr(media_info, "audio_encode", None)),
    }


def _first_value(*values):
    for value in values:
        cleaned = _clean(value)
        if cleaned:
            return cleaned
    return ""


def _clean(value):
    if value is None:
        return ""
    text = str(value).strip()
    return "" if text in ("None", "null") else text


def _normalize_key(value):
    return _clean(value).casefold()

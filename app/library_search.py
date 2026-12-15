"""Read-only access to the Jellyfin search index. No index settings are changed."""
import hashlib
import json
import math
import os
import re
import tempfile
import threading
import time
from collections import OrderedDict
from pathlib import Path
from urllib.parse import urlsplit

import requests

from config import Config

DEFAULTS = {
    "engine": "local", "url": "", "index": "jellyfin-production", "key": "",
    "strategy": "all", "scope": "titles", "years": True, "fallback": True,
    "score": 0, "timeout": 1, "cache": 30,
}
TITLES = ["name", "sortName", "originalTitle", "localizedSearchTitles"]
METADATA = TITLES + ["genres", "tags", "studios", "productionYear"]
FULL = METADATA + ["overview", "tagline", "artists", "albumArtists", "seriesName"]
MOVIE = 'type = "MediaBrowser.Controller.Entities.Movies.Movie"'
SERIES = 'type = "MediaBrowser.Controller.Entities.TV.Series"'
_cache = OrderedDict()
_lock = threading.Lock()


class SearchUnavailable(Exception):
    pass


def settings_file():
    return Path(Config().get_config_path()) / "library-search.json"


def settings():
    try:
        return validate(json.loads(settings_file().read_text(encoding="utf-8")))
    except FileNotFoundError:
        return DEFAULTS.copy()


def validate(values, previous=None):
    if not isinstance(values, dict) or values.keys() - DEFAULTS.keys():
        raise ValueError("搜索配置格式错误")
    opts = {**DEFAULTS, **values}
    if not all(isinstance(opts[k], str) for k in ("url", "index", "key", "strategy", "scope", "engine")):
        raise ValueError("请检查搜索服务配置")
    opts["url"] = opts["url"].strip().rstrip("/")
    opts["index"] = opts["index"].strip()
    opts["key"] = opts["key"].strip()
    if previous and not opts["key"] and opts["url"] == previous["url"] and opts["index"] == previous["index"]:
        opts["key"] = previous["key"]
    if (opts["engine"] not in ("local", "meilisearch") or opts["scope"] not in ("titles", "metadata", "full")
            or opts["strategy"] not in ("all", "last", "frequency")
            or any(type(opts[k]) is not bool for k in ("years", "fallback"))):
        raise ValueError("请检查搜索范围与匹配策略")
    for key, minimum, maximum in (("timeout", 0.2, 10), ("cache", 0, 300), ("score", 0, 99)):
        if type(opts[key]) not in (float, int) or not minimum <= opts[key] <= maximum:
            raise ValueError("请检查超时、缓存和相关性设置")
    if opts["url"] or opts["engine"] == "meilisearch":
        parsed = urlsplit(opts["url"])
        if (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None
                or parsed.query or parsed.fragment or parsed.port == 0 or "\\" in opts["url"]):
            raise ValueError("请填写有效的 HTTP 或 HTTPS 地址")
        if not re.fullmatch(r"[\w-]{1,128}", opts["index"], re.ASCII):
            raise ValueError("请检查索引名称")
    if opts["engine"] == "meilisearch" and not re.fullmatch(r"[!-~]{1,1024}", opts["key"]):
        raise ValueError("请填写此地址和索引专用的搜索密钥")
    return opts


def public_settings(opts):
    return {**{k: v for k, v in opts.items() if k != "key"}, "has_key": bool(opts["key"])}


def save_settings(opts):
    path = settings_file()
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as f:
        json.dump(opts, f, ensure_ascii=False)
    try:
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)
    invalidate()


def invalidate():
    with _lock:
        _cache.clear()


def attributes(opts, allow_path):
    if opts["scope"] == "titles":
        return TITLES
    if opts["scope"] == "metadata":
        return METADATA
    return FULL + (["path"] if allow_path else [])


def _read(client, opts, payload, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise SearchUnavailable
    try:
        response = client.post(f'{opts["url"]}/indexes/{opts["index"]}/search', json=payload,
                               headers={"Authorization": "Bearer " + opts["key"]},
                               allow_redirects=False, timeout=remaining)
        if response.status_code != 200:
            raise SearchUnavailable
        result = response.json()
        if (not isinstance(result, dict) or not isinstance(result.get("hits"), list)
                or type(result.get("totalHits")) is not int or result["totalHits"] < len(result["hits"])):
            raise SearchUnavailable
        return result
    except (requests.RequestException, ValueError, OSError) as err:
        raise SearchUnavailable from err


def _lookup(opts, query, allow_path, probe=False):
    # Only the row ID and ranking leave the index. Exact totals require page/hitsPerPage.
    payload = {"q": query, "attributesToSearchOn": attributes(opts, allow_path),
               "matchingStrategy": opts["strategy"], "attributesToRetrieve": ["guid"],
               "page": 1, "hitsPerPage": 1 if probe else 1000, "showRankingScore": True,
               "rankingScoreThreshold": opts["score"] / 100}
    deadline = time.monotonic() + opts["timeout"]
    ranked = {}
    partial = False
    with requests.Session() as client:
        client.trust_env = False

        def collect(condition, level):
            nonlocal partial
            args = dict(payload, filter=condition)
            if level == 1:
                args["facets"] = ["parentId"]
            data = _read(client, opts, args, deadline)
            hits, total = data["hits"], data["totalHits"]
            for hit in hits:
                if not isinstance(hit, dict) or not isinstance(hit.get("guid"), str):
                    raise SearchUnavailable
                guid = hit["guid"].replace("-", "").lower()
                score = hit.get("_rankingScore", 0)
                if not re.fullmatch("[a-f0-9]{32}", guid) or type(score) not in (int, float) or not math.isfinite(score):
                    raise SearchUnavailable
                ranked[guid] = max(score, ranked.get(guid, 0))
            if not probe and len(hits) < total:
                if level == 0:
                    for kind in (MOVIE, SERIES):
                        collect(kind, 1)
                elif level == 1:
                    parents = data.get("facetDistribution", {}).get("parentId", {})
                    for parent in list(parents)[:32]:
                        if re.fullmatch(r"[a-fA-F0-9-]{32,36}", parent):
                            collect(f'{condition} AND parentId = "{parent}"', 2)
                else:
                    partial = True
            return total

        total = collect(f"({MOVIE} OR {SERIES})", 0)
    return sorted(ranked, key=ranked.get, reverse=True), partial or len(ranked) < total, total


def test_connection(opts):
    return _lookup(opts, "", False, probe=True)[2]


def lookup(opts, query, allow_path, version):
    # Only cache raw identities. Each request still joins against its current shelf and permissions.
    key = hashlib.sha256(json.dumps([opts, query, allow_path, version], sort_keys=True).encode()).digest()
    now = time.monotonic()
    with _lock:
        cached = _cache.get(key)
        if cached and cached[0] > now:
            _cache.move_to_end(key)
            return cached[1]
    result = _lookup(opts, query, allow_path)[:2]
    if opts["cache"] and not result[1]:
        with _lock:
            _cache[key] = (now + opts["cache"], result)
            while len(_cache) > 128:
                _cache.popitem(last=False)
    return result

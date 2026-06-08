# -*- coding: utf-8 -*-

from urllib.parse import urlencode

RATING_LABELS = {
    "tmdb": "TMDB",
    "trakt": "Trakt",
    "douban": "豆瓣",
    "bangumi": "Bangumi",
    "rotten_tomatoes": "RT",
    "metacritic": "MC",
    "imdb": "IMDb",
    "vote": ""
}

PERCENT_RATING_SOURCES = {"rotten_tomatoes", "metacritic"}


def build_rating(source, value, label=None, max_value=None, display=None):
    source = normalize_rating_source(source)
    parsed_value = parse_rating_value(value)
    if parsed_value is None or parsed_value <= 0:
        return None

    max_value = max_value or (100 if source in PERCENT_RATING_SOURCES else 10)
    label = label if label is not None else RATING_LABELS.get(source, source.upper())
    display = display or format_rating_display(source=source, value=parsed_value)

    return {
        "source": source,
        "label": label,
        "value": parsed_value,
        "max": max_value,
        "display": display
    }


def ensure_card_ratings(card, default_source=None):
    ratings = normalize_ratings(card.get("ratings"))
    if not ratings:
        source = infer_rating_source(card=card, default_source=default_source)
        rating = build_rating(source=source, value=card.get("vote"))
        ratings = [rating] if rating else []
    card["ratings"] = ratings
    return ratings


def normalize_ratings(ratings):
    result = []
    for rating in ratings or []:
        if not isinstance(rating, dict):
            continue
        normalized = build_rating(
            source=rating.get("source"),
            value=rating.get("value") if rating.get("value") is not None else rating.get("display"),
            label=rating.get("label"),
            max_value=rating.get("max") or rating.get("max_value"),
            display=rating.get("display")
        )
        if normalized:
            result.append(normalized)
    return merge_ratings(result)


def merge_ratings(*rating_groups):
    result = []
    seen_sources = set()
    for group in rating_groups:
        for rating in group or []:
            normalized = normalize_rating(rating)
            if not normalized:
                continue
            source = normalized.get("source")
            if source in seen_sources:
                continue
            seen_sources.add(source)
            result.append(normalized)
    return result


def normalize_rating(rating):
    if not isinstance(rating, dict):
        return None
    return build_rating(
        source=rating.get("source"),
        value=rating.get("value") if rating.get("value") is not None else rating.get("display"),
        label=rating.get("label"),
        max_value=rating.get("max") or rating.get("max_value"),
        display=rating.get("display")
    )


def infer_rating_source(card, default_source=None):
    source = default_source or card.get("source") or card.get("site") or "tmdb"
    source = normalize_rating_source(source)
    if source in ("", "recommend"):
        return "tmdb"
    return source


def normalize_rating_source(source):
    source = str(source or "").strip().lower().replace(" ", "_")
    aliases = {
        "豆瓣": "douban",
        "rt": "rotten_tomatoes",
        "tomatoes": "rotten_tomatoes",
        "rottentomatoes": "rotten_tomatoes",
        "rotten_tomatoes": "rotten_tomatoes",
        "internet_movie_database": "imdb",
        "imdb": "imdb",
        "metacritic": "metacritic"
    }
    return aliases.get(source, source)


def parse_rating_value(value):
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return round(float(value), 1)

    text = str(value).strip()
    if not text or text.upper() in ("N/A", "NONE", "NULL"):
        return None
    if text.endswith("%"):
        text = text[:-1]
    if "/" in text:
        text = text.split("/", 1)[0]
    try:
        return round(float(text), 1)
    except (TypeError, ValueError):
        return None


def format_rating_display(source, value):
    if source in PERCENT_RATING_SOURCES:
        return "%s%%" % int(round(value))
    return ("%0.1f" % value).rstrip("0").rstrip(".")


def fetch_external_ratings(imdbid, media_type=None, config=None, request=None):
    if not imdbid:
        return []
    config = config if config is not None else _load_config()
    omdb_api_key = _nested_config_value(config, ("ratings", "omdb_api_key")) \
        or _nested_config_value(config, ("omdb", "api_key")) \
        or _nested_config_value(config, ("app", "omdb_api_key"))
    if not omdb_api_key:
        return []
    return fetch_omdb_ratings(imdbid=imdbid, api_key=omdb_api_key, request=request)


def fetch_omdb_ratings(imdbid, api_key, request=None):
    if not imdbid or not api_key:
        return []
    if request is None:
        from app.utils import RequestUtils
        request = RequestUtils(timeout=5)
    url = "https://www.omdbapi.com/?%s" % urlencode({
        "apikey": api_key,
        "i": imdbid,
        "r": "json"
    })
    try:
        response = request.get_res(url)
        if not response or response.status_code != 200:
            return []
        data = response.json() or {}
    except Exception:
        return []

    source_map = {
        "Internet Movie Database": "imdb",
        "Rotten Tomatoes": "rotten_tomatoes",
        "Metacritic": "metacritic"
    }
    ratings = []
    for item in data.get("Ratings") or []:
        source = source_map.get(item.get("Source"))
        if not source:
            continue
        rating = build_rating(source=source, value=item.get("Value"))
        if rating:
            ratings.append(rating)
    return ratings


def _load_config():
    try:
        from config import Config
        return Config().get_config() or {}
    except Exception:
        return {}


def _nested_config_value(config, path):
    current = config or {}
    for key in path:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current

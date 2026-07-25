# -*- coding: utf-8 -*-

import json
import time
from threading import RLock


TMDB_RELEASE_DATES_CACHE_TYPE = "TMDBReleaseDatesCache"
TMDB_RELEASE_DATES_CACHE_TTL = 24 * 60 * 60
TMDB_RELEASE_DATES_EMPTY_CACHE_TTL = 6 * 60 * 60

_lock = RLock()


class TMDBReleaseDatesCache:
    def __init__(self,
                 dict_helper=None,
                 ttl_seconds=TMDB_RELEASE_DATES_CACHE_TTL,
                 empty_ttl_seconds=TMDB_RELEASE_DATES_EMPTY_CACHE_TTL,
                 now=None):
        if dict_helper:
            self._dict_helper = dict_helper
        else:
            from app.helper import DictHelper
            self._dict_helper = DictHelper()
        self._ttl_seconds = int(ttl_seconds or 0)
        self._empty_ttl_seconds = int(empty_ttl_seconds or 0)
        self._now = now or time.time

    def get_movie_release_dates(self, tmdbid):
        key = self.__movie_key(tmdbid)
        if not key:
            return None
        with _lock:
            value = self._dict_helper.get(TMDB_RELEASE_DATES_CACHE_TYPE, key)
        if not value:
            return None
        try:
            payload = json.loads(value)
        except (TypeError, ValueError):
            with _lock:
                self._dict_helper.delete(TMDB_RELEASE_DATES_CACHE_TYPE, key)
            return None
        expires_at = payload.get("expires_at")
        if expires_at and float(expires_at) <= self._now():
            with _lock:
                self._dict_helper.delete(TMDB_RELEASE_DATES_CACHE_TYPE, key)
            return None
        return payload.get("payload")

    def set_movie_release_dates(self, tmdbid, release_dates):
        key = self.__movie_key(tmdbid)
        if not key:
            return False
        payload = self.__plain(release_dates) or {}
        ttl_seconds = self._ttl_seconds if payload.get("results") else self._empty_ttl_seconds
        value = {
            "fetched_at": int(self._now()),
            "expires_at": int(self._now()) + ttl_seconds,
            "payload": payload
        }
        with _lock:
            return self._dict_helper.set(TMDB_RELEASE_DATES_CACHE_TYPE,
                                         key,
                                         json.dumps(value, ensure_ascii=False))

    def clear(self):
        with _lock:
            if hasattr(self._dict_helper, "delete_type"):
                return self._dict_helper.delete_type(TMDB_RELEASE_DATES_CACHE_TYPE)
            from app.db import MainDb
            from app.db.models import SYSTEMDICT
            db = MainDb()
            deleted = db.query(SYSTEMDICT).filter(SYSTEMDICT.TYPE == TMDB_RELEASE_DATES_CACHE_TYPE).delete()
            db.commit()
            return deleted

    @staticmethod
    def __movie_key(tmdbid):
        try:
            tmdbid = int(tmdbid)
        except (TypeError, ValueError):
            return ""
        return "movie:%s:release_dates:v1" % tmdbid

    @staticmethod
    def __plain(value):
        if value is None:
            return {}
        if isinstance(value, list):
            return [TMDBReleaseDatesCache.__plain(item) for item in value]
        if isinstance(value, tuple):
            return [TMDBReleaseDatesCache.__plain(item) for item in value]
        if isinstance(value, dict):
            return {key: TMDBReleaseDatesCache.__plain(item) for key, item in value.items()}
        if hasattr(value, "items"):
            return {key: TMDBReleaseDatesCache.__plain(item) for key, item in value.items()}
        return value

# -*- coding: utf-8 -*-

import datetime
import hashlib
import json
import math
import time
from urllib.parse import quote

import log
from app.helper import DictHelper
from app.media.media import Media
from app.media.ratings import build_rating, fetch_external_ratings, merge_ratings
from app.utils.types import MediaType
from config import TMDB_IMAGE_ORIGINAL_URL, TMDB_IMAGE_W500_URL


LIBRARY_RECOMMENDATION_CACHE_TYPE = "LibraryRecommendationCache"
LIBRARY_RECOMMENDATION_POOL_SIZE = 20
LIBRARY_RECOMMENDATION_HISTORY_DAYS = 14
LIBRARY_RECOMMENDATION_DETAIL_TTL = 7 * 24 * 60 * 60


class LibraryRecommendationCache:
    def __init__(self, dict_helper=None, now=None):
        self._dict_helper = dict_helper or DictHelper()
        self._now = now or time.time

    def get_daily(self, scope, day):
        payload = self.__get("daily:%s" % scope)
        if not isinstance(payload, dict) or payload.get("day") != day:
            return None
        return payload.get("payload")

    def set_daily(self, scope, day, payload):
        return self.__set("daily:%s" % scope, {
            "day": day,
            "payload": payload
        })

    def get_recent(self, scope):
        payload = self.__get("recent:%s" % scope)
        return payload if isinstance(payload, list) else []

    def remember(self, scope, day, item_id):
        if not item_id:
            return False
        recent = [
            item for item in self.get_recent(scope)
            if isinstance(item, dict) and item.get("day") != day
        ]
        recent.insert(0, {"day": day, "item_id": str(item_id)})
        return self.__set(
            "recent:%s" % scope,
            recent[:LIBRARY_RECOMMENDATION_HISTORY_DAYS]
        )

    def get_detail(self, server_type, item_id):
        payload = self.__get("detail:%s:%s" % (server_type, item_id))
        if not isinstance(payload, dict):
            return None
        expires_at = payload.get("expires_at")
        if expires_at and float(expires_at) <= self._now():
            return None
        detail = payload.get("detail")
        return detail if isinstance(detail, dict) else None

    def set_detail(self, server_type, item_id, detail):
        if not isinstance(detail, dict) or not detail:
            return False
        return self.__set("detail:%s:%s" % (server_type, item_id), {
            "expires_at": int(self._now()) + LIBRARY_RECOMMENDATION_DETAIL_TTL,
            "detail": detail
        })

    def __get(self, key):
        value = self._dict_helper.get(LIBRARY_RECOMMENDATION_CACHE_TYPE, key)
        if not value:
            return None
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return None

    def __set(self, key, value):
        return self._dict_helper.set(
            LIBRARY_RECOMMENDATION_CACHE_TYPE,
            key,
            json.dumps(value, ensure_ascii=False)
        )


class LibraryRecommendationService:
    def __init__(self,
                 media_server=None,
                 media=None,
                 ratings_provider=None,
                 cache=None,
                 now=None,
                 pool_size=LIBRARY_RECOMMENDATION_POOL_SIZE):
        if media_server is None:
            from app.mediaserver import MediaServer
            media_server = MediaServer()
        self._media_server = media_server
        self._media = media or Media()
        self._ratings_provider = ratings_provider or fetch_external_ratings
        self._now = now or time.time
        self._cache = cache or LibraryRecommendationCache(now=self._now)
        self._pool_size = max(1, int(pool_size or LIBRARY_RECOMMENDATION_POOL_SIZE))

    def get_featured_movie(self, user_id=None, offset=0):
        server_type = self.__server_type()
        if server_type not in ("Emby", "Jellyfin"):
            return {"code": 1, "msg": "当前媒体服务器暂不支持馆内电影推荐"}

        user_id = str(user_id or "").strip()
        personalized = bool(user_id)
        scope = "%s:%s" % (server_type.lower(), user_id or "global")
        day = datetime.datetime.fromtimestamp(self._now()).strftime("%Y-%m-%d")
        daily = self._cache.get_daily(scope, day)
        library_version = self.__library_version()

        if not isinstance(daily, dict) \
                or not daily.get("items") \
                or daily.get("library_version") != library_version:
            try:
                source = self._media_server.get_library_recommendation_data(
                    user_id=user_id or None
                )
                ranked = self.rank_candidates(
                    candidates=(source or {}).get("candidates") or [],
                    history=(source or {}).get("history") or [],
                    seed="%s:%s" % (scope, day)
                )
            except Exception as err:
                log.error("【LibraryRecommend】查询馆内电影失败：%s" % err)
                return {"code": 1, "msg": "暂时无法读取媒体库推荐数据"}

            recent_ids = {
                str(item.get("item_id"))
                for item in self._cache.get_recent(scope)
                if isinstance(item, dict) and item.get("item_id")
            }
            unseen = [
                item for item in ranked
                if str(item.get("id")) not in recent_ids
            ]
            pool = (unseen or ranked)[:self._pool_size]
            if not pool:
                return {"code": 1, "msg": "媒体库中暂时没有符合条件的未看电影"}
            daily = {
                "personalized": personalized,
                "library_version": library_version,
                "items": pool
            }
            self._cache.set_daily(scope, day, daily)
            self._cache.remember(scope, day, pool[0].get("id"))

        items = daily.get("items") or []
        if not items:
            return {"code": 1, "msg": "媒体库中暂时没有符合条件的未看电影"}
        try:
            offset = max(0, int(offset or 0))
        except (TypeError, ValueError):
            offset = 0

        for step in range(len(items)):
            index = (offset + step) % len(items)
            item = items[index]
            detail = self.__enrich_item(server_type=server_type, item=item)
            if detail and detail.get("backdrop"):
                return {
                    "code": 0,
                    "personalized": bool(daily.get("personalized")),
                    "index": index,
                    "total": len(items),
                    "data": detail
                }

        return {"code": 1, "msg": "推荐候选暂时缺少可用的电影图片"}

    def rank_candidates(self, candidates, history, seed):
        taste = self.__taste_profile(history)
        now = self._now()
        ranked = []
        for item in candidates or []:
            if not self.__is_candidate(item):
                continue
            genres = [
                str(genre).strip()
                for genre in item.get("genres") or []
                if str(genre).strip()
            ]
            quality = self.__quality_score(item)
            taste_score, taste_genre = self.__taste_score(genres, taste)
            recent = self.__recent_score(item.get("date_created"), now)
            favorite = 1.0 if item.get("is_favorite") else 0.0
            exploration = self.__stable_random(seed, item.get("id"))
            score = (
                quality * 0.35
                + taste_score * 0.25
                + recent * 0.20
                + favorite * 0.10
                + exploration * 0.10
            )
            result = dict(item)
            result.update({
                "score": round(score, 6),
                "reason": self.__reason(
                    quality=quality,
                    taste_score=taste_score,
                    taste_genre=taste_genre,
                    recent=recent,
                    favorite=bool(favorite)
                )
            })
            ranked.append(result)
        return sorted(
            ranked,
            key=lambda item: (-item.get("score", 0), str(item.get("id") or ""))
        )

    @staticmethod
    def __is_candidate(item):
        if not isinstance(item, dict):
            return False
        if item.get("played"):
            return False
        try:
            if int(item.get("playback_position_ticks") or 0) > 0:
                return False
        except (TypeError, ValueError):
            return False
        return bool(
            item.get("id")
            and item.get("title")
            and item.get("overview")
            and item.get("tmdbid")
        )

    @staticmethod
    def __quality_score(item):
        scores = []
        try:
            community = float(item.get("community_rating"))
            if community > 0:
                scores.append((min(community / 10.0, 1.0), 0.7))
        except (TypeError, ValueError):
            pass
        try:
            critic = float(item.get("critic_rating"))
            if critic > 0:
                scores.append((min(critic / 100.0, 1.0), 0.3))
        except (TypeError, ValueError):
            pass
        if not scores:
            return 0.5
        total_weight = sum(weight for _, weight in scores)
        return sum(value * weight for value, weight in scores) / total_weight

    @staticmethod
    def __taste_profile(history):
        genre_weights = {}
        for index, item in enumerate((history or [])[:50]):
            weight = max(0.2, 1.0 - index / 60.0)
            for genre in item.get("genres") or []:
                genre = str(genre).strip()
                if genre:
                    genre_weights[genre] = genre_weights.get(genre, 0.0) + weight
        maximum = max(genre_weights.values()) if genre_weights else 0
        if not maximum:
            return {}
        return {
            genre: value / maximum
            for genre, value in genre_weights.items()
        }

    @staticmethod
    def __taste_score(genres, taste):
        matches = [
            (taste.get(genre, 0.0), genre)
            for genre in genres or []
            if taste.get(genre, 0.0) > 0
        ]
        if not matches:
            return 0.0, ""
        matches.sort(reverse=True)
        return (
            sum(value for value, _ in matches) / len(matches),
            matches[0][1]
        )

    @staticmethod
    def __recent_score(date_created, now):
        if not date_created:
            return 0.0
        try:
            created = datetime.datetime.fromisoformat(
                str(date_created).replace("Z", "+00:00")
            )
            if created.tzinfo:
                created_at = created.timestamp()
            else:
                created_at = time.mktime(created.timetuple())
            age_days = max(0.0, (now - created_at) / 86400.0)
            return math.exp(-age_days / 365.0)
        except (TypeError, ValueError, OverflowError):
            return 0.0

    @staticmethod
    def __stable_random(seed, item_id):
        digest = hashlib.sha256(
            ("%s:%s" % (seed, item_id)).encode("utf-8")
        ).digest()
        return int.from_bytes(digest[:8], "big") / float(2 ** 64 - 1)

    @staticmethod
    def __reason(quality, taste_score, taste_genre, recent, favorite):
        reasons = []
        if favorite:
            reasons.append("收藏未看")
        if taste_score >= 0.55 and taste_genre:
            reasons.append("因为你常看%s" % taste_genre)
        if recent >= 0.75:
            reasons.append("最近入库")
        if quality >= 0.72:
            reasons.append("高分未看")
        if not reasons:
            reasons.append("馆内精选")
        return " · ".join(reasons[:2])

    def __enrich_item(self, server_type, item):
        cached = self._cache.get_detail(server_type, item.get("id"))
        if cached:
            detail = dict(cached)
            detail["reason"] = item.get("reason") or detail.get("reason")
            detail["score"] = item.get("score")
            return detail

        tmdbid = item.get("tmdbid")
        try:
            tmdb_info = self._media.get_tmdb_info(
                mtype=MediaType.MOVIE,
                tmdbid=tmdbid
            ) or {}
        except Exception as err:
            log.warn("【LibraryRecommend】补充TMDB详情失败，ID=%s：%s" % (tmdbid, err))
            tmdb_info = {}

        poster = self.__tmdb_image(
            tmdb_info.get("poster_path"),
            TMDB_IMAGE_W500_URL
        )
        backdrop = self.__tmdb_image(
            tmdb_info.get("backdrop_path"),
            TMDB_IMAGE_ORIGINAL_URL
        )
        imdbid = item.get("imdbid") \
                 or (tmdb_info.get("external_ids") or {}).get("imdb_id") \
                 or tmdb_info.get("imdb_id") \
                 or ""
        tmdb_url = "https://www.themoviedb.org/movie/%s" % tmdbid
        tmdb_rating = build_rating(
            "tmdb",
            tmdb_info.get("vote_average"),
            url=tmdb_url
        )
        try:
            external_ratings = self._ratings_provider(
                imdbid,
                MediaType.MOVIE
            ) if imdbid else []
        except Exception as err:
            log.warn("【LibraryRecommend】补充外部评分失败，IMDb=%s：%s" % (imdbid, err))
            external_ratings = []
        ratings = merge_ratings([tmdb_rating], external_ratings)
        if not ratings:
            library_rating = build_rating(
                "vote",
                item.get("community_rating"),
                label="媒体库"
            )
            ratings = [library_rating] if library_rating else []

        runtime_ticks = item.get("runtime_ticks")
        try:
            runtime_minutes = int(round(int(runtime_ticks or 0) / 600000000))
        except (TypeError, ValueError):
            runtime_minutes = 0

        detail = {
            "id": str(item.get("id")),
            "tmdbid": tmdbid,
            "imdbid": imdbid,
            "title": item.get("title"),
            "original_title": item.get("original_title") or "",
            "year": item.get("year") or "",
            "overview": item.get("overview") or tmdb_info.get("overview") or "",
            "genres": item.get("genres") or [],
            "runtime_minutes": runtime_minutes,
            "poster": poster,
            "backdrop": backdrop,
            "poster_proxy": self.__image_proxy(poster),
            "backdrop_proxy": self.__image_proxy(backdrop),
            "ratings": ratings,
            "reason": item.get("reason"),
            "score": item.get("score"),
            "detail_route": "media_detail?type=MOV&id=%s" % tmdbid,
            "tmdb_url": tmdb_url
        }
        self._cache.set_detail(server_type, item.get("id"), detail)
        return detail

    def __server_type(self):
        server_type = self._media_server.get_type()
        return getattr(server_type, "value", server_type) or ""

    def __library_version(self):
        if not hasattr(self._media_server, "get_mediasync_status"):
            return ""
        try:
            status = self._media_server.get_mediasync_status() or {}
            return str(status.get("time") or "")
        except Exception:
            return ""

    @staticmethod
    def __tmdb_image(path, template):
        if not path:
            return ""
        if str(path).startswith("http"):
            return str(path)
        return template % path

    @staticmethod
    def __image_proxy(url):
        if not url:
            return ""
        return "/tmdb/image?url=%s" % quote(url, safe="")

import datetime
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from app.media.library_recommendation import LibraryRecommendationService
from app.media.ratings import build_rating
from app.mediaserver.client.emby import Emby
from app.mediaserver.client.jellyfin import Jellyfin
from app.utils.types import MediaServerType


FIXED_NOW = datetime.datetime(2026, 7, 27, 12, 0, 0).timestamp()


class FakeCache:
    def __init__(self):
        self.daily = {}
        self.recent = {}
        self.details = {}

    def get_daily(self, scope, day):
        return self.daily.get((scope, day))

    def set_daily(self, scope, day, payload):
        self.daily[(scope, day)] = payload
        return True

    def get_recent(self, scope):
        return self.recent.get(scope, [])

    def remember(self, scope, day, item_id):
        self.recent.setdefault(scope, []).insert(0, {
            "day": day,
            "item_id": str(item_id)
        })
        return True

    def get_detail(self, server_type, item_id):
        return self.details.get((server_type, str(item_id)))

    def set_detail(self, server_type, item_id, detail):
        self.details[(server_type, str(item_id))] = detail
        return True


class FakeMediaServer:
    def __init__(self, candidates, history=None):
        self.candidates = candidates
        self.history = history or []
        self.calls = []
        self.library_version = "2026-07-27 10:00:00"

    @staticmethod
    def get_type():
        return MediaServerType.EMBY

    def get_library_recommendation_data(self, user_id=None):
        self.calls.append(user_id)
        return {
            "candidates": self.candidates,
            "history": self.history
        }

    def get_mediasync_status(self):
        return {"time": self.library_version}


class FakeMedia:
    @staticmethod
    def get_tmdb_info(mtype, tmdbid):
        return {
            "poster_path": "/poster-%s.jpg" % tmdbid,
            "backdrop_path": "/backdrop-%s.jpg" % tmdbid,
            "vote_average": 8.1,
            "external_ids": {"imdb_id": "tt%s" % tmdbid}
        }


def movie(item_id, **overrides):
    payload = {
        "id": item_id,
        "title": "电影%s" % item_id,
        "original_title": "",
        "year": 2026,
        "overview": "简介",
        "genres": ["科幻"],
        "community_rating": 8.0,
        "critic_rating": 80,
        "date_created": "2026-07-26T12:00:00Z",
        "tmdbid": str(item_id),
        "imdbid": "tt%s" % item_id,
        "runtime_ticks": 72000000000,
        "is_favorite": False,
        "played": False,
        "playback_position_ticks": 0
    }
    payload.update(overrides)
    return payload


class LibraryRecommendationServiceTest(TestCase):
    def service(self, candidates, history=None, cache=None):
        return LibraryRecommendationService(
            media_server=FakeMediaServer(candidates, history),
            media=FakeMedia(),
            ratings_provider=lambda imdbid, media_type: [
                build_rating("imdb", 8.4)
            ],
            cache=cache or FakeCache(),
            now=lambda: FIXED_NOW,
            pool_size=20
        )

    def test_rank_excludes_watched_and_in_progress_movies(self):
        candidates = [
            movie("watched", played=True, community_rating=10),
            movie("progress", playback_position_ticks=100, community_rating=10),
            movie("missing-overview", overview=""),
            movie("science"),
            movie("drama", genres=["剧情"], community_rating=9.0,
                  date_created="2020-01-01T00:00:00Z")
        ]
        history = [
            movie("history-%s" % index, genres=["科幻"])
            for index in range(10)
        ]

        ranked = self.service(candidates, history).rank_candidates(
            candidates,
            history,
            seed="test"
        )

        self.assertEqual(ranked[0]["id"], "science")
        self.assertEqual(
            {item["id"] for item in ranked},
            {"science", "drama"}
        )
        self.assertIn("因为你常看科幻", ranked[0]["reason"])

    def test_daily_pool_is_reused_and_offset_changes_movie(self):
        cache = FakeCache()
        media_server = FakeMediaServer([
            movie("1", community_rating=9.0),
            movie("2", community_rating=8.5)
        ], [movie("history", genres=["科幻"])])
        service = LibraryRecommendationService(
            media_server=media_server,
            media=FakeMedia(),
            ratings_provider=lambda imdbid, media_type: [
                build_rating("imdb", 8.4)
            ],
            cache=cache,
            now=lambda: FIXED_NOW,
            pool_size=20
        )

        first = service.get_featured_movie(user_id="user-1", offset=0)
        second = service.get_featured_movie(user_id="user-1", offset=1)

        self.assertEqual(first["code"], 0)
        self.assertEqual(second["code"], 0)
        self.assertNotEqual(first["data"]["id"], second["data"]["id"])
        self.assertEqual(media_server.calls, ["user-1"])
        self.assertTrue(first["personalized"])
        self.assertTrue(first["data"]["backdrop_proxy"].startswith("/tmdb/image?url="))
        self.assertEqual(
            [rating["source"] for rating in first["data"]["ratings"]],
            ["tmdb", "imdb"]
        )

    def test_recent_daily_pick_is_suppressed_for_new_day(self):
        cache = FakeCache()
        scope = "emby:user-1"
        cache.recent[scope] = [{
            "day": "2026-07-26",
            "item_id": "1"
        }]
        service = self.service([
            movie("1", community_rating=10),
            movie("2", community_rating=8)
        ], cache=cache)

        result = service.get_featured_movie(user_id="user-1")

        self.assertEqual(result["code"], 0)
        self.assertEqual(result["data"]["id"], "2")

    def test_empty_user_uses_non_personalized_library_selection(self):
        media_server = FakeMediaServer([movie("1")])
        service = LibraryRecommendationService(
            media_server=media_server,
            media=FakeMedia(),
            ratings_provider=lambda *_: [],
            cache=FakeCache(),
            now=lambda: FIXED_NOW
        )

        result = service.get_featured_movie(user_id="")

        self.assertEqual(result["code"], 0)
        self.assertFalse(result["personalized"])
        self.assertEqual(media_server.calls, [None])

    def test_library_sync_version_invalidates_daily_pool(self):
        media_server = FakeMediaServer([movie("1")])
        service = LibraryRecommendationService(
            media_server=media_server,
            media=FakeMedia(),
            ratings_provider=lambda *_: [],
            cache=FakeCache(),
            now=lambda: FIXED_NOW
        )

        first = service.get_featured_movie(user_id="user-1")
        media_server.library_version = "2026-07-27 11:00:00"
        second = service.get_featured_movie(user_id="user-1")

        self.assertEqual(first["code"], 0)
        self.assertEqual(second["code"], 0)
        self.assertEqual(media_server.calls, ["user-1", "user-1"])


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def json(self):
        return self._payload

    def __bool__(self):
        return self.status_code < 400


class FakeRequest:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get_res(self, url, params=None):
        self.calls.append((url, params or {}))
        return self.responses.pop(0)


class JellyfinFamilyRecommendationAdapterTest(TestCase):
    item = {
        "Id": "movie-1",
        "Name": "电影",
        "OriginalTitle": "Movie",
        "ProductionYear": 2026,
        "Overview": "简介",
        "Genres": ["剧情"],
        "CommunityRating": 8.2,
        "CriticRating": 75,
        "DateCreated": "2026-07-26T12:00:00Z",
        "ProviderIds": {"Tmdb": "10", "Imdb": "tt10"},
        "RunTimeTicks": 72000000000,
        "UserData": {
            "Played": False,
            "IsFavorite": True,
            "PlaybackPositionTicks": 0
        }
    }

    def test_emby_returns_user_scoped_candidates_and_history(self):
        request = FakeRequest([
            FakeResponse({"Items": [self.item]}),
            FakeResponse({"Items": [self.item]})
        ])
        client = Emby.__new__(Emby)
        client._host = "http://emby/"
        client._apikey = "key"

        with patch("app.mediaserver.client.emby.RequestUtils",
                   return_value=request):
            result = client.get_library_recommendation_data("user-1")

        self.assertEqual(result["candidates"][0]["tmdbid"], "10")
        self.assertTrue(result["candidates"][0]["is_favorite"])
        self.assertEqual(len(result["history"]), 1)
        self.assertEqual(
            request.calls[0][0],
            "http://emby/emby/Users/user-1/Items"
        )
        self.assertEqual(request.calls[1][1]["Filters"], "IsPlayed")

    def test_jellyfin_returns_global_candidates_without_history(self):
        request = FakeRequest([
            FakeResponse({"Items": [self.item]})
        ])
        client = Jellyfin.__new__(Jellyfin)
        client._host = "http://jellyfin/"
        client._apikey = "key"

        with patch("app.mediaserver.client.jellyfin.RequestUtils",
                   return_value=request):
            result = client.get_library_recommendation_data()

        self.assertEqual(len(result["candidates"]), 1)
        self.assertEqual(result["history"], [])
        self.assertEqual(request.calls[0][0], "http://jellyfin/Items")
        self.assertFalse(request.calls[0][1]["EnableUserData"])

    def test_recommendation_user_id_rejects_path_characters(self):
        client = Emby.__new__(Emby)
        client._host = "http://emby/"
        client._apikey = "key"

        with self.assertRaises(ValueError):
            client.get_library_recommendation_data("../admin")


class LibraryFeaturedUiContractTest(TestCase):
    root = Path(__file__).resolve().parents[1]

    def test_index_loads_featured_movie_without_blocking_page_render(self):
        source = (self.root / "web/templates/index.html").read_text()

        self.assertIn('id="library-featured-shell"', source)
        self.assertIn('ajax_post("get_library_featured_movie"', source)
        self.assertIn("load_library_featured_movie(library_featured_offset + 1)", source)

    def test_media_server_settings_explicitly_select_recommendation_user(self):
        source = (
            self.root / "web/templates/setting/mediaserver.html"
        ).read_text()

        self.assertIn("电影推荐用户", source)
        self.assertIn('ajax_post("get_mediaserver_users"', source)
        self.assertIn("不会合并多个用户", source)

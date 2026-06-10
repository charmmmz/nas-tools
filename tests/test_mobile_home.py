# -*- coding: utf-8 -*-

from unittest import TestCase
from unittest.mock import patch

from app.utils.types import MediaType
from web.action import WebAction


class FakeTMDB:
    def __init__(self):
        self.language = None


class FakeMedia:
    def __init__(self):
        self.tmdb = FakeTMDB()
        self.trending_calls = []
        self.discover_calls = []
        self.detail_calls = []
        self.detail_infos = {}

    def get_tmdb_trending(self, mtype, time_window, page=1):
        media_key = "movie" if mtype == MediaType.MOVIE else "tv"
        self.trending_calls.append((media_key, time_window, page))
        return [{
            "id": "%s-%s" % (media_key, page),
            "title": "%s title" % media_key,
            "type": "MOV" if mtype == MediaType.MOVIE else "TV",
            "media_type": mtype.value,
            "year": "2026",
            "vote": 8.1,
            "image": "/%s.jpg" % media_key,
            "overview": "%s overview" % media_key
        }]

    def get_tmdb_discover(self, mtype, params=None, page=1):
        self.discover_calls.append((mtype, dict(params or {}), page))
        return [{
            "id": "%s-%s" % ("movie" if mtype == MediaType.MOVIE else "tv", page),
            "title": "Discover %s" % ("movie" if mtype == MediaType.MOVIE else "tv"),
            "type": "MOV" if mtype == MediaType.MOVIE else "TV",
            "media_type": mtype.value,
            "year": "2026",
            "vote": 7.8,
            "image": "/discover.jpg",
            "overview": "Discover overview"
        }]

    def get_tmdb_info(self, mtype, tmdbid):
        self.detail_calls.append((mtype, tmdbid))
        return self.detail_infos.get((mtype, tmdbid), {})


class FakeRecommendationService:
    def __init__(self, *args, **kwargs):
        self.calls = []

    def get_recommend(self, data):
        self.calls.append(dict(data))
        if data.get("subtype") == "movie":
            return {
                "code": 0,
                "Items": [
                    {
                        "id": 11,
                        "tmdbid": 11,
                        "title": "Trakt Movie 1",
                        "type": "MOV",
                        "media_type": "电影",
                        "year": "2026",
                        "vote": 8.2,
                        "image": "/movie-1.jpg",
                        "overview": "Movie overview",
                        "fav": False,
                        "rssid": ""
                    },
                    {
                        "id": 12,
                        "tmdbid": 12,
                        "title": "Trakt Movie 2",
                        "type": "MOV",
                        "media_type": "电影",
                        "year": "2026",
                        "vote": 7.9,
                        "image": "/movie-2.jpg",
                        "overview": "Movie 2 overview",
                        "fav": True,
                        "rssid": "rss-12"
                    }
                ]
            }
        return {
            "code": 0,
            "Items": [
                {
                    "id": 21,
                    "tmdbid": 21,
                    "title": "Trakt Show 1",
                    "type": "TV",
                    "media_type": "电视剧",
                    "year": "2026",
                    "vote": 8.5,
                    "image": "/show-1.jpg",
                    "overview": "Show overview",
                    "fav": False,
                    "rssid": ""
                }
            ]
        }


class MobileHomeFeedTest(TestCase):
    def setUp(self):
        self.action = object.__new__(WebAction)

    def test_recommend_uses_trakt_movie_and_show_recommendations(self):
        fake_service = FakeRecommendationService()

        with patch("web.action.RecommendationService", return_value=fake_service), \
                patch("web.action.Media", return_value=FakeMedia()):
            response = self.action.get_mobile_home({
                "group": "recommend",
                "page": 1,
                "language": "zh-CN"
            })

        self.assertEqual(response["code"], 0)
        self.assertEqual(response["group"], "recommend")
        self.assertEqual(response["filter"], "trakt")
        self.assertEqual(response["region"], "")
        self.assertEqual([item["title"] for item in response["items"]], [
            "Trakt Movie 1",
            "Trakt Show 1",
            "Trakt Movie 2"
        ])
        self.assertEqual(response["items"][0]["ratings"], [{
            "source": "trakt",
            "label": "Trakt",
            "value": 8.2,
            "max": 10,
            "display": "8.2"
        }])
        self.assertEqual(fake_service.calls, [
            {"type": "TRAKT", "subtype": "movie", "page": 1, "params": {}},
            {"type": "TRAKT", "subtype": "show", "page": 1, "params": {}}
        ])

    def test_trending_today_uses_movie_and_tv_day_endpoints(self):
        fake_media = FakeMedia()

        with patch("web.action.Media", return_value=fake_media), \
                patch("web.action.FileTransfer") as filetransfer_cls:
            filetransfer_cls.return_value.get_media_exists_flag.return_value = (False, "")

            response = self.action.get_mobile_home({
                "group": "trending",
                "filter": "today",
                "page": 1
            })

        self.assertEqual(response["code"], 0)
        self.assertEqual(fake_media.trending_calls, [
            ("movie", "day", 1),
            ("tv", "day", 1)
        ])
        self.assertEqual([item["type"] for item in response["items"]], ["MOV", "TV"])
        self.assertEqual(response["items"][0]["ratings"], [{
            "source": "tmdb",
            "label": "TMDB",
            "value": 8.1,
            "max": 10,
            "display": "8.1",
            "url": "https://www.themoviedb.org/movie/movie-1"
        }])
        filetransfer_cls.return_value.get_media_exists_flag.assert_any_call(
            mtype="MOV",
            title="movie title",
            year="2026",
            mediaid="movie-1"
        )

    def test_trending_today_hydrates_external_ratings_for_detail_sheet(self):
        fake_media = FakeMedia()
        fake_media.detail_infos = {
            (MediaType.MOVIE, "movie-1"): {"external_ids": {"imdb_id": "ttmovie1"}},
            (MediaType.TV, "tv-1"): {"external_ids": {"imdb_id": "tttv1"}}
        }

        def fake_external_ratings(imdbid, media_type):
            return [{
                "source": "rotten_tomatoes",
                "label": "RT",
                "value": 86,
                "max": 100,
                "display": "86%",
                "url": "https://www.rottentomatoes.com/m/%s" % imdbid
            }]

        with patch("web.action.Media", return_value=fake_media), \
                patch("web.action.FileTransfer") as filetransfer_cls, \
                patch("web.action.fetch_external_ratings", side_effect=fake_external_ratings):
            filetransfer_cls.return_value.get_media_exists_flag.return_value = (False, "")

            response = self.action.get_mobile_home({
                "group": "trending",
                "filter": "today",
                "page": 1
            })

        self.assertEqual(fake_media.detail_calls, [
            (MediaType.MOVIE, "movie-1"),
            (MediaType.TV, "tv-1")
        ])
        self.assertEqual(response["items"][0]["imdbid"], "ttmovie1")
        self.assertEqual(response["items"][0]["ratings"], [
            {
                "source": "tmdb",
                "label": "TMDB",
                "value": 8.1,
                "max": 10,
                "display": "8.1",
                "url": "https://www.themoviedb.org/movie/movie-1"
            },
            {
                "source": "rotten_tomatoes",
                "label": "RT",
                "value": 86.0,
                "max": 100,
                "display": "86%",
                "url": "https://www.rottentomatoes.com/m/ttmovie1"
            }
        ])

    def test_popular_streaming_uses_watch_region_and_flatrate(self):
        fake_media = FakeMedia()

        with patch("web.action.Media", return_value=fake_media), \
                patch("web.action.FileTransfer") as filetransfer_cls:
            filetransfer_cls.return_value.get_media_exists_flag.return_value = (True, "rss-1")

            response = self.action.get_mobile_home({
                "group": "popular",
                "filter": "streaming",
                "region": "cn",
                "page": 2
            })

        self.assertEqual(response["code"], 0)
        self.assertEqual(response["region"], "CN")
        self.assertEqual(fake_media.discover_calls[0][0], MediaType.MOVIE)
        self.assertEqual(fake_media.discover_calls[0][1]["watch_region"], "CN")
        self.assertEqual(fake_media.discover_calls[0][1]["with_watch_monetization_types"], "flatrate")
        self.assertEqual(fake_media.discover_calls[1][0], MediaType.TV)
        self.assertTrue(response["items"][0]["fav"])
        self.assertEqual(response["items"][0]["rssid"], "rss-1")

    def test_popular_streaming_hydrates_external_ratings_for_detail_sheet(self):
        fake_media = FakeMedia()
        fake_media.detail_infos = {
            (MediaType.MOVIE, "movie-1"): {"external_ids": {"imdb_id": "ttmovie1"}},
            (MediaType.TV, "tv-1"): {"external_ids": {"imdb_id": "tttv1"}}
        }

        def fake_external_ratings(imdbid, media_type):
            return [{
                "source": "imdb",
                "label": "IMDb",
                "value": 7.9,
                "max": 10,
                "display": "7.9",
                "url": "https://www.imdb.com/title/%s/" % imdbid
            }]

        with patch("web.action.Media", return_value=fake_media), \
                patch("web.action.FileTransfer") as filetransfer_cls, \
                patch("web.action.fetch_external_ratings", side_effect=fake_external_ratings):
            filetransfer_cls.return_value.get_media_exists_flag.return_value = (False, "")

            response = self.action.get_mobile_home({
                "group": "popular",
                "filter": "streaming",
                "region": "CN",
                "page": 1
            })

        self.assertEqual(fake_media.detail_calls, [
            (MediaType.MOVIE, "movie-1"),
            (MediaType.TV, "tv-1")
        ])
        self.assertEqual([rating["source"] for rating in response["items"][0]["ratings"]], ["tmdb", "imdb"])
        self.assertEqual(response["items"][0]["ratings"][1]["url"], "https://www.imdb.com/title/ttmovie1/")

    def test_popular_theaters_uses_movie_release_region(self):
        fake_media = FakeMedia()

        with patch("web.action.Media", return_value=fake_media), \
                patch("web.action.FileTransfer") as filetransfer_cls:
            filetransfer_cls.return_value.get_media_exists_flag.return_value = (False, "")

            response = self.action.get_mobile_home({
                "group": "popular",
                "filter": "theaters",
                "region": "US",
                "page": 1
            })

        self.assertEqual(response["code"], 0)
        self.assertEqual(len(fake_media.discover_calls), 1)
        self.assertEqual(fake_media.discover_calls[0][0], MediaType.MOVIE)
        self.assertEqual(fake_media.discover_calls[0][1]["region"], "US")
        self.assertEqual(fake_media.discover_calls[0][1]["with_release_type"], "2|3")

    def test_popular_rejects_invalid_region(self):
        response = self.action.get_mobile_home({
            "group": "popular",
            "filter": "streaming",
            "region": "USA",
            "page": 1
        })

        self.assertEqual(response["code"], 1)
        self.assertIn("地区", response["msg"])

    def test_language_is_normalized_and_applied_to_tmdb(self):
        fake_media = FakeMedia()

        with patch("web.action.Media", return_value=fake_media), \
                patch("web.action.FileTransfer") as filetransfer_cls:
            filetransfer_cls.return_value.get_media_exists_flag.return_value = ("0", "")

            response = self.action.get_mobile_home({
                "group": "trending",
                "filter": "today",
                "language": "zh_cn",
                "page": 1
            })

        self.assertEqual(response["code"], 0)
        self.assertEqual(response["language"], "zh-CN")
        self.assertEqual(fake_media.tmdb.language, "zh-CN")

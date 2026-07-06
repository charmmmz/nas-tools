# -*- coding: utf-8 -*-

from datetime import datetime
from unittest import TestCase
from unittest.mock import patch

from app.media.upnext import UpNextService
from app.utils.types import MediaType
from web.action import WebAction


class FakeUpNextMedia:
    def __init__(self):
        self.release_calls = []

    def get_tmdb_upcoming_movies(self, page=1):
        return [{
            "id": 101,
            "tmdbid": 101,
            "title": "Signal",
            "year": "2026",
            "type": "MOV",
            "media_type": "电影",
            "image": "https://image.tmdb.org/t/p/w500/signal.jpg",
            "backdrop": "https://image.tmdb.org/t/p/original/signal.jpg",
            "overview": "Upcoming movie",
            "vote": 7.4,
            "ratings": [{"source": "tmdb", "display": "7.4"}]
        }, {
            "id": 202,
            "tmdbid": 202,
            "title": "No Poster",
            "year": "2026",
            "type": "MOV",
            "media_type": "电影",
            "image": "",
            "overview": "Should be filtered",
            "vote": 8.1
        }]

    def get_tmdb_trending(self, mtype, time_window, page=1):
        self.trending_args = (mtype, time_window, page)
        return [{
            "id": 101,
            "tmdbid": 101,
            "title": "Signal",
            "year": "2026",
            "type": "MOV",
            "media_type": "电影",
            "image": "https://image.tmdb.org/t/p/w500/signal.jpg",
            "overview": "Trending duplicate",
            "vote": 7.4
        }, {
            "id": 303,
            "tmdbid": 303,
            "title": "Orbit",
            "year": "2026",
            "type": "MOV",
            "media_type": "电影",
            "image": "https://image.tmdb.org/t/p/w500/orbit.jpg",
            "overview": "Trending movie",
            "vote": 6.6
        }]

    def get_tmdb_hot_movies(self, page=1):
        return [{
            "id": 404,
            "tmdbid": 404,
            "title": "Old News",
            "year": "2026",
            "type": "MOV",
            "media_type": "电影",
            "image": "https://image.tmdb.org/t/p/w500/old.jpg",
            "overview": "Outside window",
            "vote": 7.2
        }]

    def get_tmdb_movie_release_dates(self, tmdbid):
        self.release_calls.append(tmdbid)
        return {
            101: {
                "results": [{
                    "iso_3166_1": "US",
                    "release_dates": [{
                        "type": 3,
                        "release_date": "2026-07-20T00:00:00.000Z"
                    }, {
                        "type": 4,
                        "release_date": "2026-07-18T00:00:00.000Z"
                    }, {
                        "type": 5,
                        "release_date": "2026-08-01T00:00:00.000Z"
                    }]
                }, {
                    "iso_3166_1": "CN",
                    "release_dates": [{
                        "type": 3,
                        "release_date": "2026-07-28"
                    }]
                }]
            },
            303: {
                "results": [{
                    "iso_3166_1": "US",
                    "release_dates": [{
                        "type": 4,
                        "release_date": "2026-09-30T00:00:00.000Z"
                    }]
                }]
            },
            404: {
                "results": [{
                    "iso_3166_1": "US",
                    "release_dates": [{
                        "type": 5,
                        "release_date": "2026-06-30T00:00:00.000Z"
                    }]
                }]
            }
        }.get(tmdbid, {})


class FakeFileTransfer:
    def __init__(self):
        self.calls = []

    def get_media_exists_flag(self, mtype, title, year, mediaid):
        self.calls.append((mtype, title, year, mediaid))
        return ("1" if int(mediaid) == 101 else "0", "rss-101" if int(mediaid) == 101 else "")


class MemoryUpNextCache:
    def __init__(self):
        self.values = {}
        self.set_calls = []

    def get(self, key, start_date, end_date):
        return self.values.get((key, start_date, end_date))

    def set(self, key, start_date, end_date, events):
        self.values[(key, start_date, end_date)] = events
        self.set_calls.append((key, start_date, end_date, events))


class UpNextServiceTest(TestCase):
    def test_get_up_next_builds_region_window_movie_events(self):
        media = FakeUpNextMedia()
        filetransfer = FakeFileTransfer()
        service = UpNextService(media_factory=lambda: media,
                                filetransfer_factory=lambda: filetransfer,
                                cache=False,
                                now=lambda: datetime(2026, 7, 6, 12, 0, 0))

        result = service.get_up_next({"region": "US", "days": 45})

        self.assertEqual(result["code"], 0)
        self.assertEqual(result["region"], "US")
        self.assertEqual(result["days"], 45)
        self.assertEqual(media.trending_args, (MediaType.MOVIE, "week", 1))
        event_names = [item["event_type_name"] for item in result["Items"]]
        self.assertEqual(event_names, ["数字发行", "影院上映", "实体发行"])
        self.assertEqual([item["event_date"] for item in result["Items"]],
                         ["2026-07-18", "2026-07-20", "2026-08-01"])
        self.assertTrue(all(item["tmdbid"] == 101 for item in result["Items"]))
        self.assertEqual(result["Items"][0]["source_labels"], ["TMDB 热门趋势", "TMDB 即将上映"])
        self.assertNotIn("已订阅", result["Items"][0]["source_labels"])
        self.assertEqual(result["Items"][0]["fav"], "1")
        self.assertEqual(result["Items"][0]["rssid"], "rss-101")
        self.assertEqual(filetransfer.calls[0], ("MOV", "Signal", "2026", 101))

    def test_get_up_next_filters_by_region(self):
        service = UpNextService(media_factory=FakeUpNextMedia,
                                filetransfer_factory=FakeFileTransfer,
                                cache=False,
                                now=lambda: datetime(2026, 7, 6, 12, 0, 0))

        result = service.get_up_next({"region": "CN", "days": 45})

        self.assertEqual(len(result["Items"]), 1)
        self.assertEqual(result["Items"][0]["event_type_name"], "影院上映")
        self.assertEqual(result["Items"][0]["event_date"], "2026-07-28")

    def test_get_up_next_uses_cache_but_refreshes_library_state(self):
        cache = MemoryUpNextCache()
        media = FakeUpNextMedia()
        filetransfer = FakeFileTransfer()
        service = UpNextService(media_factory=lambda: media,
                                filetransfer_factory=lambda: filetransfer,
                                cache=cache,
                                now=lambda: datetime(2026, 7, 6, 12, 0, 0))

        first = service.get_up_next({"region": "US", "days": 45})
        media.release_calls.clear()
        second = service.get_up_next({"region": "US", "days": 45})

        self.assertFalse(first["cached"])
        self.assertTrue(second["cached"])
        self.assertEqual(media.release_calls, [])
        self.assertEqual(second["Items"][0]["fav"], "1")
        self.assertGreaterEqual(len(filetransfer.calls), 2)

    def test_get_up_next_rejects_invalid_controls(self):
        service = UpNextService(media_factory=FakeUpNextMedia,
                                filetransfer_factory=FakeFileTransfer,
                                cache=False,
                                now=lambda: datetime(2026, 7, 6, 12, 0, 0))

        self.assertEqual(service.get_up_next({"region": "FR"})["code"], 1)
        self.assertEqual(service.get_up_next({"days": 10})["code"], 1)

    def test_web_action_delegates_to_up_next_service(self):
        expected = {"code": 0, "Items": []}
        with patch("web.action.UpNextService") as service_cls:
            service_cls.return_value.get_up_next.return_value = expected

            result = WebAction().action("get_up_next", {"region": "US", "days": 45})

        self.assertEqual(result, expected)
        service_cls.return_value.get_up_next.assert_called_once_with({"region": "US", "days": 45})

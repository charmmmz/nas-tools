# -*- coding: utf-8 -*-

from unittest import TestCase
from unittest.mock import patch

from app.utils.types import MediaType
from web.action import WebAction


class FakeMedia:
    def __init__(self, release_dates):
        self.release_dates = release_dates
        self.info_calls = []
        self.release_date_calls = []

    def get_tmdb_info(self, mtype, tmdbid):
        self.info_calls.append((mtype, tmdbid))
        return {
            "title": "Digital Movie",
            "release_date": "2026-01-10",
            "poster_path": "/poster.jpg",
            "vote_average": 7.8,
        }

    def get_tmdb_movie_release_dates(self, tmdbid):
        self.release_date_calls.append(tmdbid)
        return self.release_dates


class SubscriptionCalendarTest(TestCase):
    def test_movie_calendar_uses_earliest_tmdb_digital_release_date(self):
        release_dates = {
            "results": [
                {
                    "iso_3166_1": "US",
                    "release_dates": [
                        {"type": 3, "release_date": "2026-01-10T00:00:00.000Z"},
                        {"type": 4, "release_date": "2026-03-05T00:00:00.000Z"},
                    ],
                },
                {
                    "iso_3166_1": "GB",
                    "release_dates": [
                        {"type": 4, "release_date": "2026-02-28T00:00:00.000Z"},
                    ],
                },
            ]
        }
        fake_media = FakeMedia(release_dates)

        with patch("web.action.Media", return_value=fake_media):
            result = WebAction._WebAction__movie_calendar_data({"id": "550", "rssid": "rss-1"})

        self.assertEqual(result["code"], 0)
        self.assertEqual(result["start"], "2026-02-28")
        self.assertEqual(result["release_type"], "数字发行")
        self.assertEqual(result["type"], "电影")
        self.assertEqual(fake_media.info_calls, [(MediaType.MOVIE, "550")])
        self.assertEqual(fake_media.release_date_calls, ["550"])

    def test_movie_calendar_skips_tmdb_movie_without_digital_release_date(self):
        fake_media = FakeMedia({
            "results": [
                {
                    "iso_3166_1": "US",
                    "release_dates": [
                        {"type": 3, "release_date": "2026-01-10T00:00:00.000Z"},
                        {"type": 5, "release_date": "2026-04-01T00:00:00.000Z"},
                    ],
                }
            ]
        })

        with patch("web.action.Media", return_value=fake_media):
            result = WebAction._WebAction__movie_calendar_data({"id": "550", "rssid": "rss-1"})

        self.assertEqual(result, {"code": 1, "retmsg": "数字发行日期不正确"})

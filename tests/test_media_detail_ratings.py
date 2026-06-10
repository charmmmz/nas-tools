# -*- coding: utf-8 -*-

from unittest import TestCase
from unittest.mock import patch

from app.utils.types import MediaType
from web.action import WebAction, build_media_detail_ratings


class FakeMediaInfo:
    tmdb_id = 278
    douban_id = ""
    tmdb_info = {"external_ids": {"imdb_id": "tt0111161"}}
    vote_average = 8.7
    year = "1994"
    title = "The Shawshank Redemption"
    overview = "Overview"
    runtime = 142
    imdb_id = "tt0111161"

    def get_poster_image(self):
        return "/poster.jpg"

    def get_detail_url(self):
        return "https://www.themoviedb.org/movie/278"

    def get_douban_detail_url(self):
        return ""


class FakeMediaInfoWithoutImdbID(FakeMediaInfo):
    imdb_id = ""


class FakeMediaHandler:
    def get_tmdb_backdrops(self, tmdbinfo):
        return ["/backdrop.jpg"]

    def get_tmdb_genres_names(self, tmdbinfo):
        return "Drama"

    def get_tmdb_factinfo(self, media_info):
        return [{"评分": media_info.vote_average}, {"片长": "2小时22分钟"}]

    def get_tmdb_crews(self, tmdbinfo, nums=6):
        return []

    def get_tmdb_cats(self, mtype, tmdbid):
        return []


class MediaDetailRatingsTest(TestCase):
    def test_build_media_detail_ratings_merges_tmdb_and_external_sources(self):
        calls = []

        def ratings_provider(imdbid, media_type):
            calls.append((imdbid, media_type))
            return [{
                "source": "rotten_tomatoes",
                "label": "RT",
                "value": 86,
                "max": 100,
                "display": "86%",
                "url": "https://www.rottentomatoes.com/m/shawshank_redemption"
            }]

        ratings = build_media_detail_ratings(media_type=MediaType.MOVIE,
                                             vote_average=7.4,
                                             imdbid="tt1234567",
                                             ratings_provider=ratings_provider,
                                             tmdb_url="https://www.themoviedb.org/movie/278")

        self.assertEqual(calls, [("tt1234567", MediaType.MOVIE)])
        self.assertEqual(ratings, [
            {
                "source": "tmdb",
                "label": "TMDB",
                "value": 7.4,
                "max": 10,
                "display": "7.4",
                "url": "https://www.themoviedb.org/movie/278"
            },
            {
                "source": "rotten_tomatoes",
                "label": "RT",
                "value": 86.0,
                "max": 100,
                "display": "86%",
                "url": "https://www.rottentomatoes.com/m/shawshank_redemption"
            }
        ])

    def test_build_media_detail_ratings_skips_external_lookup_without_imdb_id(self):
        ratings = build_media_detail_ratings(media_type=MediaType.TV,
                                             vote_average=8.1,
                                             imdbid="",
                                             ratings_provider=lambda imdbid, media_type: self.fail("should not fetch"))

        self.assertEqual(ratings, [{
            "source": "tmdb",
            "label": "TMDB",
            "value": 8.1,
            "max": 10,
            "display": "8.1"
        }])

    def test_media_detail_response_includes_rating_chips(self):
        rating_chips = [{
            "source": "tmdb",
            "label": "TMDB",
            "value": 8.7,
            "max": 10,
            "display": "8.7"
        }]

        with patch("web.action.WebUtils.get_mediainfo_from_id", return_value=FakeMediaInfo()), \
                patch("web.action.FileTransfer") as filetransfer_cls, \
                patch("web.action.Media", return_value=FakeMediaHandler()), \
                patch("web.action.build_media_detail_ratings", return_value=rating_chips):
            filetransfer_cls.return_value.get_media_exists_flag.return_value = ("0", "")

            response = WebAction.media_detail({"type": "MOV", "tmdbid": "278"})

        self.assertEqual(response["code"], 0)
        self.assertEqual(response["data"]["ratings"], rating_chips)
        self.assertEqual(response["data"]["fact"], [{"片长": "2小时22分钟"}])

    def test_media_detail_uses_tmdb_external_ids_when_media_info_imdb_id_is_missing(self):
        calls = []

        def fake_build_media_detail_ratings(media_type, vote_average=None, imdbid=None, ratings_provider=None,
                                            tmdb_url=None):
            calls.append({
                "media_type": media_type,
                "vote_average": vote_average,
                "imdbid": imdbid,
                "tmdb_url": tmdb_url
            })
            return []

        with patch("web.action.WebUtils.get_mediainfo_from_id", return_value=FakeMediaInfoWithoutImdbID()), \
                patch("web.action.FileTransfer") as filetransfer_cls, \
                patch("web.action.Media", return_value=FakeMediaHandler()), \
                patch("web.action.build_media_detail_ratings", side_effect=fake_build_media_detail_ratings):
            filetransfer_cls.return_value.get_media_exists_flag.return_value = ("0", "")

            response = WebAction.media_detail({"type": "MOV", "tmdbid": "278"})

        self.assertEqual(response["code"], 0)
        self.assertEqual(calls[0]["imdbid"], "tt0111161")

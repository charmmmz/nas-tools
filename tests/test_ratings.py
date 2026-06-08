# -*- coding: utf-8 -*-

from unittest import TestCase
from urllib.parse import parse_qs, urlparse

from app.media.ratings import fetch_external_ratings, fetch_omdb_ratings


class FakeResponse:
    status_code = 200

    def json(self):
        return {
            "Ratings": [
                {"Source": "Internet Movie Database", "Value": "7.6/10"},
                {"Source": "Rotten Tomatoes", "Value": "86%"},
                {"Source": "Metacritic", "Value": "72/100"}
            ]
        }


class FakeRequest:
    def __init__(self):
        self.urls = []

    def get_res(self, url):
        self.urls.append(url)
        return FakeResponse()


class RatingProviderTest(TestCase):
    def test_fetch_omdb_ratings_normalizes_supported_sources(self):
        request = FakeRequest()

        ratings = fetch_omdb_ratings(imdbid="tt1234567",
                                     api_key="omdb-key",
                                     request=request)

        query = parse_qs(urlparse(request.urls[0]).query)
        self.assertEqual(query["apikey"], ["omdb-key"])
        self.assertEqual(query["i"], ["tt1234567"])
        self.assertEqual(ratings, [
            {
                "source": "imdb",
                "label": "IMDb",
                "value": 7.6,
                "max": 10,
                "display": "7.6"
            },
            {
                "source": "rotten_tomatoes",
                "label": "RT",
                "value": 86.0,
                "max": 100,
                "display": "86%"
            },
            {
                "source": "metacritic",
                "label": "MC",
                "value": 72.0,
                "max": 100,
                "display": "72%"
            }
        ])

    def test_fetch_external_ratings_is_disabled_without_omdb_key(self):
        ratings = fetch_external_ratings(imdbid="tt1234567", config={})

        self.assertEqual(ratings, [])


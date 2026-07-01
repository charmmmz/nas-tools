# -*- coding: utf-8 -*-

import os
import tempfile
from unittest import TestCase
from unittest.mock import patch

from app.helper.assrt import Assrt
from app.subtitle import Subtitle
from app.utils import commons
from app.utils.types import MediaType


class FakeResponse:
    def __init__(self, status_code=200, payload=None, content=b"", headers=None):
        self.status_code = status_code
        self._payload = payload or {}
        self.content = content
        self.headers = headers or {}

    def json(self):
        return self._payload


class FakeRequest:
    def __init__(self, responses):
        self.responses = list(responses)
        self.gets = []

    def get_res(self, url, params=None, **kwargs):
        self.gets.append({"url": url, "params": params, "kwargs": kwargs})
        return self.responses.pop(0)


class FakeConfig:
    def __init__(self, temp_path, subtitle_config):
        self._temp_path = temp_path
        self._subtitle_config = subtitle_config

    def get_temp_path(self):
        return self._temp_path

    def get_config(self, key=None):
        if key == "subtitle":
            return self._subtitle_config
        if key is None:
            return {"subtitle": self._subtitle_config}
        return None


class FakeAssrt:
    def __init__(self):
        self.search_calls = []
        self.detail_calls = []

    def is_configured(self):
        return True

    def search_subtitles(self, item):
        self.search_calls.append(item)
        return [{"id": 602333, "native_name": "Movie"}]

    def get_downloads(self, subtitle_id):
        self.detail_calls.append(subtitle_id)
        return [{"url": "https://file.assrt.test/movie.srt?api=1", "filename": "movie.srt"}]


class AssrtClientTest(TestCase):
    def test_search_uses_file_basename_with_file_matching(self):
        request = FakeRequest([
            FakeResponse(payload={
                "status": 0,
                "sub": {
                    "subs": [
                        {"id": 602333, "native_name": "Movie", "videoname": "Movie.2024.1080p"}
                    ]
                }
            })
        ])
        assrt = Assrt(token="token-123", request=request)

        result = assrt.search_subtitles({
            "file": "/media/Movies/Movie.2024.1080p",
            "name": "Movie",
            "year": 2024,
        })

        self.assertEqual(result[0]["id"], 602333)
        self.assertEqual(request.gets[0]["url"], "https://api.assrt.net/v1/sub/search")
        self.assertEqual(request.gets[0]["params"]["token"], "token-123")
        self.assertEqual(request.gets[0]["params"]["q"], "Movie.2024.1080p")
        self.assertEqual(request.gets[0]["params"]["is_file"], 1)
        self.assertEqual(request.gets[0]["params"]["no_muxer"], 1)

    def test_detail_prefers_supported_filelist_downloads(self):
        request = FakeRequest([
            FakeResponse(payload={
                "status": 0,
                "sub": {
                    "subs": [{
                        "id": 602333,
                        "url": "https://file.assrt.test/archive.rar?api=1",
                        "filename": "archive.rar",
                        "filelist": [
                            {"f": "readme.txt", "url": "https://file.assrt.test/readme.txt"},
                            {"f": "movie.zh.ass", "url": "https://file.assrt.test/movie.zh.ass?api=1"},
                        ],
                    }]
                }
            })
        ])
        assrt = Assrt(token="token-123", request=request)

        downloads = assrt.get_downloads(602333)

        self.assertEqual(downloads, [{
            "url": "https://file.assrt.test/movie.zh.ass?api=1",
            "filename": "movie.zh.ass",
        }])
        self.assertEqual(request.gets[0]["url"], "https://api.assrt.net/v1/sub/detail")
        self.assertEqual(request.gets[0]["params"]["id"], 602333)


class SubtitleAssrtIntegrationTest(TestCase):
    def tearDown(self):
        commons.INSTANCES.clear()

    def test_download_subtitle_uses_assrt_and_writes_media_adjacent_subtitle(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            fake_assrt = FakeAssrt()
            fake_download = FakeRequest([
                FakeResponse(
                    status_code=200,
                    content=b"1\n00:00:01,000 --> 00:00:02,000\nhello\n",
                    headers={"content-disposition": 'filename="movie.srt"'},
                )
            ])
            subtitle_config = {
                "server": "assrt",
                "assrt": {
                    "token": "token-123",
                },
            }
            media_base = os.path.join(temp_dir, "Movie.2024")

            with patch("app.subtitle.Config", return_value=FakeConfig(temp_dir, subtitle_config)), \
                    patch("app.subtitle.OpenSubtitles"), \
                    patch("app.subtitle.Assrt", return_value=fake_assrt, create=True), \
                    patch("app.subtitle.RequestUtils", return_value=fake_download):
                commons.INSTANCES.clear()
                success, message = Subtitle().download_subtitle([{
                    "type": MediaType.MOVIE,
                    "file": media_base,
                    "file_ext": ".mkv",
                    "name": "Movie",
                    "title": "Movie",
                    "year": 2024,
                    "season": None,
                    "episode": None,
                    "bluray": False,
                    "imdbid": "tt1234567",
                }])

            self.assertTrue(success, message)
            self.assertEqual(fake_assrt.detail_calls, [602333])
            output_path = os.path.join(temp_dir, "Movie.2024.chi.zh-cn.srt")
            self.assertTrue(os.path.exists(output_path))
            with open(output_path, "rb") as subtitle_file:
                self.assertIn(b"hello", subtitle_file.read())

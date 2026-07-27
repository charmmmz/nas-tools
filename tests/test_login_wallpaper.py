# -*- coding: utf-8 -*-

import base64
from unittest import TestCase
from unittest.mock import Mock, patch

from web.backend import wallpaper


class LoginWallpaperTest(TestCase):

    def tearDown(self):
        wallpaper._get_login_wallpaper.cache_clear()

    @patch("web.backend.wallpaper.RequestUtils")
    @patch("web.backend.wallpaper.__get_bing_wallpaper")
    @patch("web.backend.wallpaper.__get_themoviedb_wallpaper")
    @patch("web.backend.wallpaper.Config")
    def test_tmdb_failure_falls_back_to_bing(
            self,
            config_mock,
            tmdb_wallpaper_mock,
            bing_wallpaper_mock,
            request_utils_mock):
        config_mock.return_value.get_config.side_effect = (
            lambda section: {
                "wallpaper": "themoviedb",
                "rmt_tmdbkey": "tmdb-key",
            }
        )
        tmdb_wallpaper_mock.return_value = "https://image.example/tmdb.jpg"
        bing_wallpaper_mock.return_value = "https://image.example/bing.jpg"
        failed_response = Mock(status_code=503, content=b"")
        successful_response = Mock(status_code=200, content=b"bing-image")
        request_utils_mock.return_value.get_res.side_effect = (
            failed_response,
            successful_response,
        )

        result = wallpaper.get_login_wallpaper(today="20260727")

        self.assertEqual(
            base64.b64encode(b"bing-image").decode(),
            result,
        )
        tmdb_wallpaper_mock.assert_called_once_with("20260727")
        bing_wallpaper_mock.assert_called_once_with("20260727")

    @patch("web.backend.wallpaper.get_login_wallpaper")
    def test_periodic_refresh_clears_wallpaper_cache(self, get_wallpaper_mock):
        get_wallpaper_mock.return_value = "refreshed"

        with patch.object(
                wallpaper._get_login_wallpaper,
                "cache_clear") as cache_clear_mock:
            result = wallpaper.refresh_login_wallpaper()

        self.assertEqual("refreshed", result)
        cache_clear_mock.assert_called_once_with()

# -*- coding: utf-8 -*-

from unittest import TestCase
from unittest.mock import Mock, patch

from web.main import App


class FakeConfig:
    def __init__(self, server="emby"):
        self.server = server

    def get_config(self, section):
        if section == "security":
            return {"api_key": "mobile-api-key"}
        if section == "media":
            return {"media_server": self.server}
        if section == self.server:
            return {
                "host": f"https://{self.server}.example",
                "api_key": f"{self.server}-api-key"
            }
        return {}


class MediaServerImageProxyTest(TestCase):
    def setUp(self):
        App.config["TESTING"] = True
        self.client = App.test_client()

    def test_mobile_api_key_can_load_media_server_image(self):
        upstream = Mock(
            status_code=200,
            content=b"image-bytes",
            headers={"content-type": "image/jpeg"}
        )

        for server, items_path in (("emby", "emby/Items"), ("jellyfin", "Items")):
            with self.subTest(server=server), \
                    patch("web.main.Config", return_value=FakeConfig(server)), \
                    patch("web.security.Config", return_value=FakeConfig(server)), \
                    patch("web.main.RequestUtils") as request_utils:
                request_utils.return_value.get_res.return_value = upstream

                response = self.client.get(
                    "/mediaserver/image?item_id=movie-1&image_type=Primary",
                    headers={"Authorization": "mobile-api-key"}
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data, b"image-bytes")
                self.assertEqual(response.headers.get("content-type"), "image/jpeg")
                expected_params = {"maxWidth": 780, "quality": 88}
                if server == "jellyfin":
                    headers = request_utils.call_args.kwargs.get("headers") or {}
                    authorization = headers.get("Authorization", "")
                    self.assertTrue(authorization.startswith("MediaBrowser "), authorization)
                    self.assertIn('Token="jellyfin-api-key"', authorization)
                else:
                    expected_params["api_key"] = "emby-api-key"
                request_utils.return_value.get_res.assert_called_once_with(
                    url=f"https://{server}.example/{items_path}/movie-1/Images/Primary",
                    params=expected_params
                )

    def test_anonymous_request_cannot_load_media_server_image(self):
        with patch("web.security.Config", return_value=FakeConfig()), \
                patch("web.main.RequestUtils") as request_utils:
            response = self.client.get(
                "/mediaserver/image?item_id=movie-1&image_type=Primary"
            )

        self.assertEqual(response.get_json()["code"], 403)
        request_utils.assert_not_called()

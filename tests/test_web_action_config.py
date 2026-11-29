import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.utils.types import MediaType
from version import APP_VERSION
from web.action import WebAction
from web.backend.web_utils import WebUtils


class FakeConfig:
    def __init__(self):
        self.config = {}
        self.saved_config = None

    def get_config(self, key=None):
        if key is None:
            return self.config
        return self.config.get(key)

    def save_config(self, config):
        self.saved_config = config
        self.config = config


class FakeSubtitle:
    init_calls = 0

    def init_config(self):
        self.__class__.init_calls += 1


class FakeSubtitleSelector:
    def __init__(self):
        self.download_calls = []

    def current_server(self):
        return "assrt"

    def search_assrt_subtitle_candidates(self, item):
        return True, "", [{
            "id": "730890",
            "name": "痴迷.Obsession.2025.简繁英.rar",
            "download_count": 42,
        }]

    def download_subtitle(self, items, assrt_subtitle_id=None):
        self.download_calls.append({
            "items": items,
            "assrt_subtitle_id": assrt_subtitle_id,
        })
        return True, "下载完成"


class FakeMediaFactory:
    def __init__(self, media):
        self.media = media

    def get_media_info(self, title):
        return self.media


class WebActionConfigTest(unittest.TestCase):

    def test_version_check_reads_github_main_commit(self):
        url = "https://github.com/charmmmz/nas-tools/commit/1234567890abcdef"
        response = SimpleNamespace(json=lambda: {
            "sha": "1234567890abcdef",
            "html_url": url,
            "commit": {"message": "Update the project"},
        })
        with patch("web.backend.web_utils.RequestUtils") as request:
            request.return_value.get_res.return_value = response

            self.assertEqual(WebUtils.get_latest_version(), (f"{APP_VERSION} 1234567", url, True))

        request.return_value.get_res.assert_called_once_with(
            "https://api.github.com/repos/charmmmz/nas-tools/commits/main"
        )

    def test_update_subtitle_config_reloads_subtitle_singleton(self):
        fake_config = FakeConfig()
        FakeSubtitle.init_calls = 0
        action = object.__new__(WebAction)

        with patch("web.action.Config", return_value=fake_config), \
                patch("web.action.Subtitle", return_value=FakeSubtitle()):
            result = action._WebAction__update_config({
                "subtitle.server": "assrt",
                "subtitle.assrt.token": "token-123",
            })

        self.assertEqual(result["code"], 0)
        self.assertEqual(fake_config.saved_config["subtitle"]["server"], "assrt")
        self.assertEqual(fake_config.saved_config["subtitle"]["assrt"]["token"], "token-123")
        self.assertEqual(FakeSubtitle.init_calls, 1)

    def test_download_subtitle_returns_assrt_candidates_for_manual_selection(self):
        media = SimpleNamespace(
            type=MediaType.MOVIE,
            tmdb_info={"id": 123},
            imdb_id="tt1234567",
            en_name="Obsession",
            cn_name="痴迷",
            title="痴迷",
            year=2026,
            begin_season=None,
            begin_episode=None,
        )
        fake_subtitle = FakeSubtitleSelector()

        with patch("web.action.Media", return_value=FakeMediaFactory(media)), \
                patch("web.action.Subtitle", return_value=fake_subtitle):
            result = WebAction._WebAction__download_subtitle({
                "path": "/video/Obsession (2026)/Obsession.mkv",
                "name": "Obsession.mkv",
            })

        self.assertEqual(result["code"], 0)
        self.assertEqual(result["data"]["server"], "assrt")
        self.assertEqual(result["data"]["subtitles"][0]["id"], "730890")
        self.assertEqual(result["data"]["subtitles"][0]["download_count"], 42)
        self.assertEqual(fake_subtitle.download_calls, [])

    def test_download_subtitle_downloads_selected_assrt_candidate(self):
        media = SimpleNamespace(
            type=MediaType.MOVIE,
            tmdb_info={"id": 123},
            imdb_id="tt1234567",
            en_name="Obsession",
            cn_name="痴迷",
            title="痴迷",
            year=2026,
            begin_season=None,
            begin_episode=None,
        )
        fake_subtitle = FakeSubtitleSelector()

        with patch("web.action.Media", return_value=FakeMediaFactory(media)), \
                patch("web.action.Subtitle", return_value=fake_subtitle):
            result = WebAction._WebAction__download_subtitle({
                "path": "/video/Obsession (2026)/Obsession.mkv",
                "name": "Obsession.mkv",
                "mode": "download",
                "subtitle_id": "730890",
            })

        self.assertEqual(result, {"code": 0, "msg": "下载完成"})
        self.assertEqual(fake_subtitle.download_calls[0]["assrt_subtitle_id"], "730890")

    def test_clear_tmdb_cache_also_clears_release_dates_cache(self):
        fake_meta = SimpleNamespace(
            clear_meta_data=unittest.mock.Mock(),
            get_meta_data_path=unittest.mock.Mock(return_value="/tmp/missing-tmdb.dat")
        )
        fake_release_cache = SimpleNamespace(clear=unittest.mock.Mock(return_value=True))

        with patch("web.action.MetaHelper", return_value=fake_meta), \
                patch("web.action.TMDBReleaseDatesCache", return_value=fake_release_cache), \
                patch("web.action.os.path.exists", return_value=False), \
                patch("web.action.os.remove") as remove_file:
            result = WebAction._WebAction__clear_tmdb_cache({})

        self.assertEqual(result, {"code": 0})
        fake_meta.clear_meta_data.assert_called_once()
        fake_release_cache.clear.assert_called_once()
        remove_file.assert_not_called()


if __name__ == "__main__":
    unittest.main()

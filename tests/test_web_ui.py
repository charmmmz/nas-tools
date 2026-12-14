"""Contract tests for the optional Vue interface, independent of a Node build."""

import json
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from app.filetransfer import FileTransfer
from app.media import Media
from app.utils.types import MediaType
from web.action import WebAction
from web.backend.user import User
from web.main import App
from web.ui import can_preview


class WebUiTest(TestCase):
    def setUp(self):
        self.client = App.test_client()
        self.user = User(
            {"id": 17, "name": "viewer", "account_key": "test-viewer",
             "pris": "我的媒体库,探索,下载管理,订阅管理,媒体整理,资源搜索"}
        )
        users = patch("web.main.User")
        self.users = users.start().return_value
        self.addCleanup(users.stop)
        self.users.get.return_value = self.user
        self.users.get_user.return_value = self.user

    def login(self):
        with self.client.session_transaction() as session:
            session["_user_id"] = self.user.id
            session["account_key"] = self.user.account_key
            session["_ui_csrf"] = "csrf"

    def post(self, path, body, csrf="csrf"):
        return self.client.post("/api/web/" + path, json=body, headers={"X-UI-CSRF": csrf})

    def test_login_routes_to_full_page_instead_of_classic_fragment(self):
        response = self.client.get("/ui/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("next=%2Fui%2F", response.location)
        self.assertEqual(self.client.get("/api/web/discover").status_code, 401)
        with patch.object(self.user, "verify_password", return_value=True):
            response = self.client.post("/", data={"username": "viewer", "password": "test", "next": "ui/"})
        self.assertEqual(response.location, "/ui/")
        with (patch("web.ui.ui_assets", return_value={"file": "main.js", "css": ["main.css"]}),
              patch("web.ui.ViewingProfiles.revision", return_value="test-version")):
            response = self.client.get(response.location)
        self.assertIn("/static/ui/main.js", response.text)
        self.assertIn("/static/ui/main.css", response.text)
        self.assertIn("data-session", response.text)
        self.assertIn("no-store", response.cache_control)
        self.assertNotIn("layout-navbar", response.text)

    def test_missing_or_incomplete_build_keeps_classic_available(self):
        self.login()
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(App, "_static_folder", folder),
            App.app_context(),
        ):
            self.assertFalse(can_preview(self.user))
            root = Path(folder) / "ui"
            root.mkdir()
            (root / "manifest.json").write_text(
                json.dumps({"src/main.ts": {"file": "ui.js", "css": ["ui.css"]}})
            )
            (root / "ui.js").touch()
            self.assertFalse(can_preview(self.user))
            response = self.client.get("/ui/")
            self.assertEqual(response.status_code, 503)
            self.assertIn('href="/"', response.text)
            (root / "ui.css").touch()
            self.assertTrue(can_preview(self.user))

    def test_combined_navigation_does_not_expand_permissions(self):
        self.login()
        self.user.pris = "站点管理"
        self.assertEqual(self.client.get("/ui/").status_code, 403)
        self.user.pris = "订阅管理"
        for name in [
            "discover",
            "downloads",
            "library",
            "history",
            "unknown",
            "unknown/count",
            "suggestions",
            "searches",
            "searches/demo",
            "resource-titles",
        ]:
            with self.subTest(name=name):
                self.assertEqual(self.client.get("/api/web/" + name).status_code, 403)
        self.assertEqual(self.post("discover/hide", {"key": "local:7", "section": "recent"}).status_code, 403)
        self.assertEqual(self.post("resource-titles", {"layout": "mobile", "mode": "release"}).status_code, 403)
        self.assertEqual(self.post("searches", {}).status_code, 403)
        self.assertEqual(self.post("downloads/control", {"id": "1", "operation": "pause"}).status_code, 403)
        self.assertEqual(self.post("downloads/display", {"ids": ["1"]}).status_code, 403)
        self.assertEqual(self.post("unknown/preview", {}).status_code, 403)
        self.user.pris = "媒体整理"
        self.assertEqual(self.post("unknown/preview", {}).status_code, 403)

    @patch("web.ui.DbHelper")
    def test_recent_history_only_returns_display_fields(self, helper):
        self.login()
        row = SimpleNamespace(
            ID=1,
            TITLE="Arrival",
            YEAR=2016,
            SEASON_EPISODE="",
            DEST_FILENAME="Arrival.mkv",
            MODE="硬链接",
            DATE="2026-12-12",
            SOURCE_PATH="/private",
        )
        helper.return_value.get_transfer_history.return_value = (300, [row])
        response = self.client.get("/api/web/history")
        helper.return_value.get_transfer_history.assert_called_once_with("", 1, 20)
        self.assertEqual(response.json["items"][0]["filename"], "Arrival.mkv")
        self.assertNotIn("/private", response.text)

    @patch("web.main.WebAction")
    @patch("web.ui.DbHelper")
    @patch("web.ui.FileTransfer")
    def test_preview_rechecks_the_movie_and_file_on_handoff_without_running_transfer(
        self, transfer, db, classic
    ):
        self.login()
        item = {"id": 7, "path": "/test.mkv", "to": "/movies", "sync_mode": "硬链接", "tmdbid": 42}
        row = SimpleNamespace(ID=7, STATE="N", PATH=item["path"], DEST=item["to"], MODE="硬链接")
        db.return_value.get_unknown_path_by_id.return_value = [row]
        classic.return_value.get_unknown_list.return_value = {
            "items": [dict(item, name=item["path"], rmt_mode="link")]
        }
        plan = {"identity": [12, 5, 10000], "conflict": "", "destination": "/movies/Test.mkv"}
        reader = transfer.return_value.preview_movie_destination
        reader.side_effect = lambda *_: plan.copy()
        self.assertEqual(self.post("unknown/preview", item, "").status_code, 403)
        self.assertEqual(self.post("unknown/preview", dict(item, tmdbid="DB:1")).status_code, 400)
        self.assertEqual(self.post("unknown/preview", dict(item, path="/other")).status_code, 409)
        reader.assert_not_called()
        response = self.post("unknown/preview", item)
        reader.assert_called_once_with("/test.mkv", "/movies", "42")
        self.assertNotIn("identity", response.json)
        handoff = "/unidentification?focus=7&preview=" + response.json["ticket"]
        result = self.client.get(handoff)
        self.assertIn('$("#rename_tmdb").val("42")', result.text)
        self.assertNotIn("queueMicrotask", self.client.get(handoff + "x").text)
        with patch("itsdangerous.timed.TimestampSigner.get_timestamp", return_value=int(time.time()) + 302):
            self.assertIn("预览已失效", self.client.get(handoff).text)
        plan["identity"][2] += 1
        self.assertNotIn("queueMicrotask", self.client.get(handoff).text)
        plan["conflict"] = "/movies/Test.mp4"
        self.assertNotIn("ticket", self.post("unknown/preview", item).json)
        row.STATE = "Y"
        self.assertEqual(self.post("unknown/preview", item).status_code, 409)
        classic.return_value.action.assert_not_called()
        transfer.return_value.transfer_media.assert_not_called()
        db.return_value.update_transfer_unknown_state.assert_not_called()

    @patch("app.media.meta.metainfo.WordsHelper")
    def test_single_file_preview_uses_naming_rules_without_writing_or_caching(self, words):
        words.return_value.process.side_effect = lambda title: (title, [], {})
        transfer = object.__new__(FileTransfer)
        transfer.media = Mock()
        transfer.media.get_tmdb_info.return_value = {
            "id": 42,
            "title": "Arrival",
            "release_date": "2016-10-01",
            "media_type": MediaType.MOVIE,
        }
        transfer._movie_dir_rmt_format = "{title} ({year})"
        transfer._movie_file_rmt_format = "{title}"
        transfer._min_filesize = 0
        with tempfile.TemporaryDirectory() as root, patch("app.filetransfer.Media") as media:
            media.return_value.get_tmdb_en_title.return_value = "Arrival"
            transfer.media.get_episode_title.return_value = ""
            source = Path(root) / "Unknown.2016.mkv"
            source.write_bytes(b"movie")
            destination = Path(root) / "Arrival (2016)" / "Arrival.mkv"
            with self.assertRaises(ValueError):
                transfer.preview_movie_destination(root, root, 42)
            transfer.media.get_tmdb_info.assert_not_called()
            result = transfer.preview_movie_destination(str(source), root, 42)
            self.assertEqual(result["destination"], str(destination))
            self.assertFalse(result["conflict"])
            self.assertFalse(destination.parent.exists())
            old = destination.with_suffix(".mp4")
            old.parent.mkdir()
            old.write_bytes(b"old")
            result = transfer.preview_movie_destination(str(source), root, 42)
            self.assertEqual(result["conflict"], str(old))
            self.assertEqual(old.read_bytes(), b"old")
            self.assertFalse(destination.exists())
            self.assertEqual(source.read_bytes(), b"movie")
            transfer.media.save_rename_cache.assert_not_called()
            transfer.media.get_media_info_on_files.assert_not_called()

    @patch("web.ui.DbHelper")
    def test_badge_does_not_send_file_paths(self, helper):
        self.login()
        helper.return_value.count_transfer_unknown_paths.return_value = 3
        self.assertEqual(self.client.get("/api/web/unknown/count").json, {"count": 3})

    @patch("app.media.meta.metainfo.WordsHelper")
    def test_preview_matches_classic_hardlink_in_an_isolated_folder(self, words):
        words.return_value.process.side_effect = lambda title: (title, [], {})
        media = object.__new__(Media)
        media.tmdb = Mock()
        media.get_tmdb_info = Mock(
            return_value={
                "id": 42,
                "title": "Arrival",
                "release_date": "2016-10-01",
                "media_type": MediaType.MOVIE,
            }
        )
        media.get_tmdb_en_title = Mock(return_value="Arrival")
        media.save_rename_cache = Mock()
        transfer = object.__new__(FileTransfer)
        transfer._movie_dir_rmt_format = "{title} ({year})"
        transfer._movie_file_rmt_format = "{title}.{year}"
        transfer._min_filesize = 0
        transfer.media = media
        transfer.progress, transfer.message, transfer.threadhelper, transfer.dbhelper = (
            Mock(),
            Mock(),
            Mock(),
            Mock(),
        )
        action = object.__new__(WebAction)
        action.dbhelper = transfer.dbhelper
        with (
            tempfile.TemporaryDirectory() as root,
            patch("web.action.Media", return_value=media),
            patch("web.action.FileTransfer", return_value=transfer),
            patch("app.filetransfer.Media", return_value=media),
            patch("app.filetransfer.Subtitle"),
        ):
            source = Path(root) / "test.mkv"
            source.write_bytes(b"isolated")
            action.dbhelper.get_unknown_path_by_id.return_value = [
                SimpleNamespace(PATH=str(source), DEST=root)
            ]
            plan = transfer.preview_movie_destination(str(source), root, "42")
            destination = Path(plan["destination"])
            self.assertFalse(destination.exists())
            media.save_rename_cache.assert_not_called()
            result = action._WebAction__rename(
                {"unknown_id": "7", "tmdb": "42", "type": "MOV", "syncmod": "link"}
            )
            self.assertEqual(result["retcode"], 0)
            self.assertTrue(destination.samefile(source))
            self.assertEqual(source.read_bytes(), b"isolated")
            action.dbhelper.update_transfer_unknown_state.assert_called_once_with(str(source))
            action.dbhelper.insert_transfer_history.assert_called_once()
            self.assertEqual(
                action.dbhelper.insert_transfer_history.call_args.kwargs["out_path"], str(destination)
            )

    @patch("web.ui.WebAction")
    def test_visible_task_metadata_is_bounded(self, action):
        self.login()
        self.assertEqual(self.post("downloads/display", {"ids": ["a"] * 13}).status_code, 400)
        action.assert_not_called()
        action.return_value.get_download_display.return_value = {"code": 0, "result": [{"title": "Sample"}]}
        response = self.post("downloads/display", {"ids": ["abc"]})
        self.assertEqual(response.json, {"result": [{"title": "Sample"}]})
        action.return_value.get_download_display.assert_called_once_with({"ids": ["abc"]})

    @patch("web.ui.WebAction.get_for_you")
    def test_discover_preserves_real_sources_and_omits_internal_scope(self, read):
        self.login()
        sections = [{"id": "top_picks", "items": [{"key": "local:18", "title": "天水围的日与夜"}]}]
        read.return_value = {"code": 0, "scope": "private", "personalized": True, "sections": sections}
        response = self.client.get("/api/web/discover")
        read.assert_called_once_with({"limit": 10})
        self.assertEqual(response.json, {"personalized": True, "sections": sections})
        read.return_value = {"code": 1, "msg": "推荐暂不可用"}
        self.assertEqual(self.client.get("/api/web/discover").status_code, 503)
        read.return_value = {"code": 0, "personalized": False, "sections": []}
        self.assertEqual(self.client.get("/api/web/discover").json["sections"], [])

    @patch("web.ui.WebAction.undo_for_you_feedback")
    @patch("web.ui.WebAction.hide_for_you_item")
    def test_feedback_checks_session_token_and_forwards_only_known_fields(self, hide, undo):
        self.login()
        payload = {"key": "local:7", "section": "top_picks", "scope": "other"}
        self.assertEqual(self.post("discover/hide", payload, "").status_code, 403)
        self.assertEqual(self.post("discover/hide", payload, "stale").status_code, 403)
        hide.assert_not_called()
        hide.return_value = {"code": 0, "undo_token": "token"}
        undo.return_value = {"code": 0}
        self.assertEqual(self.post("discover/hide", payload).json, {"undo_token": "token"})
        hide.assert_called_once_with({"item_key": "local:7", "section": "top_picks"})
        self.assertEqual(self.post("discover/undo", {"token": "token"}).status_code, 200)
        undo.assert_called_once_with({"undo_token": "token"})

    @patch("web.ui.MediaDb")
    @patch("web.ui.MediaServer")
    def test_library_selects_active_server_and_does_not_return_paths(self, media, db):
        self.login()
        media.return_value.get_type.return_value.value = "Jellyfin"
        media.return_value.get_web_item_url.return_value = "https://example.test/item"
        row = SimpleNamespace(
            ID=10,
            TITLE="Arrival",
            ORGIN_TITLE="Arrival",
            ITEM_ID="19",
            ITEM_TYPE="Movie",
            LIBRARY="电影",
            PATH="/private/movies",
            YEAR="2016",
            TMDBID="33",
        )
        db.return_value.list_synced_items.return_value = [row], 42
        response = self.client.get("/api/web/library?type=movie&page=2&q=arr")
        self.assertEqual(response.status_code, 200)
        db.return_value.list_synced_items.assert_called_once_with(
            server_type="Jellyfin",
            item_type=["Movie", "movie"],
            keyword="arr",
            page=2,
            sort_by="date_created",
            page_size=30,
        )
        self.assertNotIn("private", response.text)
        self.assertEqual(response.json["pages"], 2)
        self.assertIn("item_id=19", response.json["items"][0]["image"])

    @patch("web.ui.WebAction.get_movie_rss_list")
    @patch("web.ui.WebAction.get_tv_rss_list")
    def test_following_uses_distinct_keys_and_omits_download_configuration(self, tv, movie):
        self.login()
        tv.return_value = {"code": 0, "result": {"1": {"name": "剧集", "total": 6, "lack": 0}}}
        movie.return_value = {"code": 0, "result": {"1": {"name": "电影", "save_path": "/private"}}}
        items = self.client.get("/api/web/following").json["items"]
        self.assertEqual([item["key"] for item in items], ["TV:1", "MOV:1"])
        self.assertEqual(items[0]["lack"], 0)
        self.assertNotIn("save_path", items[1])

    @patch("web.action.Downloader")
    @patch("web.action.download_feed.read", side_effect=ConnectionError)
    def test_offline_downloader_reports_a_recoverable_error(self, read, downloader):
        self.login()
        response = self.client.get("/api/web/downloads")
        self.assertEqual(response.status_code, 503)
        self.assertIn("暂时无法读取下载进度", response.json["msg"])

    @patch("web.action.WebUtils.search_media_infos", return_value=[])
    @patch("web.action.WebUtils.build_media_search_suggestions", return_value=[{"title": "Arrival"}])
    @patch("web.action.MediaServer", side_effect=ConnectionError)
    def test_search_keeps_suggestions_when_library_check_fails(self, media, suggestions, search):
        self.login()
        response = self.client.get("/api/web/suggestions?q=Arrival&source=tmdb")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["result"][0]["title"], "Arrival")

    @patch("web.ui.WebAction.get_download_progress")
    def test_queue_preserves_cursor_and_only_returns_display_data(self, read):
        self.login()
        read.return_value = {
            "code": 0,
            "cursor": "new",
            "reset": False,
            "removed": ["4"],
            "changed": [{"id": "5", "name": "Sample", "secret": "private"}],
        }
        response = self.client.get("/api/web/downloads?cursor=old")
        read.assert_called_once_with({"cursor": "old"})
        self.assertEqual(response.json["changed"], [{"id": "5", "name": "Sample"}])
        self.assertEqual(response.json["removed"], ["4"])

    @patch("web.ui.Downloader")
    @patch("web.ui.download_feed")
    def test_control_only_allows_a_single_unchanged_task(self, feed, downloader):
        self.login()
        payload = {"id": "abc123", "name": "Sample", "operation": "pause"}
        feed.tasks.return_value = []
        self.assertEqual(self.post("downloads/control", payload).status_code, 409)
        feed.tasks.return_value = [{"id": "abc123", "name": "Sample", "state": "Downloading"}]
        for key, value in (("id", "all"), ("id", ["abc123"]), ("operation", "delete"), ("name", "changed")):
            self.assertIn(self.post("downloads/control", {**payload, key: value}).status_code, (400, 409))
        downloader.assert_not_called()
        self.assertEqual(self.post("downloads/control", payload).status_code, 202)
        downloader.return_value.stop_torrents.assert_called_once_with(ids="abc123")
        downloader.return_value.start_torrents.assert_not_called()

    @patch("web.main.WebAction")
    def test_only_focuses_a_record_present_in_the_current_list(self, action):
        self.login()
        action.return_value.get_unknown_list.return_value = {
            "items": [
                {
                    "id": 7,
                    "path": "/file",
                    "name": "/file",
                    "to": "/movie",
                    "rmt_mode": "link",
                    "sync_mode": "硬链接",
                }
            ]
        }
        self.assertIn(
            'show_rename_modal(7, "/file", "link")', self.client.get("/unidentification?focus=7").text
        )
        self.assertNotIn("queueMicrotask", self.client.get("/unidentification?focus=8").text)
        action.return_value.action.assert_not_called()

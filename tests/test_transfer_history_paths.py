import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from flask import Flask, render_template

from app.transfer_history_paths import audited_paths, load_path_audit
from web.action import WebAction


class TransferHistoryPathsTest(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.raw = self.root / "download" / "original.mkv"
        self.old = self.root / "old-library" / "film.mkv"
        self.current = self.root / "current-library" / "film.mkv"
        for file in (self.raw, self.old, self.current):
            file.parent.mkdir()
        self.raw.write_bytes(b"sample movie")
        os.link(self.raw, self.old)
        self.history = {
            "ID": 123, "TYPE": "电影", "TITLE": "示例影片", "YEAR": "2005", "CATEGORY": "",
            "MODE": "", "SOURCE_PATH": str(self.raw.parent), "SOURCE_FILENAME": self.raw.name,
            "DEST_PATH": str(self.old.parent), "DEST_FILENAME": self.old.name,
        }
        self.action = object.__new__(WebAction)
        self.entry = SimpleNamespace(as_dict=lambda: dict(self.history))
        self.action.dbhelper = Mock()
        self.action.dbhelper.get_transfer_path_by_id.return_value = [self.entry]
        self.action.dbhelper.get_transfer_history.return_value = (1, [self.entry])
        self.action.dbhelper.delete_transfer_logs_by_ids.return_value = True
        config = patch("web.action.Config")
        config_mock = config.start()
        self.addCleanup(config.stop)
        config_mock.return_value.get_config_path.return_value = str(self.root)

    def preview_delete(self, flag="del_all"):
        return self.action._WebAction__preview_history_delete({"logids": [123], "flag": flag})

    def delete(self, token=None, flag="del_all"):
        return self.action._WebAction__delete_history({"logids": [123], "flag": flag, "preview_token": token})

    def load_mapping(self, *, keep_source=False, reclaim_preview=False, reclaim_delete=False):
        os.link(self.old, self.current)
        if not keep_source:
            self.raw.unlink()
        entry = {
            "id": 123, "link_counts": [2],
            "source": str(self.raw), "destination": str(self.old),
            "jellyfin": ["/media/movies/film.mkv"],
            "jellyfin_host": ["/nas/current-library/film.mkv"],
            "old_host_paths": ["/nas/old-library/film.mkv"],
        }
        manifest = {"records": [entry], "mounts": {"/nas/current-library": str(self.current.parent),
                                                    str(self.raw.parent): str(self.raw.parent)}}
        if reclaim_preview:
            entry["reclaim_preview"] = True
            manifest["mounts"]["/nas/old-library"] = str(self.old.parent)
        if reclaim_delete:
            entry["reclaim_delete"] = True
        (self.root / "transfer-history-paths.json").write_text(json.dumps(manifest), encoding="utf-8")

    def test_current_paths_display_and_preview_leave_history_and_links_intact(self):
        self.load_mapping()
        result = self.action.get_transfer_history({})["result"][0]
        self.assertEqual(result["CURRENT_PATHS"], ["/media/movies/film.mkv"])
        self.assertEqual(result["CURRENT_FILES"], [{"path": "/media/movies/film.mkv",
                                                    "directory": str(self.current.parent)}])
        self.assertEqual(result["DEST_PATH"], str(self.old.parent))

        preview = self.action._WebAction__preview_history_paths({"logid": 123})
        self.assertEqual(preview["retcode"], 0)
        self.assertTrue(preview["result"]["verified"])
        self.assertEqual(preview["result"]["jellyfin"], ["/media/movies/film.mkv"])
        self.assertNotIn("old-library", json.dumps(preview))
        self.assertEqual(self.current.stat().st_nlink, 2)
        self.action.dbhelper.delete_transfer_logs_by_ids.assert_not_called()

    def test_preview_uses_only_the_current_mount_and_file(self):
        self.load_mapping()
        os.link(self.current, self.root / "third.mkv")
        self.old.rename(self.old.with_name("renamed.mkv"))
        changed = self.action._WebAction__preview_history_paths({"logid": 123})["result"]
        self.assertTrue(changed["verified"])

        self.current.unlink()
        unavailable = self.action._WebAction__preview_history_paths({"logid": 123})["result"]
        self.assertFalse(unavailable["verified"])
        self.assertIn("当前媒体库文件", unavailable["message"])

    def test_reclaim_preview_requires_an_opted_in_record_and_exactly_two_live_links(self):
        self.load_mapping(reclaim_preview=True)
        preview = self.action._WebAction__preview_history_reclaim({"logid": 123})
        self.assertEqual(preview["retcode"], 0)
        self.assertNotIn("token", preview)
        self.assertEqual(preview["result"]["current_path"], "/nas/current-library/film.mkv")
        self.assertEqual(preview["result"]["legacy_path"], "/nas/old-library/film.mkv")
        self.assertTrue(os.path.samefile(self.current, self.old))
        os.link(self.current, self.root / "third.mkv")
        extra_link = self.action._WebAction__preview_history_reclaim({"logid": 123})
        self.assertEqual(extra_link["retcode"], 1)
        self.assertIn("仅有", extra_link["retmsg"])
        self.action.dbhelper.get_transfer_path_by_id.return_value = [
            SimpleNamespace(as_dict=lambda: dict(self.history, ID=124))]
        disabled = self.action._WebAction__preview_history_reclaim({"logid": 124})
        self.assertEqual(disabled["retcode"], 1)
        self.action.dbhelper.delete_transfer_logs_by_ids.assert_not_called()

    def test_reclaim_confirmation_deletes_only_reviewed_links_and_keeps_history(self):
        self.load_mapping(reclaim_preview=True, reclaim_delete=True)
        nfo = self.current.with_suffix(".nfo")
        nfo.write_text("<movie/>", encoding="utf-8")
        app = Flask(__name__)
        app.secret_key = "temporary test signing key"
        user = Mock(is_authenticated=True)
        with app.test_request_context(), patch("web.action.current_user", user):
            user.get_id.return_value = "1"
            preview = self.action._WebAction__preview_history_reclaim({"logid": 123})
            self.assertTrue(os.path.samefile(self.old, self.current))
            self.assertEqual(self.action._WebAction__delete_history_reclaim({"logid": 123})["retcode"], 1)
            args = {"logid": 123, "preview_token": preview["token"]}
            user.get_id.return_value = "2"
            self.assertEqual(self.action._WebAction__delete_history_reclaim(args)["retcode"], 1)
            self.assertTrue(os.path.samefile(self.old, self.current))
            user.get_id.return_value = "1"
            self.assertEqual(self.action._WebAction__delete_history_reclaim(args)["retcode"], 0)
            self.assertEqual(self.action._WebAction__delete_history_reclaim(args)["retcode"], 1)
        self.assertFalse(self.old.exists())
        self.assertFalse(self.current.exists())
        self.assertTrue(nfo.is_file())
        self.action.dbhelper.delete_transfer_logs_by_ids.assert_not_called()

    def test_reclaim_confirmation_rechecks_the_link_count_after_preview(self):
        self.load_mapping(reclaim_preview=True, reclaim_delete=True)
        app = Flask(__name__)
        app.secret_key = "temporary test signing key"
        user = Mock(is_authenticated=True)
        with app.test_request_context(), patch("web.action.current_user", user):
            user.get_id.return_value = "1"
            preview = self.action._WebAction__preview_history_reclaim({"logid": 123})
            os.link(self.current, self.root / "third.mkv")
            args = {"logid": 123, "preview_token": preview["token"]}
            result = self.action._WebAction__delete_history_reclaim(args)
        self.assertEqual(result["retcode"], 1)
        self.assertEqual(self.current.stat().st_nlink, 3)
        self.assertTrue(os.path.samefile(self.old, self.current))

    def test_reclaim_failure_during_second_unlink_preserves_the_current_library_file(self):
        self.load_mapping(reclaim_preview=True, reclaim_delete=True)
        app = Flask(__name__)
        app.secret_key = "temporary test signing key"
        original_unlink = Path.unlink
        attempts = []

        def unlink(path, *args, **kwargs):
            attempts.append(path)
            if len(attempts) == 2:
                raise PermissionError("test unlink failure")
            return original_unlink(path, *args, **kwargs)

        user = Mock(is_authenticated=True)
        with app.test_request_context(), patch("web.action.current_user", user):
            user.get_id.return_value = "1"
            preview = self.action._WebAction__preview_history_reclaim({"logid": 123})
            with patch.object(Path, "unlink", autospec=True, side_effect=unlink):
                args = {"logid": 123, "preview_token": preview["token"]}
                result = self.action._WebAction__delete_history_reclaim(args)
        self.assertEqual(result["retcode"], 1)
        self.assertIn("已删除 1 个文件", result["retmsg"])
        self.assertFalse(self.old.exists())
        self.assertEqual(self.current.read_bytes(), b"sample movie")
        self.action.dbhelper.delete_transfer_logs_by_ids.assert_not_called()

    def test_audit_does_not_apply_to_a_different_history_with_the_same_id(self):
        self.load_mapping()
        audit, _ = load_path_audit(self.root)
        self.history["DEST_FILENAME"] = "different.mkv"
        self.assertIsNone(audited_paths(self.history, audit))
        preview = self.action._WebAction__preview_history_paths({"logid": 123})
        self.assertNotEqual(preview["retcode"], 0)

    def test_delete_requires_preview_and_clears_history_after_exact_files_are_removed(self):
        nfo = self.old.with_suffix(".nfo")
        nfo.write_text("<movie/>", encoding="utf-8")
        poster = self.old.with_name("poster.jpg")
        poster.write_bytes(b"test cover")
        without_preview = self.delete()
        self.assertNotEqual(without_preview["retcode"], 0)
        self.assertTrue(self.raw.is_file())

        preview = self.preview_delete()
        self.assertEqual(set(preview["paths"]), {str(self.raw), str(self.old), str(nfo)})
        self.action.dbhelper.delete_transfer_logs_by_ids.assert_not_called()

        def remove_history(ids):
            self.assertEqual(ids, [123])
            self.assertFalse(self.raw.exists())
            self.assertFalse(self.old.exists())
            self.assertFalse(nfo.exists())
            return True

        self.action.dbhelper.delete_transfer_logs_by_ids.side_effect = remove_history
        self.assertEqual(self.delete(preview["token"])["retcode"], 0)
        self.assertTrue(poster.is_file())

    def test_missing_historical_path_does_not_touch_the_surviving_link(self):
        self.raw.unlink()
        self.assertNotEqual(self.preview_delete()["retcode"], 0)
        self.assertNotEqual(self.delete()["retcode"], 0)
        self.assertTrue(self.old.is_file())
        self.action.dbhelper.delete_transfer_logs_by_ids.assert_not_called()

    def test_library_only_deletion_uses_the_current_path_with_a_missing_source(self):
        self.load_mapping()
        preview = self.preview_delete("del_dest")
        self.assertEqual(preview["paths"], [str(self.current)])
        self.action.dbhelper.delete_transfer_logs_by_ids.assert_not_called()
        self.assertEqual(self.delete(preview["token"], "del_dest")["retcode"], 0)
        self.assertFalse(self.current.exists())
        self.assertTrue(self.old.is_file())

    def test_pair_deletion_uses_the_source_and_current_library_paths(self):
        self.load_mapping(keep_source=True)
        self.assertEqual(self.preview_delete("del_source")["paths"], [str(self.raw)])
        preview = self.preview_delete()
        self.assertEqual(preview["paths"], [str(self.raw), str(self.current)])
        self.assertEqual(self.delete(preview["token"])["retcode"], 0)
        self.assertFalse(self.raw.exists())
        self.assertFalse(self.current.exists())
        self.assertTrue(self.old.is_file())

    def test_mapped_pair_is_blocked_when_source_is_missing_or_replaced(self):
        self.load_mapping()
        missing = self.preview_delete()
        self.assertIn("源文件不存在", missing["retmsg"])
        self.raw.write_bytes(b"different media")
        mismatched = self.preview_delete()
        self.assertIn("不匹配", mismatched["retmsg"])
        self.assertNotIn("token", mismatched)
        self.assertTrue(os.path.samefile(self.current, self.old))
        self.action.dbhelper.delete_transfer_logs_by_ids.assert_not_called()

    def test_pair_confirmation_rechecks_source_and_does_not_delete_any_file_if_replaced(self):
        self.load_mapping(keep_source=True)
        preview = self.preview_delete()
        self.raw.rename(self.raw.with_name("previous.mkv"))
        self.raw.write_bytes(b"different media")
        self.assertNotEqual(self.delete(preview["token"])["retcode"], 0)
        self.assertEqual(self.raw.read_bytes(), b"different media")
        self.assertTrue(os.path.samefile(self.current, self.old))
        self.action.dbhelper.delete_transfer_logs_by_ids.assert_not_called()

    def test_history_delete_refuses_a_stale_mapping(self):
        self.load_mapping()
        self.history["DEST_FILENAME"] = "other.mkv"
        self.assertNotEqual(self.preview_delete()["retcode"], 0)
        self.assertNotEqual(self.delete()["retcode"], 0)
        self.assertTrue(os.path.samefile(self.old, self.current))
        self.action.dbhelper.delete_transfer_logs_by_ids.assert_not_called()

    def test_mixed_batch_uses_each_rows_own_library_path(self):
        self.load_mapping(keep_source=True)
        ordinary = self.root / "other.mkv"
        ordinary.write_bytes(b"other file")
        other = SimpleNamespace(as_dict=lambda: dict(self.history, ID=124,
                                                     DEST_PATH=str(self.root), DEST_FILENAME=ordinary.name))
        self.action.dbhelper.get_transfer_path_by_id.side_effect = lambda id: [self.entry if id == 123 else other]
        response = self.action._WebAction__preview_history_delete({"logids": [123, 124], "flag": "del_dest"})
        self.assertEqual(response["paths"], [str(self.current), str(ordinary)])
        self.assertIn("token", response)

    def test_incomplete_old_destination_is_not_inferred_from_a_title(self):
        self.history["DEST_PATH"] = None
        preview = self.preview_delete("del_dest")
        self.assertNotEqual(preview["retcode"], 0)
        self.assertIn("准确", preview["retmsg"])
        self.assertTrue(self.old.is_file())

    def test_after_preview_replaced_file_cannot_be_deleted(self):
        preview = self.preview_delete()
        self.old.unlink()
        self.old.write_bytes(b"new file")
        self.assertNotEqual(self.delete(preview["token"])["retcode"], 0)
        self.assertEqual(self.old.read_bytes(), b"new file")
        self.assertTrue(self.raw.is_file())
        self.action.dbhelper.delete_transfer_logs_by_ids.assert_not_called()

    def test_second_file_staging_failure_restores_first_link_and_keeps_history(self):
        preview = self.preview_delete()
        original_rename = Path.rename

        def rename(source, target):
            if source == self.old:
                raise PermissionError("test staging failure")
            return original_rename(source, target)

        with patch.object(Path, "rename", autospec=True, side_effect=rename):
            result = self.delete(preview["token"])

        self.assertNotEqual(result["retcode"], 0)
        self.assertTrue(os.path.samefile(self.raw, self.old))
        self.assertEqual(self.raw.stat().st_nlink, 2)
        self.action.dbhelper.delete_transfer_logs_by_ids.assert_not_called()

    def test_unlink_failure_restores_remaining_files_and_reports_partial_result(self):
        preview = self.preview_delete()
        original_unlink = Path.unlink
        attempts = []

        def unlink(path, *args, **kwargs):
            attempts.append(path)
            if len(attempts) == 2:
                raise OSError("test unlink failure")
            return original_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", autospec=True, side_effect=unlink):
            result = self.delete(preview["token"])

        self.assertNotEqual(result["retcode"], 0)
        self.assertIn("已删除 1 个文件", result["retmsg"])
        self.assertFalse(self.raw.exists())
        self.assertEqual(self.old.read_bytes(), b"sample movie")
        self.action.dbhelper.delete_transfer_logs_by_ids.assert_not_called()

    def test_history_only_operation_keeps_existing_files(self):
        self.assertEqual(self.delete(flag=None)["retcode"], 0)
        self.action.dbhelper.delete_transfer_logs_by_ids.assert_called_once_with([123])
        self.assertTrue(os.path.samefile(self.raw, self.old))

    def test_history_page_links_to_file_management_and_hides_old_paths(self):
        self.load_mapping()
        templates = Path(__file__).resolve().parents[1] / "web" / "templates"
        app = Flask(__name__, template_folder=str(templates))
        with app.app_context():
            view = render_template("rename/history.html", TotalCount=1, Count=1,
                                   Historys=self.action.get_transfer_history({})["result"],
                                   PageRange=[1], CurrentPage=1, TotalPage=1, Search="")
        self.assertIn("当前媒体库路径", view)
        self.assertIn("/media/movies/film.mkv", view)
        self.assertIn(f'data-library-dir="{self.current.parent}"', view)
        self.assertNotIn(str(self.raw.parent), view)
        self.assertNotIn(str(self.old.parent), view)
        self.assertIn('preview_history_delete("del_dest", [123])', view)
        self.assertIn("preview_token: preview.token", view)

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from app.downloader.qbittorrent_storage import qbit_access_path, storage_status, switch_storage


class FakeQbit:
    def __init__(self):
        self.prefs = {"save_path": "/downloads4", "temp_path": "/downloads4/incomplete"}
        self.categories = {"Movie": {"savePath": "/downloads4/Movie"}, "other": {"savePath": "/downloads40"}}
        self.torrents = []

    def app_preferences(self, **kwargs):
        return self.prefs.copy()

    def torrents_categories(self, **kwargs):
        return self.categories

    def torrents_info(self, **kwargs):
        return self.torrents

    def torrents_edit_category(self, name, save_path, **kwargs):
        self.categories[name]["savePath"] = save_path

    def app_set_preferences(self, prefs, **kwargs):
        self.prefs.update(prefs)


class QbittorrentStorageTest(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.target = Path(temp.name)
        (self.target / "Movie").mkdir()
        self.original = {
            "qbittorrent": {"download_disks": {
                "old": {"qb": "/downloads4", "nas": "/media-04/video"},
                "new": {"qb": "/downloads1", "nas": temp.name},
            }},
            "downloaddir": [
                {"save_path": "/downloads4/Movie/", "container_path": "/media-04/video/Movie/", "label": "Movie"},
                {"save_path": "/other", "type": "电视剧"},
            ],
        }
        mock_config = patch("app.downloader.qbittorrent_storage.Config")
        self.addCleanup(mock_config.stop)
        config = mock_config.start().return_value
        config.get_config.return_value = self.original
        self.save = config.save_config
        self.api = FakeQbit()

    def test_switch_keeps_category_and_rule_suffixes_and_old_path_mapping(self):
        switch_storage(self.api, "new", "/downloads4")
        self.assertEqual(self.api.prefs, {"save_path": "/downloads1", "temp_path": "/downloads1/incomplete"})
        self.assertEqual(self.api.categories["Movie"]["savePath"], "/downloads1/Movie")
        self.assertEqual(self.api.categories["other"]["savePath"], "/downloads40")
        rules = self.save.call_args.args[0]["downloaddir"]
        self.assertEqual(rules[0], {"save_path": "/downloads1/Movie", "container_path": str(self.target / "Movie"), "label": "Movie"})
        self.assertEqual(rules[1], self.original["downloaddir"][1])
        self.assertEqual(qbit_access_path("/downloads4/Movie/old.mkv"), "/media-04/video/Movie/old.mkv")
        self.assertEqual(qbit_access_path("/downloads40/old.mkv"), "/downloads40/old.mkv")

    def test_existing_automatic_torrents_block_path_changes(self):
        self.api.torrents = [{"auto_tmm": True}]
        with self.assertRaisesRegex(ValueError, "自动管理"):
            switch_storage(self.api, "new", "/downloads4")
        self.save.assert_not_called()
        self.assertEqual(self.api.categories["Movie"]["savePath"], "/downloads4/Movie")

    def test_switch_preserves_default_subfolder_and_relocates_enabled_temp_directory(self):
        (self.target / "Incoming").mkdir()
        (self.target / "incomplete").mkdir()
        self.api.prefs.update(save_path="/downloads4/Incoming", temp_path_enabled=True)

        old = storage_status(self.api, self.original)
        self.assertEqual(old["active"], "old")
        self.assertEqual(old["disk_root"], "/downloads4")
        self.assertEqual(old["path"], "/downloads4/Incoming")
        self.assertEqual(old["temp_path"], "/downloads4/incomplete")
        switch_storage(self.api, "new", old["path"])

        new = storage_status(self.api, self.original)
        self.assertEqual(new["active"], "new")
        self.assertEqual(new["disk_root"], "/downloads1")
        self.assertEqual(new["path"], "/downloads1/Incoming")
        self.assertEqual(new["temp_path"], "/downloads1/incomplete")
        self.assertTrue(self.api.prefs["temp_path_enabled"])

    def test_switch_checks_destination_temp_directory_before_editing_preferences(self):
        self.api.prefs["temp_path_enabled"] = True

        with self.assertRaisesRegex(ValueError, "incomplete"):
            switch_storage(self.api, "new", "/downloads4")

        self.assertEqual(self.api.prefs["save_path"], "/downloads4")
        self.assertEqual(self.api.categories["Movie"]["savePath"], "/downloads4/Movie")
        self.save.assert_not_called()

    def test_config_write_failure_restores_qbit_preferences_and_category(self):
        self.save.side_effect = [OSError("write failed"), None]
        with self.assertRaises(OSError):
            switch_storage(self.api, "new", "/downloads4")
        self.assertEqual(self.api.prefs, {"save_path": "/downloads4", "temp_path": "/downloads4/incomplete"})
        self.assertEqual(self.api.categories["Movie"]["savePath"], "/downloads4/Movie")
        self.save.assert_called_with(self.original)

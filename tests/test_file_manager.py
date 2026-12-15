from pathlib import Path
from unittest.mock import patch

from app.utils.types import MediaType
from sqlalchemy.orm import Session

from app.db.models import TRANSFERHISTORY
from tests.test_activity_review import ReviewFixture


class BatchReview(ReviewFixture):
    def setUp(self):
        super().setUp()
        self.mock(
            "web.backend.file_manager.Downloader"
        ).return_value.get_download_visit_dirs.return_value = []
        self.mock("web.backend.file_manager.FileTransfer").return_value = self.transfer
        self.mock("web.backend.file_manager.ThreadHelper").return_value.start_thread.side_effect = (
            lambda fn, args: fn(*args)
        )
        self.transfer._tv_path = [str(self.library)]
        self.transfer._tv_dir_rmt_format = "{title}"
        self.transfer._tv_season_rmt_format = "Season {season}"
        self.transfer._tv_file_rmt_format = "{title} - {season_episode}"
        listing = self.post("browse", {})
        self.spec = dict(
            source=listing["source"],
            target=listing["targets"]["MOV"][0]["id"],
            tmdbid="42",
            kind="MOV",
            files=[dict(key=self.source.name)],
            method="link",
            clash="skip",
            subtitles=True,
        )

    def post(self, op, body, expected=200):
        resp = self.client.post("/api/web/files/" + op, json=body, headers={"X-UI-CSRF": "test"})
        self.assertEqual(resp.status_code, expected, resp.text)
        return resp.json

    def test_link_sidecar_and_collision(self):
        self.source.with_name("Arrival.2160p.Extended.mkv").touch()
        self.source.with_name("Arrival.2160p.Extended.zh.srt").touch()
        receipt = self.post("preview", self.spec)
        self.assertEqual(receipt["entries"][0]["count"], 2)
        self.assertFalse(self.target.exists())
        self.post("commit", dict(self.spec, ticket=receipt["ticket"]), 202)
        self.assertTrue(self.target.samefile(self.source))
        self.assertTrue(self.target.with_suffix(".zh-CN.srt").samefile(self.side))
        notice = self.transfer.mediaserver.refresh_library_by_items.call_args.args[0]
        self.assertEqual([i["directory"] for i in notice], [str(self.target.parent)])
        self.assertEqual([i["filename"] for i in notice], [self.target.name])
        with Session(self.engine) as db:
            self.assertEqual(db.query(TRANSFERHISTORY).one().DEST_FILENAME, self.target.name)
        self.assertTrue(self.post("preview", self.spec)["entries"][0]["skipped"])
        self.post("commit", dict(self.spec, ticket=receipt["ticket"]), 409)
        keep = self.post("preview", dict(self.spec, clash="keep"))
        self.assertIn("新版本", keep["entries"][0]["dest"])

    def test_separate_bind_mounts_preview_copy_even_on_same_device(self):
        with patch("web.backend.file_manager._mount_id", side_effect=lambda path: 1 if path == self.library else 2):
            receipt = self.post("preview", self.spec)
            self.assertEqual(receipt["mode"], "copy")
            self.assertEqual(receipt["required"], self.source.stat().st_size + self.side.stat().st_size)
            self.assertFalse(self.target.exists())
            self.post("commit", dict(self.spec, ticket=receipt["ticket"]), 202)
        self.assertEqual(self.source.read_bytes(), self.target.read_bytes())
        self.assertFalse(self.target.samefile(self.source))

    def test_forced_copy_and_stale_source(self):
        spec = dict(self.spec, method="copy")
        receipt = self.post("preview", spec)
        self.source.write_bytes(b"new")
        self.post("commit", dict(spec, ticket=receipt["ticket"]), 409)
        self.assertFalse(self.target.exists())
        ticket = self.post("preview", spec)["ticket"]
        self.post("commit", dict(spec, ticket=ticket), 202)
        self.assertEqual(self.target.read_bytes(), b"new")
        self.assertFalse(self.target.samefile(self.source))

    def test_tv_range_cross_volume_and_remove_record_only(self):
        from web.backend.file_manager import _file

        self.transfer.media.get_tmdb_info.return_value = {
            "id": 42,
            "name": "Series",
            "original_name": "Series",
            "first_air_date": "2025-10-01",
            "media_type": MediaType.TV,
        }
        entries = [{"key": f"Series.s02e0{i}.mkv", "episode": i + 3} for i in (1, 2)]
        for entry in entries:
            (self.download / entry["key"]).write_bytes(b"episode")
        spec = dict(self.spec, kind="TV", season=2, files=entries)

        def cross_disk(path):
            return [987654321, *_file(path)[1:]]

        with patch("web.backend.file_manager._file", side_effect=cross_disk):
            preview = self.post("preview", spec)
            self.assertEqual((preview["mode"], preview["required"]), ("copy", 14))
        self.post("commit", dict(spec, ticket=preview["ticket"]), 409)
        plan = self.post("preview", spec)
        self.assertEqual([r["episode"] for r in plan["entries"]], ["S02E04", "S02E05"])
        self.post("commit", dict(spec, ticket=plan["ticket"]), 202)
        with Session(self.engine) as db:
            self.assertEqual(db.query(TRANSFERHISTORY).count(), 2)
            row = db.query(TRANSFERHISTORY).first()
            remove = {"id": row.ID, "date": row.DATE, "filename": row.DEST_FILENAME}
        target = Path(plan["entries"][0]["dest"])
        self.assertIn("S02E04", target.name)
        self.assertTrue(target.samefile(self.download / entries[0]["key"]))
        for body, expected in [(dict(remove, date="yesterday"), 409), (remove, 200), (remove, 409)]:
            r = self.client.post("/api/web/history/remove", json=body, headers={"X-UI-CSRF": "test"})
            self.assertEqual(r.status_code, expected)
            self.assertTrue(target.exists())

    def test_paths_and_authorization(self):
        (self.download / "link.mkv").symlink_to(self.source)
        self.post("preview", dict(self.spec, files=[dict(key="link.mkv")]), 409)
        self.post("browse", {"folder": "../movies"}, 400)
        self.post("preview", dict(self.spec, files=self.spec["files"] * 2), 409)
        self.user.id = 7
        self.post("browse", {}, 403)
        self.post("preview", self.spec, 403)

    def test_disc_stays_together(self):
        stream = self.download / "Disc" / "BDMV" / "STREAM"
        stream.mkdir(parents=True)
        (stream / "001.m2ts").write_bytes(b"data")
        spec = dict(self.spec, files=[dict(key="Disc")])
        receipt = self.post("preview", spec)
        self.assertEqual(receipt["mode"], "copy")
        self.post("commit", dict(spec, ticket=receipt["ticket"]), 202)
        output = Path(receipt["entries"][0]["dest"]) / "BDMV" / "STREAM" / "001.m2ts"
        self.assertEqual(output.read_bytes(), b"data")
        notice = self.transfer.mediaserver.refresh_library_by_items.call_args.args[0]
        self.assertEqual([i["directory"] for i in notice], [receipt["entries"][0]["dest"]])
        self.assertIsNone(notice[0]["filename"])

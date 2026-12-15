"""Exercise real persisted events and Web boundaries with isolated files and fake clients."""
import hashlib
import inspect
import json
import sqlite3
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from bencode import bencode
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, scoped_session, sessionmaker

from app.activity import ActivityLog, SHARED, Task, torrent_digest
from app.activity_monitor import completed, confirm_library, monitor_client, transferred
from app.db import ensure_account_schema
from app.db.models import Base
from app.downloader import Downloader
from app.helper import DbHelper
from app.mediaserver.client.jellyfin import Jellyfin
from app.subscribe import Subscribe
from app.utils.types import DownloaderType, MediaServerType, MediaType
from web.backend.user import User
from web.main import App


class ActivityTest(TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name).resolve()
        self.engine = create_engine("sqlite:///" + str(self.root / "events.db"))
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        self.store = ActivityLog(self.engine)
        self.user = User({"id": 12, "name": "viewer", "account_key": "viewer",
                          "pris": "下载管理,订阅管理,我的媒体库,媒体整理"})
        for mock in (patch("app.activity._Engine", self.engine), patch("web.main.User")):
            replacement = mock.start()
            self.addCleanup(mock.stop)
        replacement.return_value.get.return_value = self.user
        replacement.return_value.get_user.return_value = self.user
        self.client = App.test_client()
        with self.client.session_transaction() as s:
            s["_user_id"], s["account_key"], s["_ui_csrf"] = 12, "viewer", "csrf"
        self.media = {"title": "Film", "tmdbid": "14", "type": "MOV", "resolution": "4K",
                      "size": "1 GB", "episode": "", "subscription": True}
        self.digest = "a" * 40
        self.kind = DownloaderType.QB.value

    def create(self, owner="viewer"):
        i = self.store.create(owner, self.media)
        self.store.bind(i, self.kind, self.digest)
        self.store.submitted(i, True)
        return i

    def task(self, i):
        with Session(self.engine) as db:
            return db.get(Task, i)

    def feed(self, query=""):
        response = self.client.get("/api/web/activity" + query)
        self.assertEqual(response.status_code, 200)
        return response.json

    def post(self, url, operation, **kw):
        return self.client.post("/api/web/activity/" + url, json={"operation": operation, **kw},
                                headers={"X-UI-CSRF": "csrf"})

    def test_film_filter_respects_account_and_distinguishes_tv_from_movie(self):
        movie = self.create()
        self.create("other")
        self.create(SHARED)
        self.media["type"] = "TV"
        series = self.create()
        self.assertEqual([e["id"] for e in self.feed("?film=MOV:14")["items"]], [movie])
        self.assertEqual([e["id"] for e in self.feed("?film=TV:14")["items"]], [series])
        self.assertFalse(self.feed("?film=TV:1")["items"])
        self.assertEqual(self.client.get("/api/web/activity?film=14").status_code, 400)
        self.assertEqual(self.feed("?count=1")["unread"], 2)

    def test_account_permissions_filters_and_undo_never_restore_over_new_events(self):
        own, other = self.create(), self.create("other")
        self.create(SHARED)
        self.assertEqual(self.feed("?count=1"), {"unread": 1})
        self.assertEqual(len(self.store.inbox("other", True)["items"]), 2)
        self.assertEqual(self.feed("?item=" + str(other))["items"], [])
        self.assertEqual(self.feed("?q=film&tab=active")["items"][0]["id"], own)
        self.assertFalse(self.feed("?q=%25")["items"])
        record = {"id": other, "revision": self.task(other).latest}
        self.assertEqual(self.post("read", "read", **record).status_code, 409)
        with patch("web.ui.Downloader") as client:
            self.assertEqual(self.post("action", "pause", **record).status_code, 409)
            client.assert_not_called()
        self.assertEqual(self.client.post("/api/web/activity/read", json={"operation": "all"}).status_code, 403)
        first = self.feed()["revision"]
        batch = self.post("read", "all", revision=first).json["batch"]
        self.assertFalse(self.feed("?tab=unread")["items"])
        self.assertEqual(self.store.inbox("other", False)["unread"], 1)
        self.post("read", "undo", batch=batch)
        self.assertEqual(self.feed()["unread"], 1)
        self.store.observe(own, "complete")
        self.assertEqual(self.post("read", "read", id=own, revision=first).status_code, 409)
        self.post("read", "all", revision=first)
        self.assertEqual(self.feed()["unread"], 1)
        self.store.transfer(own, failure="请核对文件")
        self.post("read", "read", id=own, revision=self.task(own).latest)
        result = self.feed("?tab=issues")
        self.assertEqual((result["issues"], result["unread"]), (1, 0))
        self.user.pris = "探索"
        self.assertEqual(self.client.get("/api/web/activity").status_code, 403)
        self.assertEqual(self.post("action", "sync", **record).status_code, 403)

    def test_snapshot_evidence_and_transfer_before_queue_removal(self):
        i = self.create()
        qb = Mock()
        qb.get_replace_path.side_effect = lambda path: path
        row = {"hash": self.digest, "state": "downloading", "progress": .62,
               "content_path": "/private/Film.mkv", "dlspeed": 200}
        qb.get_torrents.return_value = ([row], False)
        monitor_client(self.store, qb, self.kind, [self.task(i)])
        self.assertEqual(self.feed()["items"][0]["live"]["progress"], 62)
        self.assertNotIn("/private/", json.dumps(self.feed()))
        qb.get_torrents.return_value = ([], False)
        with patch("app.activity_monitor.time.time", return_value=int(time.time()) + 150):
            monitor_client(self.store, qb, self.kind, [self.task(i)])
        self.assertEqual(self.task(i).state, "missing")
        completed(DownloaderType.QB, [{"id": self.digest, "path": row["content_path"]}])
        completed(DownloaderType.QB, [{"id": self.digest, "path": row["content_path"]}])
        self.assertEqual(self.task(i).state, "complete")
        transferred(row["content_path"], ["/library/Film/Film (4K).mkv"], [], False)
        server = SimpleNamespace(server_type="Jellyfin")
        movie = {"type": "Movie", "tmdbid": "14", "path": "/movies/Film/Film (HD).mkv"}
        self.assertFalse(confirm_library(self.store, self.task(i), server, [movie]))
        movie["path"] = "/movies/Film/Film (4K).mkv"
        self.assertTrue(confirm_library(self.store, self.task(i), server, [movie]))
        stored = ActivityLog(self.engine).inbox("viewer", False)["items"]
        self.assertEqual(len(stored), 1)
        self.assertEqual([e["kind"] for e in stored[0]["events"]],
                         ["ready", "sorted", "complete", "missing", "running", "submitted", "match"])
        self.assertNotIn("files", stored[0])
        self.assertEqual(self.feed()["items"][0]["files"], ["Film (4K).mkv"])

    def test_no_completion_on_check_or_recycled_identifier(self):
        qb = Mock()
        i = self.create()
        row = {"hash": self.digest, "state": "checkingUP", "progress": 1}
        qb.get_torrents.return_value = ([row], False)
        monitor_client(self.store, qb, self.kind, [self.task(i)])
        self.assertEqual(self.task(i).state, "submitted")
        row.update(state="uploading", added_on=1)
        monitor_client(self.store, qb, self.kind, [self.task(i)])
        self.assertEqual(self.task(i).state, "unlinked")

    def test_repeated_hash_cannot_take_over_another_accounts_download(self):
        first, second = self.create(), self.create("other")
        self.assertEqual(self.task(first).digest, self.digest)
        self.assertIsNone(self.task(second).digest)
        completed(DownloaderType.QB, [{"id": self.digest, "path": "/input/movie.mkv"}])
        self.assertEqual(self.task(first).state, "complete")
        self.assertEqual(self.task(second).state, "unlinked")
        self.assertIsNone(self.task(second).source)

    def test_paused_subscription_can_start_and_remains_one_task(self):
        i = self.create()
        qb = Mock()
        torrent = {"hash": self.digest, "state": "stoppedDL", "progress": 0}
        qb.get_torrents.return_value = ([torrent], False)
        for _ in range(2):
            monitor_client(self.store, qb, self.kind, [self.task(i)])
        self.assertEqual(self.task(i).state, "awaiting")
        self.assertEqual(self.feed("?tab=issues")["issues"], 1)
        with patch("web.ui.Downloader") as downloader:
            downloader.return_value.activity_client.return_value = qb
            self.assertEqual(self.post("action", "resume", id=i, revision=self.task(i).latest).status_code, 202)
            qb.start_torrents.assert_called_once_with(ids=self.digest)
        torrent.update(state="downloading", progress=.1)
        monitor_client(self.store, qb, self.kind, [self.task(i)])
        torrent.update(state="stalledUP", progress=1)
        monitor_client(self.store, qb, self.kind, [self.task(i)])
        self.assertEqual(self.feed()["items"][0]["state"], "complete")
        self.assertEqual([e["kind"] for e in self.feed()["items"][0]["events"]],
                         ["complete", "running", "awaiting", "submitted", "match"])

    def test_confirm_movie_disc_requires_the_actual_additional_path(self):
        self.media.update(title="Earthlings", tmdbid="30238")
        i = self.create()
        self.store.observe(i, "complete")
        target = "/library/Earthlings (2005)/Earthlings (2005)-cd2.avi"
        self.store.transfer(i, files=[target])
        first = "/movies/Earthlings (2005)/Earthlings (2005)-cd1.avi"
        item = {"type": "Movie", "id": "film", "tmdbid": "30238", "path": first}
        server = object.__new__(Jellyfin)
        server._user = "viewer"
        with patch.object(server, "_Jellyfin__get_sync_data") as query:
            for other in (dict(item, tmdbid="14"), dict(item, path=first.replace("-cd1", "")),
                          dict(item, path=first.replace("-cd1", "-4K-cd1"))):
                self.assertFalse(confirm_library(self.store, self.task(i), server, [other]))
            query.assert_not_called()
            query.return_value = {"Items": [{"Path": first.replace("cd1", "cd3")}]}
            self.assertFalse(confirm_library(self.store, self.task(i), server, [item]))
            query.return_value = {"Items": [{"Path": first.replace("cd1", "cd2")}]}
            self.assertTrue(confirm_library(self.store, self.task(i), server, [item]))
            self.assertEqual(query.call_args.args[0], "Videos/film/AdditionalParts")

    def test_confirm_exact_episodes(self):
        self.media.update(type="TV", episode="S01E09")
        i = self.create()
        self.store.observe(i, "complete")
        self.store.transfer(i, files=["/tv/Show/Season 1/S01E09.mkv"])
        item = {"type": "Series", "id": "series", "tmdbid": "14", "path": "/tv/Show"}
        server = Mock(server_type="Jellyfin")
        server.activity_episodes.return_value = ["/tv/Show/Season 1/S01E08.mkv"]
        self.assertFalse(confirm_library(self.store, self.task(i), server, [item]))
        server.activity_episodes.return_value = ["/tv/Show/Season 1/S01E09.mkv"]
        self.assertTrue(confirm_library(self.store, self.task(i), server, [item]))

    def test_real_download_wrapper_records_subscription_even_on_failure(self):
        media = SimpleNamespace(title="Film", tmdb_id="14", type=MediaType.MOVIE, _activity_subscription="viewer",
                                poster_path="https://private.invalid/token?key=hidden", resource_pix="2160p")
        downloader = object.__new__(inspect.getclosurevars(Downloader).nonlocals["cls"])
        downloader._submit_download = Mock(return_value=(False, "sensitive error"))
        self.assertFalse(downloader.download(media)[0])
        result = self.feed()["items"][0]
        self.assertEqual(result["image"], "")
        self.assertNotIn("sensitive", json.dumps(result))
        self.assertEqual([e["kind"] for e in result["events"]], ["download_error", "match"])

    def test_subscription_owner_survives_background_submission_and_metadata_is_private(self):
        sessions = scoped_session(sessionmaker(bind=self.engine, expire_on_commit=False))
        self.addCleanup(sessions.remove)
        media = SimpleNamespace(title="Film", year="2024", type=MediaType.MOVIE,
                                get_message_image=lambda: "", get_season_episode_string=lambda: "",
                                tmdb_id="14", page_url="", site="", org_string="Film (2024)",
                                enclosure="magnet:?xt=urn:btih:" + self.digest)
        helper = DbHelper()
        sub = object.__new__(Subscribe)
        sub.dbhelper = helper
        sub.sites = Mock()
        sub.indexer = Mock()
        sub.indexer.get_indexer_names.return_value = []
        sub.sites.get_site_names.return_value = []
        with patch("app.db.main_db._Session", sessions):
            with patch("web.security.account_key", return_value="viewer"):
                self.assertEqual(helper.insert_rss_movie(media, state="R"), 0)
            internal = next(iter(sub.get_subscribe_movies(state="R", with_owner=True).values()))
            self.assertEqual(internal["_owner"], "viewer")
            self.assertNotIn("_owner", next(iter(sub.get_subscribe_movies().values())))
            self.assertNotIn("ACTIVITY_OWNER", helper.get_rss_movies()[0].as_dict())
        media._activity_subscription = internal["_owner"]
        client = Mock()
        client.add_torrent.return_value = True
        downloader = object.__new__(inspect.getclosurevars(Downloader).nonlocals["cls"])
        downloader._default_client_type = DownloaderType.QB
        downloader.clients = {self.kind: client}
        downloader.dbhelper = Mock()
        downloader.get_download_setting = Mock(return_value={})
        downloader.get_default_download_setting = Mock(return_value="-1")
        self.assertTrue(downloader.download(media, download_dir="/test", download_setting=1)[0])
        result = self.feed()["items"][0]
        self.assertEqual(result["state"], "submitted")
        self.assertEqual(self.task(result["id"]).digest, self.digest)
        self.assertNotIn(self.digest, json.dumps(result))
        self.assertTrue(result["subscription"])
        self.assertFalse(self.store.inbox("admin", True)["items"])

    def test_hashes_and_control_validate_the_live_task(self):
        info = {"name": "movie.mkv", "pieces": bytes(range(256))}
        self.assertEqual(torrent_digest(bencode({"info": info})), hashlib.sha1(bencode(info)).hexdigest())
        self.assertEqual(torrent_digest("magnet:?xt=urn:btih:" + self.digest), self.digest)
        i = self.create()
        self.store.observe(i, "running")
        with patch("web.ui.Downloader") as downloader:
            qb = downloader.return_value.activity_client.return_value
            record = {"id": i, "revision": self.task(i).latest}
            qb.get_torrents.return_value = ([], False)
            self.assertEqual(self.post("action", "pause", **record).status_code, 409)
            qb.stop_torrents.assert_not_called()
            qb.get_torrents.return_value = ([{"hash": self.digest, "state": "downloading"}], False)
            self.assertEqual(self.post("action", "pause", **record).status_code, 202)
            qb.stop_torrents.assert_called_once_with(ids=self.digest)

    def test_conflict_only_links_the_snapshot_and_never_replaces_an_existing_file(self):
        old = self.root / "Old.mkv"
        source = self.root / "Source.mkv"
        old.write_bytes(b"first")
        source.write_bytes(b"second")
        i = self.create()
        self.store.observe(i, "complete", str(source))
        transferred(str(source), [], [(str(source), str(old))], False)
        item = self.feed()["items"][0]
        self.assertEqual(item["state"], "conflict")
        record = {"id": i, "revision": item["revision"]}
        new = self.root / item["conflict"]["new"]
        new.write_bytes(b"existing")
        self.assertEqual(self.post("action", "keep", **record).status_code, 409)
        self.assertEqual(new.read_bytes(), b"existing")
        new.unlink()
        with patch("config.Config") as config, patch("app.mediaserver.MediaServer") as service:
            config.return_value.get_config.return_value = {
                "media_server": "jellyfin", "refresh_mediaserver": True, "movie_path": str(self.root.parent),
            }
            service.return_value.get_type.return_value = MediaServerType.JELLYFIN
            self.assertEqual(self.post("action", "keep", **record).status_code, 200)
            service.return_value.refresh_library_by_items.assert_called_once_with([
                {"target_path": str(self.root.parent), "directory": str(self.root), "filename": new.name}
            ])
        self.assertEqual(self.post("action", "keep", **record).status_code, 409)
        self.assertEqual(old.read_bytes(), b"first")
        self.assertTrue(source.samefile(new))

    def test_migration_keeps_old_subscriptions_unassigned(self):
        path = self.root / "old.db"
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE CONFIG_USERS(ID INTEGER)")
            for table in ("RSS_TVS", "RSS_MOVIES"):
                db.execute(f"CREATE TABLE {table}(ID INTEGER)")
                db.execute(f"INSERT INTO {table} VALUES (1)")
        ensure_account_schema(path)
        ensure_account_schema(path)
        with sqlite3.connect(path) as db:
            self.assertIsNone(db.execute("SELECT ACTIVITY_OWNER FROM RSS_TVS").fetchone()[0])
            self.assertIsNone(db.execute("SELECT ACTIVITY_OWNER FROM RSS_MOVIES").fetchone()[0])

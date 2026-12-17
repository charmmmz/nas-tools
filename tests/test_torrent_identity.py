"""Real SQLite and hard links, with downloader and TMDB I/O isolated."""
import hashlib
import inspect
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from bencode import bencode
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker

from app.activity import ActivityLog, Task
from app.activity_monitor import transfer_identity
from app.db.models import Base, DOWNLOADMEDIAIDENTITY, TRANSFERHISTORY
from app.downloader import Downloader
from app.filetransfer import FileTransfer
from app.helper import DbHelper
from app.media import Media
from app.utils.types import DownloaderType, MediaType, RmtMode, SyncType
from web.action import media_for_download


class TorrentIdentityTest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.library = self.root / "library"
        self.library.mkdir()
        self.folder = self.root / "release"
        self.folder.mkdir()
        self.video = self.folder / "01234.mkv"
        self.video.write_bytes(b"fixture")
        engine = create_engine("sqlite:///" + str(self.root / "test.db"))
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.session = scoped_session(sessionmaker(bind=engine, expire_on_commit=False))
        self.addCleanup(self.session.remove)
        for target, value in (("app.db.main_db._Session", self.session), ("app.activity._Engine", engine),
                              ("app.filetransfer.Subtitle", Mock()), ("app.media.meta.metainfo.WordsHelper", Mock())):
            p = patch(target, value)
            p.start()
            self.addCleanup(p.stop)
        from app.media.meta.metainfo import WordsHelper
        WordsHelper.return_value.process.side_effect = lambda s: (s, [], {})
        self.store = ActivityLog(engine)
        self.db = DbHelper()
        self.digest = "ab" * 20
        self.info = {"media_type": MediaType.MOVIE, "id": 1891, "title": "The Empire Strikes Back",
                     "release_date": "1980-05-21", "poster_path": "/empire.jpg"}
        self.media = SimpleNamespace(
            type=MediaType.MOVIE, tmdb_id=1891, title=self.info["title"], year="1980",
            org_string="Raw release name", site="", page_url="", poster_path="/empire.jpg",
            enclosure="magnet:?xt=urn:btih:" + self.digest.upper(), _activity_subscription="viewer",
            get_poster_image=lambda: "/empire.jpg", vote_average=8, overview="", description="")
        self.client = Mock()
        self.client.add_torrent.return_value = True
        self.dl = object.__new__(inspect.getclosurevars(Downloader).nonlocals["cls"])
        self.dl._default_client_type = DownloaderType.QB
        self.dl._pt_rmt_mode = RmtMode.LINK
        self.dl._pt_monitor_only = False
        self.dl.clients = {k.value: self.client for k in (DownloaderType.QB, DownloaderType.TR)}
        self.dl.dbhelper = self.db
        self.dl.get_download_setting = Mock(return_value={})
        self.transfer = self.dl.filetransfer = object.__new__(FileTransfer)
        self.transfer.dbhelper = self.db
        self.transfer._min_filesize = 0
        self.transfer.progress = self.transfer.message = self.transfer.threadhelper = Mock()
        self.transfer._refresh_mediaserver = self.transfer._scraper_flag = False
        self.transfer.media = object.__new__(Media)
        self.transfer.media.tmdb = Mock()
        self.transfer.media.meta = Mock()
        self.transfer.media.get_tmdb_info = Mock(return_value=self.info)
        self.transfer.media.save_rename_cache = Mock()
        self.transfer.get_moive_dest_path = lambda m: (m.title, m.title)
        self.transfer._FileTransfer__get_best_target_path = Mock(return_value=str(self.library))

    def submit(self, **kwargs):
        return self.dl.download(self.media, download_dir=str(self.root), download_setting="1", **kwargs)[0]

    def add_identity(self, digest=None, mid="1891", kind="MOV", **values):
        return self.db.upsert_download_media_identity(dict(
            download_id=self.digest if digest is None else digest, title=self.info["title"],
            torrent_name=self.video.name, media_type=kind, tmdbid=mid, **values))

    def test_qb_success_to_renamed_folder_to_library_and_activity(self):
        self.assertTrue(self.submit())
        self.assertEqual(self.session.query(DOWNLOADMEDIAIDENTITY).one().DOWNLOAD_ID, self.digest)
        self.client.get_transfer_task.return_value = [{"id": self.digest.upper(), "path": str(self.folder)}]
        with patch("app.downloader.downloader.Config") as config:
            config.return_value.get_config.return_value = {}
            self.assertTrue(self.dl.transfer())
        item = self.store.inbox("viewer", False)["items"][0]
        self.assertEqual((item["state"], item["tmdbid"]), ("sorted", "1891"))
        self.assertTrue(item["image"].endswith("/empire.jpg"))
        self.assertNotIn(self.digest, json.dumps(item))
        row = self.session.query(TRANSFERHISTORY).one()
        self.assertEqual(row.TMDBID, 1891)
        self.assertTrue((Path(row.DEST_PATH) / row.DEST_FILENAME).samefile(self.video))
        self.transfer.media.get_tmdb_info.assert_called_once_with(
            mtype=MediaType.MOVIE, tmdbid="1891", append_to_response="all")
        self.transfer.media.meta.get_meta_data_by_key.assert_not_called()
        self.transfer.media.save_rename_cache.assert_not_called()

    def test_transmission_uses_info_dictionary_not_queue_number_even_without_activity(self):
        del self.media._activity_subscription
        self.dl._default_client_type = DownloaderType.TR
        self.client.add_torrent.return_value = SimpleNamespace(id=123)
        info = {"name": "renamed.mkv", "pieces": bytes(range(20)), "length": 7}
        digest = hashlib.sha1(bencode(info)).hexdigest()
        with patch("app.activity.request_account", return_value=None), patch("app.downloader.downloader.Torrent") as t:
            t.return_value.read_torrent_content.return_value = (bencode({"info": info}), "", [], "")
            self.assertTrue(self.submit(torrent_file="opaque.torrent"))
        self.assertEqual(self.session.query(Task).count(), 0)
        self.assertEqual(self.session.query(DOWNLOADMEDIAIDENTITY).one().DOWNLOAD_ID, digest)
        self.assertEqual(transfer_identity(self.video, digest)[1:], ("MOV", "1891"))
        self.assertIsNone(transfer_identity(self.video, "123"))

    def test_no_mapping_on_failure_invalid_id_or_unrelated_hash(self):
        self.client.add_torrent.return_value = False
        self.assertFalse(self.submit())
        self.assertEqual(self.session.query(DOWNLOADMEDIAIDENTITY).count(), 0)
        self.client.add_torrent.return_value = True
        self.media.tmdb_id = "0"
        self.assertTrue(self.submit())
        self.assertEqual(self.session.query(DOWNLOADMEDIAIDENTITY).count(), 0)
        self.add_identity("f" * 40)
        self.assertIsNone(transfer_identity(self.video, self.digest))
        self.assertIsNone(transfer_identity(self.video))

    def test_metadata_survives_hashless_writes_and_duplicate_conflicting_ids(self):
        self.add_identity(poster="/film.jpg")
        self.add_identity(digest="", mid="100")
        self.assertFalse(self.add_identity(mid="100"))
        self.assertFalse(self.add_identity(kind="TV"))
        self.add_identity()
        self.assertEqual(transfer_identity(self.video, self.digest)[1:], ("MOV", "1891"))
        task = self.store.create("other", dict(type="MOV", tmdbid="", title="file", subscription=False))
        self.store.bind(task, DownloaderType.QB.value, self.digest)
        item = self.store.inbox("other", False)["items"][0]
        self.assertEqual(item["tmdbid"], "1891")
        self.assertTrue(item["image"].endswith("/film.jpg"))
        self.assertNotIn("digest", item)

    def test_watcher_before_and_after_poll_and_multiple_movies(self):
        self.assertTrue(self.submit())
        job = self.session.query(Task).one()
        self.client.get_torrents.return_value = ([dict(hash=self.digest, state="uploading", progress=1,
                                                       content_path=str(self.folder))], False)
        self.client.get_replace_path.side_effect = lambda p: p
        with patch("app.downloader.Downloader", return_value=self.dl):
            self.assertEqual(transfer_identity(self.video)[1:], ("MOV", "1891"))
        self.store.observe(job.id, "complete", str(self.folder))
        self.assertIsNone(transfer_identity(self.root / "release2" / self.video.name))
        self.assertTrue(self.transfer._download_match(self.video, [self.video], None, 0))
        (self.folder / "different.mkv").touch()
        self.assertIsNone(self.transfer._download_match(self.video, [self.video], None, 0))

    def test_legacy_task_without_mapping_and_ambiguous_paths(self):
        for digest, mid in ((self.digest, "1891"), ("e" * 40, "11")):
            task = self.store.create("viewer", dict(type="MOV", tmdbid=mid, title="Film", subscription=False))
            self.store.bind(task, DownloaderType.QB.value, digest)
            self.store.observe(task, "complete", str(self.folder))
            self.assertEqual(transfer_identity(self.folder, digest)[1:], ("MOV", mid))
        self.assertIsNone(transfer_identity(self.video))
        self.add_identity(mid="11")
        self.assertIsNone(transfer_identity(self.folder, self.digest))

    def test_filename_fallback_updates_only_the_matching_activity(self):
        from app.activity_monitor import transferred
        task = self.store.create("viewer", dict(type="MOV", tmdbid="0", title="opaque", subscription=False))
        self.store.bind(task, DownloaderType.QB.value, self.digest)
        self.store.observe(task, "complete", str(self.video))
        transferred(str(self.video), [str(self.library / "target")], [], False,
                    digest="b" * 40, identified=self.media)
        self.assertEqual(self.store.inbox("viewer", False)["items"][0]["state"], "complete")
        transferred(str(self.video), [str(self.library / "target")], [], False,
                    digest=self.digest, identified=self.media)
        item = self.store.inbox("viewer", False)["items"][0]
        self.assertEqual((item["state"], item["tmdbid"], item["title"]), ("sorted", "1891", self.info["title"]))

    def test_tv_keeps_individual_episode_numbers_without_remembering_filenames(self):
        self.add_identity(kind="TV", mid="42")
        self.transfer.media.get_tmdb_info.return_value = dict(id=42, media_type=MediaType.TV, name="Show")
        files = [self.folder / f"Random.S02E0{i}.mkv" for i in (1, 2)]
        for f in files:
            f.touch()
        paths = list(map(str, files))
        info, kind = self.transfer._download_match(self.folder, paths, self.digest, 0)
        items = self.transfer.media.get_media_info_on_files(paths, info, kind, from_download=True)
        self.assertEqual([(m.tmdb_id, m.begin_season, m.begin_episode) for m in items.values()],
                         [(42, 2, 1), (42, 2, 2)])
        self.transfer.media.save_rename_cache.assert_not_called()

    def test_fallback_and_manual_override(self):
        self.add_identity()
        self.transfer.media.get_media_info_on_files = Mock(return_value={})
        for digest, manual, response in (("c" * 40, None, self.info), (self.digest, self.info, None),
                                         (self.digest, None, None), (self.digest, None, dict(self.info, id=7))):
            with self.subTest(digest=digest, manual=manual, response=response):
                self.transfer.media.get_tmdb_info.reset_mock()
                self.transfer.media.get_tmdb_info.return_value = response
                self.transfer.transfer_media(SyncType.MAN, str(self.video), RmtMode.LINK,
                                             tmdb_info=manual, torrent_hash=digest)
                args = self.transfer.media.get_media_info_on_files.call_args
                self.assertIs(args.args[1], manual)
                if manual or digest != self.digest:
                    self.transfer.media.get_tmdb_info.assert_not_called()

    def test_external_collection_reuses_each_member_id_during_transfer(self):
        from app.torrent_metadata import scan_client

        self.video.unlink()
        files = {42: self.folder / "Arrival.2016.mkv", 7: self.folder / "Dune.2021.mkv"}
        films = {
            "42": dict(self.info, id=42, title="Arrival", release_date="2016-01-01"),
            "7": dict(self.info, id=7, title="Dune", release_date="2021-01-01"),
        }
        for path in files.values():
            path.write_bytes(b"fixture")
        self.client.get_torrents.return_value = ([dict(hash=self.digest, name="release", state="downloading",
                                                       added_on=12345, size=14)], False)
        self.client.get_files.return_value = [dict(name="release/" + p.name, size=7) for p in files.values()]
        search = Mock()
        search.identity_candidates.side_effect = [([films["42"]], True), ([films["7"]], True)]
        with patch("app.torrent_metadata._due", {}), patch("app.torrent_metadata._roots", {}):
            scan_client(self.store, self.client, DownloaderType.QB, search)
        self.transfer.media.get_tmdb_info.side_effect = lambda **kw: films[str(kw["tmdbid"])]
        self.client.get_transfer_task.return_value = [{"id": self.digest, "path": str(self.folder)}]
        with patch("app.downloader.downloader.Config") as config:
            config.return_value.get_config.return_value = {}
            self.assertTrue(self.dl.transfer())
        self.assertEqual(self.session.query(DOWNLOADMEDIAIDENTITY).count(), 0)
        rows = self.session.query(TRANSFERHISTORY).all()
        self.assertEqual({row.TMDBID for row in rows}, set(files))
        self.assertEqual(self.transfer.media.get_tmdb_info.call_count, len(files))
        for row in rows:
            self.assertTrue((Path(row.DEST_PATH) / row.DEST_FILENAME).samefile(files[row.TMDBID]))
        self.transfer.media.meta.get_meta_data_by_key.assert_not_called()
        self.transfer.media.save_rename_cache.assert_not_called()

    def test_classic_web_prefers_selected_movie_and_only_parses_unknown_results(self):
        row = SimpleNamespace(TYPE="MOV", TMDBID="1891", TORRENT_NAME="obscure.mkv", DESCRIPTION="",
                              TITLE=self.info["title"], YEAR="1980", POSTER="/art.jpg", IMAGE="")
        with patch("web.action.Media") as api:
            api.return_value.get_tmdb_info.return_value = self.info
            self.assertEqual(media_for_download(row).tmdb_id, 1891)
            api.return_value.get_media_info.assert_not_called()
            row.TMDBID = "0"
            media_for_download(row)
            api.return_value.get_media_info.assert_called_once()

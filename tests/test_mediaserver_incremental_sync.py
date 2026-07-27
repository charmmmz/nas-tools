import datetime
from unittest import TestCase
from unittest.mock import Mock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker

import app.db.media_db as media_db_module
from app.db.media_db import MediaDb
from app.db.models import BaseMedia, MEDIASYNCITEMS, MEDIASYNCSTATISTIC
from app.mediaserver.client.emby import Emby
from app.mediaserver.client.plex import Plex
from app.mediaserver.webhook_event import WebhookEvent


class FakeResponse:
    def __init__(self, payload=None, status_code=200):
        self._payload = payload or {}
        self.status_code = status_code

    def json(self):
        return self._payload


class FakeRequest:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def get_res(self, url, params=None):
        self.calls.append((url, params))
        return self.response


class EmbyBatchItemsTest(TestCase):
    @staticmethod
    def build_client():
        client = object.__new__(Emby)
        client._host = "http://emby.local:8096/"
        client._apikey = "api-key"
        return client

    def test_get_items_uses_one_recursive_batch_request_with_required_fields(self):
        request = FakeRequest(FakeResponse({
            "Items": [
                {
                    "Id": "movie-1",
                    "ParentId": "folder-1",
                    "Type": "Movie",
                    "Name": "Movie",
                    "OriginalTitle": "Original Movie",
                    "ProductionYear": 2026,
                    "DateCreated": "2026-07-26T12:30:00.0000000Z",
                    "ProviderIds": {"Tmdb": "10", "Imdb": "tt10"},
                    "Path": "/media/movie.mkv"
                },
                {"Id": "folder-1", "Type": "Folder", "Name": "Folder"}
            ]
        }))
        client = self.build_client()

        with patch("app.mediaserver.client.emby.RequestUtils", return_value=request):
            items = list(client.get_items("library-1"))

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0], {
            "id": "movie-1",
            "library": "folder-1",
            "type": "Movie",
            "title": "Movie",
            "originalTitle": "Original Movie",
            "year": 2026,
            "tmdbid": "10",
            "imdbid": "tt10",
            "path": "/media/movie.mkv",
            "dateCreated": "2026-07-26T12:30:00.0000000Z",
            "json": str({
                "Id": "movie-1",
                "ParentId": "folder-1",
                "Type": "Movie",
                "Name": "Movie",
                "OriginalTitle": "Original Movie",
                "ProductionYear": 2026,
                "DateCreated": "2026-07-26T12:30:00.0000000Z",
                "ProviderIds": {"Tmdb": "10", "Imdb": "tt10"},
                "Path": "/media/movie.mkv"
            })
        })
        self.assertEqual(len(request.calls), 1)
        url, params = request.calls[0]
        self.assertEqual(url, "http://emby.local:8096/emby/Items")
        self.assertEqual(params["ParentId"], "library-1")
        self.assertTrue(params["Recursive"])
        self.assertEqual(params["IncludeItemTypes"], "Movie,Series")
        self.assertIn("ProductionYear", params["Fields"])
        self.assertIn("OriginalTitle", params["Fields"])
        self.assertIn("DateCreated", params["Fields"])
        self.assertFalse(params["EnableImages"])
        self.assertFalse(params["EnableUserData"])

    def test_get_items_raises_when_batch_snapshot_is_incomplete(self):
        request = FakeRequest(FakeResponse(status_code=500))
        client = self.build_client()

        with patch("app.mediaserver.client.emby.RequestUtils", return_value=request):
            with self.assertRaisesRegex(RuntimeError, "HTTP状态：500"):
                list(client.get_items("library-1"))


class PlexItemsTest(TestCase):
    def test_get_items_maps_added_at_to_date_created(self):
        item = Mock(
            key="/library/metadata/1",
            librarySectionID=1,
            type="movie",
            title="Movie",
            year=2026,
            addedAt=datetime.datetime(2026, 7, 26, 12, 30, 0),
        )
        section = Mock()
        section.all.return_value = [item]
        client = object.__new__(Plex)
        client._plex = Mock()
        client._plex.library.sectionByID.return_value = section

        items = [entry for entry in client.get_items("1") if entry]

        self.assertEqual(items[0]["dateCreated"], "2026-07-26T12:30:00")


class MediaDbSnapshotTest(TestCase):
    def setUp(self):
        self.original_engine = media_db_module._Engine
        self.original_session = media_db_module._Session
        self.engine = create_engine("sqlite:///:memory:")
        self.session_factory = scoped_session(sessionmaker(bind=self.engine,
                                                           autoflush=True,
                                                           autocommit=False))
        BaseMedia.metadata.create_all(self.engine)
        media_db_module._Engine = self.engine
        media_db_module._Session = self.session_factory
        self.db = MediaDb()

    def tearDown(self):
        MediaDb._date_created_backfill_required = False
        self.session_factory.remove()
        self.engine.dispose()
        media_db_module._Engine = self.original_engine
        media_db_module._Session = self.original_session

    @staticmethod
    def item(item_id, item_type, title, year, tmdbid=None, date_created=None):
        return {
            "id": item_id,
            "library": "library-1",
            "type": item_type,
            "title": title,
            "originalTitle": title,
            "year": year,
            "tmdbid": tmdbid,
            "imdbid": None,
            "path": "/media/%s" % item_id,
            "dateCreated": date_created,
        }

    def test_sync_snapshot_applies_add_update_delete_in_one_server_scope(self):
        first = self.db.sync_snapshot("Emby", [
            self.item("movie-1", "Movie", "Old Title", 2025, "1"),
            self.item("series-1", "Series", "Series", 2024, "2")
        ])
        self.db.insert("Jellyfin", self.item("jellyfin-1", "Movie", "Keep", 2020))

        original_movie = self.db.session.query(MEDIASYNCITEMS).filter(
            MEDIASYNCITEMS.SERVER == "Emby",
            MEDIASYNCITEMS.ITEM_ID == "movie-1"
        ).one()
        original_database_id = original_movie.ID

        second = self.db.sync_snapshot("Emby", [
            self.item("movie-1", "Movie", "New Title", 2026, "1"),
            self.item("movie-2", "Movie", "New Movie", 2026, "3")
        ])

        self.assertEqual(first, {
            "total_count": 2,
            "movie_count": 1,
            "tv_count": 1,
            "added_count": 2,
            "updated_count": 0,
            "deleted_count": 0,
            "unchanged_count": 0
        })
        self.assertEqual(second, {
            "total_count": 2,
            "movie_count": 2,
            "tv_count": 0,
            "added_count": 1,
            "updated_count": 1,
            "deleted_count": 1,
            "unchanged_count": 0
        })

        emby_items = self.db.session.query(MEDIASYNCITEMS).filter(
            MEDIASYNCITEMS.SERVER == "Emby"
        ).order_by(MEDIASYNCITEMS.ITEM_ID).all()
        self.assertEqual([item.ITEM_ID for item in emby_items], ["movie-1", "movie-2"])
        self.assertEqual(emby_items[0].ID, original_database_id)
        self.assertEqual(emby_items[0].TITLE, "New Title")
        self.assertEqual(emby_items[0].YEAR, "2026")
        self.assertEqual(
            self.db.session.query(MEDIASYNCITEMS).filter(
                MEDIASYNCITEMS.SERVER == "Jellyfin"
            ).count(),
            1
        )

        statistics = self.db.session.query(MEDIASYNCSTATISTIC).filter(
            MEDIASYNCSTATISTIC.SERVER == "Emby"
        ).one()
        self.assertEqual(statistics.TOTAL_COUNT, "2")
        self.assertEqual(statistics.MOVIE_COUNT, "2")
        self.assertEqual(statistics.TV_COUNT, "0")

    def test_list_synced_items_sorts_by_date_created_before_pagination(self):
        self.db.sync_snapshot("Emby", [
            self.item("movie-old", "Movie", "Zulu", 2024, date_created="2024-01-01T00:00:00Z"),
            self.item("movie-new", "Movie", "Alpha", 2026, date_created="2026-07-26T12:30:00Z"),
            self.item("movie-middle", "Movie", "Bravo", 2025, date_created="2025-03-15T08:00:00Z"),
        ])

        first_page, total = self.db.list_synced_items(
            item_type="Movie",
            page=1,
            page_size=2,
            sort_by="date_created",
        )
        second_page, _ = self.db.list_synced_items(
            item_type="Movie",
            page=2,
            page_size=2,
            sort_by="date_created",
        )

        self.assertEqual(total, 3)
        self.assertEqual([item.ITEM_ID for item in first_page], ["movie-new", "movie-middle"])
        self.assertEqual([item.ITEM_ID for item in second_page], ["movie-old"])

    def test_init_db_adds_date_created_column_to_existing_media_table(self):
        legacy_engine = create_engine("sqlite:///:memory:")
        try:
            with legacy_engine.begin() as connection:
                connection.execute(
                    media_db_module.text(
                        'CREATE TABLE "MEDIASYNC_ITEMS" ("ID" INTEGER PRIMARY KEY, '
                        '"TITLE" TEXT)'
                    )
                )
                connection.execute(
                    media_db_module.text(
                        'INSERT INTO "MEDIASYNC_ITEMS" ("TITLE") VALUES ("Legacy Movie")'
                    )
                )
            with patch.object(media_db_module, "_Engine", legacy_engine):
                MediaDb.init_db()
            with legacy_engine.connect() as connection:
                columns = {
                    row[1]
                    for row in connection.execute(
                        media_db_module.text("PRAGMA table_info('MEDIASYNC_ITEMS')")
                    )
                }
                indexes = {
                    row[1]
                    for row in connection.execute(
                        media_db_module.text("PRAGMA index_list('MEDIASYNC_ITEMS')")
                    )
                }
        finally:
            legacy_engine.dispose()

        self.assertIn("DATE_CREATED", columns)
        self.assertIn("ix_MEDIASYNC_ITEMS_DATE_CREATED", indexes)
        self.assertTrue(MediaDb.consume_date_created_backfill_required())
        self.assertFalse(MediaDb.consume_date_created_backfill_required())

    def test_sync_snapshot_does_not_rewrite_unchanged_rows(self):
        item = self.item("movie-1", "Movie", "Movie", 2026, "1")
        self.db.sync_snapshot("Emby", [item])
        original = self.db.session.query(MEDIASYNCITEMS).filter(
            MEDIASYNCITEMS.SERVER == "Emby",
            MEDIASYNCITEMS.ITEM_ID == "movie-1"
        ).one()

        result = self.db.sync_snapshot("Emby", [item])
        current = self.db.session.query(MEDIASYNCITEMS).filter(
            MEDIASYNCITEMS.SERVER == "Emby",
            MEDIASYNCITEMS.ITEM_ID == "movie-1"
        ).one()

        self.assertEqual(result["unchanged_count"], 1)
        self.assertEqual(result["added_count"], 0)
        self.assertEqual(result["updated_count"], 0)
        self.assertEqual(result["deleted_count"], 0)
        self.assertEqual(current.ID, original.ID)

    def test_sync_snapshot_rolls_back_all_changes_when_commit_fails(self):
        original = self.item("movie-1", "Movie", "Original", 2025, "1")
        self.db.sync_snapshot("Emby", [original])
        session = self.db.session

        with patch.object(session, "commit", side_effect=RuntimeError("commit failed")):
            with self.assertRaisesRegex(RuntimeError, "commit failed"):
                self.db.sync_snapshot("Emby", [
                    self.item("movie-1", "Movie", "Changed", 2026, "1"),
                    self.item("movie-2", "Movie", "New", 2026, "2")
                ])

        items = session.query(MEDIASYNCITEMS).filter(
            MEDIASYNCITEMS.SERVER == "Emby"
        ).all()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].ITEM_ID, "movie-1")
        self.assertEqual(items[0].TITLE, "Original")
        self.assertEqual(items[0].YEAR, "2025")


class EmbyLibraryWebhookTest(TestCase):
    def setUp(self):
        WebhookEvent._library_sync_timer = None

    def tearDown(self):
        timer = WebhookEvent._library_sync_timer
        if timer:
            timer.cancel()
        WebhookEvent._library_sync_timer = None

    @staticmethod
    def build_handler():
        handler = object.__new__(WebhookEvent)
        handler.mediaserver = Mock()
        return handler

    def test_library_event_schedules_debounced_snapshot_without_parsing_sparse_item(self):
        handler = self.build_handler()
        timer = Mock()

        with patch("app.mediaserver.webhook_event.threading.Timer", return_value=timer) as timer_factory:
            handler.emby_action({
                "Event": "library.deleted",
                "Item": {"Id": "movie-1", "Type": "Movie", "Overview": None}
            })

        timer_factory.assert_called_once_with(
            WebhookEvent.LIBRARY_SYNC_DELAY_SECONDS,
            handler.mediaserver.sync_mediaserver
        )
        self.assertTrue(timer.daemon)
        timer.start.assert_called_once_with()

    def test_consecutive_library_events_cancel_previous_timer(self):
        handler = self.build_handler()
        first_timer = Mock()
        second_timer = Mock()

        with patch("app.mediaserver.webhook_event.threading.Timer",
                   side_effect=[first_timer, second_timer]):
            handler.emby_action({"Event": "library.new"})
            handler.emby_action({"Event": "library.deleted"})

        first_timer.cancel.assert_called_once_with()
        second_timer.start.assert_called_once_with()

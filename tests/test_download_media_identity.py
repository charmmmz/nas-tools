# -*- coding: utf-8 -*-

import json
import sqlite3
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase

from app.download_media_identity import (
    build_download_identity_index,
    build_download_media_identity_payload,
    ensure_download_media_identity_schema,
    extract_download_id,
    find_download_identity_for_torrent,
    merge_download_identity,
)


ROOT_DIR = Path(__file__).resolve().parents[1]


class DownloadMediaIdentitySchemaTest(TestCase):
    def test_ensure_schema_creates_identity_table_and_indexes(self):
        with tempfile.NamedTemporaryFile(suffix=".db") as db_file:
            ensure_download_media_identity_schema(db_file.name)

            with sqlite3.connect(db_file.name) as conn:
                tables = {row[0] for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )}
                columns = {
                    row[1]
                    for row in conn.execute("PRAGMA table_info('DOWNLOAD_MEDIA_IDENTITY')")
                }
                indexes = {
                    row[1]
                    for row in conn.execute("PRAGMA index_list('DOWNLOAD_MEDIA_IDENTITY')")
                }

        self.assertIn("DOWNLOAD_MEDIA_IDENTITY", tables)
        self.assertIn("DOWNLOAD_ID", columns)
        self.assertIn("TORRENT_NAME", columns)
        self.assertIn("TMDBID", columns)
        self.assertIn("RESPIX", columns)
        self.assertIn("RESTYPE", columns)
        self.assertIn("VIDEO_CODEC", columns)
        self.assertIn("AUDIO_CODEC", columns)
        self.assertIn("ix_DOWNLOAD_MEDIA_IDENTITY_DOWNLOAD_ID", indexes)
        self.assertIn("ix_DOWNLOAD_MEDIA_IDENTITY_TORRENT_NAME", indexes)


class DownloadMediaIdentityHelperTest(TestCase):
    def test_extract_download_id_handles_common_downloader_return_shapes(self):
        self.assertEqual(extract_download_id("hash-value"), "hash-value")
        self.assertEqual(extract_download_id(123), "123")
        self.assertEqual(extract_download_id(SimpleNamespace(id=456)), "456")
        self.assertEqual(extract_download_id({"hash": "abc"}), "abc")
        self.assertEqual(extract_download_id(True), "")
        self.assertEqual(extract_download_id(None), "")

    def test_payload_uses_search_result_identity_and_qbit_name_fallback(self):
        search_result = SimpleNamespace(
            ID=12,
            SEARCH_ID="search-1",
            TORRENT_NAME="The.Movie.2026.2160p.WEB-DL",
            TITLE="The Movie",
            YEAR="2026",
            TYPE="MOV",
            TMDBID="999",
            POSTER="/poster.jpg",
            IMAGE="/backdrop.jpg",
            OVERVIEW="Overview text",
            RES_TYPE=json.dumps({
                "respix": "2160p",
                "restype": "WEB-DL",
                "reseffect": "HDR",
                "video_encode": "HEVC"
            }),
            SEARCH_META=json.dumps({
                "audio_codec": "Atmos TrueHD 7.1"
            }),
        )

        payload = build_download_media_identity_payload(search_result, download_result=True)

        self.assertEqual(payload["download_id"], "")
        self.assertEqual(payload["torrent_name"], "The.Movie.2026.2160p.WEB-DL")
        self.assertEqual(payload["title"], "The Movie")
        self.assertEqual(payload["year"], "2026")
        self.assertEqual(payload["media_type"], "MOV")
        self.assertEqual(payload["tmdbid"], "999")
        self.assertEqual(payload["poster"], "/poster.jpg")
        self.assertEqual(payload["image"], "/backdrop.jpg")
        self.assertEqual(payload["search_id"], "search-1")
        self.assertEqual(payload["search_result_id"], "12")
        self.assertEqual(payload["respix"], "2160p")
        self.assertEqual(payload["restype"], "WEB-DL")
        self.assertEqual(payload["effect"], "HDR")
        self.assertEqual(payload["video_codec"], "HEVC")
        self.assertEqual(payload["audio_codec"], "Atmos TrueHD 7.1")

    def test_index_finds_identity_by_download_id_then_torrent_name(self):
        by_id = SimpleNamespace(
            DOWNLOAD_ID="hash-a",
            TORRENT_NAME="Wrong.Name",
            TMDBID="1",
            TYPE="MOV",
            TITLE="By ID",
            YEAR="2025",
            POSTER="/id.jpg",
            IMAGE="",
            OVERVIEW="",
            RESPIX="1080p",
            RESTYPE="WEB-DL",
            VIDEO_CODEC="H264",
            AUDIO_CODEC="AAC",
            EFFECT="",
        )
        by_name = SimpleNamespace(
            DOWNLOAD_ID="",
            TORRENT_NAME="The.Movie.2026.2160p.WEB-DL",
            TMDBID="999",
            TYPE="MOV",
            TITLE="The Movie",
            YEAR="2026",
            POSTER="/poster.jpg",
            IMAGE="/backdrop.jpg",
            OVERVIEW="Overview text",
            RESPIX="2160p",
            RESTYPE="WEB-DL",
            VIDEO_CODEC="HEVC",
            AUDIO_CODEC="Atmos TrueHD 7.1",
            EFFECT="HDR",
        )
        index = build_download_identity_index([by_id, by_name])

        self.assertEqual(
            find_download_identity_for_torrent({"id": "hash-a", "name": "Other"}, index).TITLE,
            "By ID",
        )
        self.assertEqual(
            find_download_identity_for_torrent(
                {"id": "hash-b", "name": "The.Movie.2026.2160p.WEB-DL"},
                index,
            ).TMDBID,
            "999",
        )

    def test_merge_download_identity_adds_media_fields_without_overwriting_progress(self):
        torrent = {
            "id": "hash-b",
            "name": "The.Movie.2026.2160p.WEB-DL",
            "progress": 9,
            "state": "Downloading",
        }
        identity = SimpleNamespace(
            DOWNLOAD_ID="",
            TORRENT_NAME="The.Movie.2026.2160p.WEB-DL",
            TMDBID="999",
            TYPE="MOV",
            TITLE="The Movie",
            YEAR="2026",
            POSTER="/poster.jpg",
            IMAGE="/backdrop.jpg",
            OVERVIEW="Overview text",
            RESPIX="2160p",
            RESTYPE="WEB-DL",
            VIDEO_CODEC="HEVC",
            AUDIO_CODEC="Atmos TrueHD 7.1",
            EFFECT="HDR",
        )

        merge_download_identity(torrent, identity)

        self.assertEqual(torrent["id"], "hash-b")
        self.assertEqual(torrent["progress"], 9)
        self.assertEqual(torrent["tmdbid"], "999")
        self.assertEqual(torrent["type"], "MOV")
        self.assertEqual(torrent["year"], "2026")
        self.assertEqual(torrent["title"], "The Movie (2026)")
        self.assertEqual(torrent["image"], "/poster.jpg")
        self.assertEqual(torrent["backdrop"], "/backdrop.jpg")
        self.assertEqual(torrent["overview"], "Overview text")
        self.assertEqual(torrent["respix"], "2160p")
        self.assertEqual(torrent["restype"], "WEB-DL")
        self.assertEqual(torrent["effect"], "HDR")
        self.assertEqual(torrent["video_codec"], "HEVC")
        self.assertEqual(torrent["audio_codec"], "Atmos TrueHD 7.1")


class DownloadMediaIdentityWiringTest(TestCase):
    def test_db_update_runs_download_identity_schema_guard(self):
        init_py = (ROOT_DIR / "app/db/__init__.py").read_text(encoding="utf-8")

        self.assertIn("ensure_download_media_identity_schema", init_py)
        self.assertIn("ensure_download_media_identity_schema(db_location)", init_py)

    def test_db_helper_exposes_download_identity_methods(self):
        db_helper = (ROOT_DIR / "app/helper/db_helper.py").read_text(encoding="utf-8")
        models = (ROOT_DIR / "app/db/models.py").read_text(encoding="utf-8")

        self.assertIn("class DOWNLOADMEDIAIDENTITY", models)
        self.assertIn("def upsert_download_media_identity", db_helper)
        self.assertIn("def get_download_media_identities", db_helper)

    def test_web_action_uses_common_downloader_and_merges_download_identity(self):
        action = (ROOT_DIR / "web/action.py").read_text(encoding="utf-8")
        downloader = (ROOT_DIR / "app/downloader/downloader.py").read_text(encoding="utf-8")

        self.assertIn("search_result=res", action)
        self.assertIn("upsert_download_media_identity", downloader)
        self.assertIn("build_download_identity_index", action)
        self.assertIn("find_download_identity_for_torrent", action)
        self.assertIn("merge_download_identity", action)

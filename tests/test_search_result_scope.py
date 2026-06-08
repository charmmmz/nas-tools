# -*- coding: utf-8 -*-

import sqlite3
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase

from app.search_result_scope import (
    ensure_search_result_scope_schema,
    finish_search_task,
    get_search_task,
    new_search_id,
    search_result_matches,
    start_search_task,
)


ROOT_DIR = Path(__file__).resolve().parents[1]


class SearchResultScopeTest(TestCase):
    def test_new_search_id_is_unique_and_non_empty(self):
        first = new_search_id()
        second = new_search_id()

        self.assertTrue(first)
        self.assertNotEqual(first, second)

    def test_search_result_matches_filters_by_search_id_when_present(self):
        scoped_item = SimpleNamespace(SEARCH_ID="search-a")
        legacy_item = SimpleNamespace()

        self.assertTrue(search_result_matches(scoped_item, "search-a"))
        self.assertFalse(search_result_matches(scoped_item, "search-b"))
        self.assertFalse(search_result_matches(legacy_item, "search-a"))
        self.assertTrue(search_result_matches(legacy_item, None))

    def test_search_task_lifecycle_tracks_completion(self):
        search_id = new_search_id()

        start_search_task(search_id, keyword="Arrival")
        running = get_search_task(search_id)

        self.assertEqual("running", running["state"])
        self.assertEqual("Arrival", running["keyword"])

        finish_search_task(search_id, code=1, msg="not found")
        finished = get_search_task(search_id)

        self.assertEqual("finished", finished["state"])
        self.assertEqual(1, finished["code"])
        self.assertEqual("not found", finished["msg"])


class SearchResultSchemaGuardTest(TestCase):
    def test_ensure_search_result_scope_schema_adds_missing_column_and_index(self):
        with tempfile.NamedTemporaryFile(suffix=".db") as db_file:
            with sqlite3.connect(db_file.name) as conn:
                conn.execute("""
                    CREATE TABLE SEARCH_RESULT_INFO (
                        ID INTEGER PRIMARY KEY,
                        TORRENT_NAME TEXT
                    )
                """)

            ensure_search_result_scope_schema(db_file.name)

            with sqlite3.connect(db_file.name) as conn:
                columns = {row[1] for row in conn.execute("PRAGMA table_info('SEARCH_RESULT_INFO')")}
                indexes = {row[1] for row in conn.execute("PRAGMA index_list('SEARCH_RESULT_INFO')")}

            self.assertIn("SEARCH_ID", columns)
            self.assertIn("ix_SEARCH_RESULT_INFO_SEARCH_ID", indexes)


class SearchResultTemplateTest(TestCase):
    def test_wait_search_result_builds_encoded_result_url(self):
        navigation = (ROOT_DIR / "web/templates/navigation.html").read_text(encoding="utf-8")

        self.assertIn("build_search_result_page(title, search_id)", navigation)
        self.assertIn("encodeURIComponent(title || \"\")", navigation)
        self.assertIn("encodeURIComponent(search_id || \"\")", navigation)

    def test_download_modal_posts_search_id(self):
        navigation = (ROOT_DIR / "web/templates/navigation.html").read_text(encoding="utf-8")
        search = (ROOT_DIR / "web/templates/search.html").read_text(encoding="utf-8")

        self.assertIn('id="search_download_search_id"', navigation)
        self.assertIn('"search_id": search_id', navigation)
        self.assertIn("torrent.search_id", search)

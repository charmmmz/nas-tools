# -*- coding: utf-8 -*-

import sqlite3
import tempfile
from pathlib import Path
from unittest import TestCase

from app.search_result_scope import (
    build_search_result_key,
    ensure_search_result_scope_schema,
)


ROOT_DIR = Path(__file__).resolve().parents[1]


class SearchHistoryManagementTest(TestCase):
    def test_build_search_result_key_uses_tmdb_identity_when_available(self):
        key = build_search_result_key(
            content="Dune",
            ident_flag=True,
            tmdbid="438631",
            media_type="MOV",
        )

        self.assertEqual("tmdb:MOV:438631", key)

    def test_build_search_result_key_normalizes_advanced_search_filters(self):
        first = build_search_result_key(
            content="Dune 2021",
            ident_flag=False,
            filters={"site": ["SiteB", "SiteA"], "pix": "4K"},
        )
        second = build_search_result_key(
            content="  dune   2021 ",
            ident_flag=False,
            filters={"pix": "4K", "site": ["SiteA", "SiteB"]},
        )
        different_filters = build_search_result_key(
            content="Dune 2021",
            ident_flag=False,
            filters={"site": ["SiteA"], "pix": "4K"},
        )

        self.assertTrue(first.startswith("query:"))
        self.assertEqual(first, second)
        self.assertNotEqual(first, different_filters)

    def test_ensure_search_result_scope_schema_adds_search_key_columns_and_index(self):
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

        self.assertIn("SEARCH_KEY", columns)
        self.assertIn("SEARCH_META", columns)
        self.assertIn("ix_SEARCH_RESULT_INFO_SEARCH_KEY", indexes)

    def test_search_result_page_has_history_actions(self):
        search = (ROOT_DIR / "web/templates/search.html").read_text(encoding="utf-8")

        self.assertIn("重新搜索", search)
        self.assertIn("删除记录", search)
        self.assertIn("打开 TMDB", search)
        self.assertIn("rerun_search_result", search)
        self.assertIn("delete_search_history", search)

    def test_search_history_delete_api_is_registered(self):
        apiv1 = (ROOT_DIR / "web/apiv1.py").read_text(encoding="utf-8")
        action = (ROOT_DIR / "web/action.py").read_text(encoding="utf-8")

        self.assertIn("@search.route('/history/delete')", apiv1)
        self.assertIn("delete_search_history", action)

    def test_web_search_overwrites_previous_successful_results_by_search_key(self):
        search_torrents = (ROOT_DIR / "web/backend/search_torrents.py").read_text(encoding="utf-8")

        self.assertIn("build_search_result_key", search_torrents)
        self.assertIn("delete_search_torrents_by_search_key", search_torrents)
        self.assertIn("search_meta", search_torrents)

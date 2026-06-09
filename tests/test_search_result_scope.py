# -*- coding: utf-8 -*-

import sqlite3
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase

from app.search_result_scope import (
    build_search_history,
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
    def test_ensure_search_result_scope_schema_adds_missing_columns_and_indexes(self):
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
            self.assertIn("SEARCH_TIME", columns)
            self.assertIn("ix_SEARCH_RESULT_INFO_SEARCH_ID", indexes)
            self.assertIn("ix_SEARCH_RESULT_INFO_SEARCH_TIME", indexes)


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

    def test_search_page_lists_histories_when_no_search_id(self):
        search = (ROOT_DIR / "web/templates/search.html").read_text(encoding="utf-8")

        self.assertIn("SearchHistories", search)
        self.assertIn("History.search_id", search)
        self.assertIn("History.search_time", search)
        self.assertIn("搜索历史", search)
        self.assertNotIn("资源搜索历史", search)
        self.assertIn("navmenu('search?search_id=", search)
        self.assertNotIn("#{{ History.latest_id }}", search)
        self.assertIn("search-history-poster", search)
        self.assertNotIn("avatar avatar-lg", search)

    def test_search_history_navigation_copy_keeps_legacy_permission_name(self):
        navbar = (ROOT_DIR / "web/static/components/layout/navbar/index.js").read_text(encoding="utf-8")
        users = (ROOT_DIR / "web/templates/setting/users.html").read_text(encoding="utf-8")

        self.assertIn('name: "资源搜索"', navbar)
        self.assertIn('also: "搜索历史"', navbar)
        self.assertIn('value="资源搜索"', users)
        self.assertIn(">搜索历史</span>", users)

    def test_mdblist_settings_page_is_in_navigation(self):
        navbar = (ROOT_DIR / "web/static/components/layout/navbar/index.js").read_text(encoding="utf-8")
        main = (ROOT_DIR / "web/main.py").read_text(encoding="utf-8")
        template = (ROOT_DIR / "web/templates/setting/mdblist.html").read_text(encoding="utf-8")

        self.assertIn('name: "MDBList"', navbar)
        self.assertIn('page: "mdblist"', navbar)
        self.assertIn("@App.route('/mdblist'", main)
        self.assertIn("ratings.mdblist_api_key", template)

    def test_media_detail_surfaces_render_ratings_in_detail_not_cards(self):
        navigation = (ROOT_DIR / "web/templates/navigation.html").read_text(encoding="utf-8")
        mediainfo = (ROOT_DIR / "web/static/components/page/mediainfo/index.js").read_text(encoding="utf-8")
        recommendation_card = (ROOT_DIR / "web/static/components/card/recommendation/index.js").read_text(encoding="utf-8")
        normal_card = (ROOT_DIR / "web/static/components/card/normal/index.js").read_text(encoding="utf-8")
        stylesheet = (ROOT_DIR / "web/static/css/style.css").read_text(encoding="utf-8")

        self.assertIn('id="system_media_ratings"', navigation)
        self.assertIn("render_system_media_ratings(ret.ratings || [])", navigation)
        self.assertNotIn("system_media_vote", navigation)
        self.assertIn("_render_ratings()", mediainfo)
        self.assertIn("this.media_info.ratings", mediainfo)
        self.assertNotIn("recommendation-card-vote", recommendation_card)
        self.assertNotIn("recommendation-card-vote", stylesheet)
        self.assertNotIn("${this.vote}", normal_card)

    def test_media_detail_ratings_use_platform_logos(self):
        navigation = (ROOT_DIR / "web/templates/navigation.html").read_text(encoding="utf-8")
        mediainfo = (ROOT_DIR / "web/static/components/page/mediainfo/index.js").read_text(encoding="utf-8")
        rating_assets = ROOT_DIR / "web/static/img/ratings"

        self.assertIn("rating_logo_url(rating.source)", navigation)
        self.assertIn("rating_logo_url(rating.source)", mediainfo)
        self.assertIn("rating_link_url(rating)", navigation)
        self.assertIn("rating_link_url(rating)", mediainfo)
        self.assertIn("rating-platform-chip-link", navigation)
        self.assertIn("lit-media-info-rating-link", mediainfo)
        self.assertIn('target="_blank"', mediainfo)
        self.assertIn('rel="noopener noreferrer"', mediainfo)
        self.assertTrue((rating_assets / "rating-imdb.svg").exists())
        self.assertTrue((rating_assets / "rating-tmdb.svg").exists())
        self.assertTrue((rating_assets / "rating-rotten_tomatoes.svg").exists())
        self.assertTrue((rating_assets / "rating-mdblist.svg").exists())

    def test_poster_wall_cards_render_current_source_rating(self):
        template = (ROOT_DIR / "web/templates/discovery/recommend.html").read_text(encoding="utf-8")
        recommendation_card = (ROOT_DIR / "web/static/components/card/recommendation/index.js").read_text(encoding="utf-8")
        normal_card = (ROOT_DIR / "web/static/components/card/normal/index.js").read_text(encoding="utf-8")
        stylesheet = (ROOT_DIR / "web/static/css/style.css").read_text(encoding="utf-8")

        self.assertIn("poster_rating(item)", template)
        self.assertIn('card-rating-source="${posterRating.source}"', template)
        self.assertIn('card-rating-label="${posterRating.label}"', template)
        self.assertIn('card-rating-display="${posterRating.display}"', template)
        self.assertIn('Type === "TRAKT"', template)
        self.assertIn('return "trakt"', template)
        self.assertIn('return "tmdb"', template)
        self.assertIn("_render_rating_badge()", recommendation_card)
        self.assertIn("rating_logo_url(this.rating_source)", recommendation_card)
        self.assertIn("recommendation-card-rating", stylesheet)
        self.assertIn("_render_rating_badge()", normal_card)
        self.assertIn("rating_logo_url(this.rating_source)", normal_card)
        self.assertIn("normal-card-rating", stylesheet)

    def test_search_history_api_is_registered(self):
        apiv1 = (ROOT_DIR / "web/apiv1.py").read_text(encoding="utf-8")
        action = (ROOT_DIR / "web/action.py").read_text(encoding="utf-8")

        self.assertIn("@search.route('/history')", apiv1)
        self.assertIn("get_search_history", action)


class SearchResultHistoryTest(TestCase):
    def test_build_search_history_groups_scoped_results_by_search_time(self):
        items = [
            SimpleNamespace(
                ID=1, SEARCH_ID="search-a", TITLE="Arrival", YEAR="2016", TYPE="MOV",
                SITE="SiteA", POSTER="/arrival.jpg", IMAGE="/arrival-bg.jpg",
                SEARCH_TIME="2026-06-09 20:00:00"
            ),
            SimpleNamespace(
                ID=2, SEARCH_ID="search-a", TITLE="Arrival", YEAR="2016", TYPE="MOV",
                SITE="SiteB", POSTER="/arrival.jpg", IMAGE="/arrival-bg.jpg",
                SEARCH_TIME="2026-06-09 20:00:00"
            ),
            SimpleNamespace(
                ID=3, SEARCH_ID=None, TITLE="Legacy", YEAR="", TYPE="", SITE="SiteC",
                POSTER="", IMAGE=""
            ),
            SimpleNamespace(
                ID=4, SEARCH_ID="search-b", TITLE="Dune", YEAR="2021", TYPE="MOV",
                SITE="SiteA", POSTER="/dune.jpg", IMAGE="/dune-bg.jpg",
                SEARCH_TIME="2026-06-09 21:00:00"
            ),
            SimpleNamespace(
                ID=5, SEARCH_ID="search-b", TITLE="Dune Part Two", YEAR="2024", TYPE="MOV",
                SITE="SiteA", POSTER="/dune2.jpg", IMAGE="/dune2-bg.jpg",
                SEARCH_TIME="2026-06-09 21:00:00"
            ),
        ]

        history = build_search_history(items)

        self.assertEqual([item["search_id"] for item in history], ["search-b", "search-a"])
        self.assertEqual(history[0]["title"], "Dune Part Two (2024) 等 2 个媒体")
        self.assertEqual(history[0]["torrent_count"], 2)
        self.assertEqual(history[0]["media_count"], 2)
        self.assertEqual(history[0]["site_count"], 1)
        self.assertEqual(history[0]["latest_id"], 5)
        self.assertEqual(history[0]["search_time"], "2026-06-09 21:00:00")
        self.assertEqual(history[0]["poster"], "/dune2.jpg")
        self.assertEqual(history[1]["title"], "Arrival (2016)")
        self.assertEqual(history[1]["torrent_count"], 2)
        self.assertEqual(history[1]["site_count"], 2)
        self.assertEqual(history[1]["search_time"], "2026-06-09 20:00:00")

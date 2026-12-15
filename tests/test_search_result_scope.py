# -*- coding: utf-8 -*-

import sqlite3
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase

from app.search_audio import get_search_audio_tags
from app.search_result_scope import (
    build_search_meta,
    build_search_history,
    ensure_search_result_scope_schema,
    finish_search_task,
    get_search_task,
    is_search_history_marker,
    new_search_id,
    search_result_matches,
    start_search_task,
)
from app import search_result_scope


ROOT_DIR = Path(__file__).resolve().parents[1]


class SearchAudioTagsTest(TestCase):
    def test_distinguishes_spatial_audio_formats_in_older_results(self):
        cases = {
            "Movie.UHD.TrueHD.7.1.Atmos.x265": ["TrueHD Atmos"],
            "Movie.2160p.DDP5.1.Atmos.HEVC": ["DD+ Atmos"],
            "Movie.2160p.DD+ 5.1 Atmos": ["DD+ Atmos"],
            "Movie.UHD.DTS-X.7.1": ["DTS:X"],
            "Movie.UHD.DTS:X7.1.x265": ["DTS:X"],
            "Movie.1080p.BluRay.DTS.x264-QA": ["DTS"],
            "Movie.2160p.DTS_x265": ["DTS"],
            "Movie.2160p.DTS.X266": ["DTS"],
            "Movie.BluRay.DTS-HD.MA.5.1": ["DTS-HD MA"],
            "Movie.2160p.TrueHD.7.1": ["TrueHD"],
            "Movie.2160p.Atmos": ["Atmos（编码未标注）"],
        }
        for release, tags in cases.items():
            with self.subTest(release=release):
                self.assertEqual(get_search_audio_tags(release), tags)

    def test_atmos_is_assigned_to_the_advertised_track(self):
        self.assertEqual(get_search_audio_tags("Movie.TrueHD.7.1.DDP.5.1.Atmos"), ["DD+ Atmos", "TrueHD"])
        self.assertEqual(get_search_audio_tags("Movie.TrueHD.7.1.Atmos.DDP.5.1"), ["TrueHD Atmos", "DD+"])

    def test_uses_parsed_audio_when_title_lacks_format(self):
        self.assertEqual(get_search_audio_tags("Movie.2160p", "E-AC-3 Atmos"), ["DD+ Atmos"])
        self.assertEqual(get_search_audio_tags("Movie.2160p"), ["未标注"])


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

    def test_async_search_reuses_requested_search_id(self):
        action = (ROOT_DIR / "web" / "action.py").read_text(encoding="utf-8")
        search_block = action.split("def __search(data):", 1)[1] \
            .split("def __run_async_search", 1)[0]

        self.assertIn('search_id = data.get("search_id") or new_search_id()', search_block)

    def test_search_keyword_api_accepts_search_id(self):
        apiv1 = (ROOT_DIR / "web" / "apiv1.py").read_text(encoding="utf-8")
        search_keyword_block = apiv1.split("@search.route('/keyword')", 1)[1] \
            .split("@search.route('/result')", 1)[0]

        self.assertIn("parser.add_argument('search_id'", search_keyword_block)

    def test_rss_subscription_searches_are_recorded_in_query_history(self):
        should_record_query_history = getattr(search_result_scope, "should_record_query_history", None)
        rss_search_type = SimpleNamespace(name="RSS", value="电影/电视剧订阅")
        wx_search_type = SimpleNamespace(name="WX", value="微信")
        web_search_type = SimpleNamespace(name="WEB", value="WEB")

        self.assertTrue(callable(should_record_query_history))
        self.assertTrue(should_record_query_history(rss_search_type, []))
        self.assertTrue(should_record_query_history(wx_search_type, [wx_search_type]))
        self.assertFalse(should_record_query_history(web_search_type, [wx_search_type]))

    def test_search_history_exposes_media_identity_keys_for_download_markers(self):
        histories = build_search_history([
            SimpleNamespace(
                SEARCH_ID="search-1",
                SEARCH_KEY="Arrival",
                SEARCH_META="{}",
                SEARCH_TIME="2026-06-29 12:00:00",
                ID=1,
                TITLE="Arrival",
                YEAR="2016",
                TYPE="MOV",
                TMDBID="101",
                POSTER="/arrival.jpg",
                IMAGE="",
                SITE="PTSite",
            )
        ])

        self.assertEqual(histories[0]["media_keys"], [
            {
                "title": "Arrival",
                "year": "2016",
                "type": "MOV",
                "tmdbid": "101",
            }
        ])

    def test_search_history_keeps_no_result_marker_without_counting_it_as_resource(self):
        marker = SimpleNamespace(
            SEARCH_ID="search-empty",
            SEARCH_KEY="query:missing",
            SEARCH_META='{"search_word": "Missing", "result_status": "no_result"}',
            SEARCH_TIME="2026-07-23 02:00:00",
            ID=21,
            TITLE="Missing",
            YEAR="2026",
            TYPE="MOV",
            TMDBID="999",
            POSTER="/missing.jpg",
            IMAGE="",
            SITE=None,
            TORRENT_NAME=None,
        )

        histories = build_search_history([marker])

        self.assertTrue(is_search_history_marker(marker))
        self.assertEqual(len(histories), 1)
        self.assertEqual(histories[0]["title"], "Missing (2026)")
        self.assertFalse(histories[0]["has_results"])
        self.assertEqual(histories[0]["result_status"], "no_result")
        self.assertEqual(histories[0]["torrent_count"], 0)
        self.assertEqual(histories[0]["media_count"], 0)
        self.assertEqual(histories[0]["site_count"], 0)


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


class SearchResultApiTest(TestCase):
    def test_async_search_endpoint_returns_submission_result(self):
        action = (ROOT_DIR / "web/action.py").read_text(encoding="utf-8")

        self.assertIn('"msg": "搜索任务已提交"', action)
        self.assertIn('"state": "submitted"', action)
        self.assertNotIn('"state": "running"', action)

    def test_mobile_search_keyword_endpoint_preserves_async_flag(self):
        apiv1 = (ROOT_DIR / "web/apiv1.py").read_text(encoding="utf-8")

        self.assertIn("parser.add_argument('async'", apiv1)
        self.assertIn('data.get("async")', (ROOT_DIR / "web/action.py").read_text(encoding="utf-8"))

    def test_mobile_search_result_endpoint_can_request_ordered_payload(self):
        apiv1 = (ROOT_DIR / "web/apiv1.py").read_text(encoding="utf-8")
        action = (ROOT_DIR / "web/action.py").read_text(encoding="utf-8")

        self.assertIn("parser.add_argument('ordered'", apiv1)
        self.assertIn('"result_order"', action)
        self.assertIn('"torrent_order"', action)

    def test_search_result_response_uses_search_meta_images_as_fallback(self):
        action = (ROOT_DIR / "web/action.py").read_text(encoding="utf-8")

        self.assertIn('item.POSTER or search_meta.get("poster"', action)
        self.assertIn('item.IMAGE or search_meta.get("backdrop"', action)

    def test_web_search_meta_records_display_images(self):
        search_torrents = (ROOT_DIR / "web/backend/search_torrents.py").read_text(encoding="utf-8")

        self.assertIn("build_search_meta", search_torrents)
        self.assertIn("_get_search_display_media_info", search_torrents)
        self.assertIn("media_info=display_media_info", search_torrents)

    def test_web_search_records_no_result_history(self):
        search_torrents = (ROOT_DIR / "web/backend/search_torrents.py").read_text(encoding="utf-8")
        action = (ROOT_DIR / "web/action.py").read_text(encoding="utf-8")

        self.assertIn('result_status = "success" if media_list else "no_result"', search_torrents)
        self.assertIn("insert_search_history_marker", search_torrents)
        self.assertIn("is_search_history_marker(item)", action)

    def test_download_action_uses_safe_current_username_for_api_requests(self):
        action = (ROOT_DIR / "web/action.py").read_text(encoding="utf-8")

        self.assertIn("def safe_current_username()", action)
        self.assertIn("media.user_name = safe_current_username()", action)
        self.assertNotIn("current_user.username", action)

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

    def test_build_search_history_uses_first_available_poster_in_search_group(self):
        items = [
            SimpleNamespace(
                ID=11, SEARCH_ID="search-supergirl", TITLE="Supergirl", YEAR="", TYPE="TV",
                SITE="SiteA", POSTER="", IMAGE="", SEARCH_TIME="2026-06-28 01:16:06"
            ),
            SimpleNamespace(
                ID=10, SEARCH_ID="search-supergirl", TITLE="Supergirl", YEAR="", TYPE="TV",
                SITE="SiteB", POSTER="/supergirl.jpg", IMAGE="/supergirl-bg.jpg",
                SEARCH_TIME="2026-06-28 01:16:06"
            ),
        ]

        history = build_search_history(items)

        self.assertEqual(history[0]["poster"], "/supergirl.jpg")
        self.assertEqual(history[0]["backdrop"], "/supergirl-bg.jpg")

    def test_build_search_history_uses_search_meta_poster_fallback(self):
        items = [
            SimpleNamespace(
                ID=12, SEARCH_ID="search-supergirl", SEARCH_KEY="query:supergirl",
                SEARCH_META='{"poster": "/meta-supergirl.jpg", "backdrop": "/meta-supergirl-bg.jpg"}',
                TITLE="Supergirl", YEAR="", TYPE="TV", SITE="SiteA", POSTER="", IMAGE="",
                SEARCH_TIME="2026-06-28 01:16:06"
            )
        ]

        history = build_search_history(items)

        self.assertEqual(history[0]["poster"], "/meta-supergirl.jpg")
        self.assertEqual(history[0]["backdrop"], "/meta-supergirl-bg.jpg")

    def test_build_search_meta_includes_display_images_from_media_info(self):
        media_info = SimpleNamespace(
            get_poster_image=lambda: "/supergirl.jpg",
            get_backdrop_image=lambda default=False, original=False: "/supergirl-bg.jpg",
        )

        search_meta = build_search_meta(
            search_word="Supergirl",
            filters={"site": ["SiteA"]},
            unident=True,
            tmdbid="",
            media_type="TV",
            search_key="query:supergirl",
            media_info=media_info,
        )

        self.assertEqual(search_meta["poster"], "/supergirl.jpg")
        self.assertEqual(search_meta["backdrop"], "/supergirl-bg.jpg")

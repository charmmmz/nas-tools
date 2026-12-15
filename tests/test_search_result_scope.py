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


class SearchResultTemplateTest(TestCase):
    def test_web_search_submission_does_not_build_result_navigation(self):
        navigation = (ROOT_DIR / "web/templates/navigation.html").read_text(encoding="utf-8")

        self.assertNotIn("function build_search_result_page", navigation)
        self.assertNotIn("encodeURIComponent(search_id || \"\")", navigation)

    def test_web_search_submission_reports_task_submission_without_polling(self):
        navigation = (ROOT_DIR / "web/templates/navigation.html").read_text(encoding="utf-8")
        search = (ROOT_DIR / "web/templates/search.html").read_text(encoding="utf-8")
        submission_feedback = navigation.split(
            "function show_search_submitted(title, search_id)", 1
        )[1].split("function media_search", 1)[0]

        self.assertIn("function show_search_submitted(title, search_id)", navigation)
        self.assertIn("搜索任务已提交", navigation)
        self.assertIn('id="search-submitted-toast"', navigation)
        self.assertIn('NastoolUI.getComponent("Toast", "#search-submitted-toast"', submission_feedback)
        self.assertNotIn("show_success_modal(", submission_feedback)
        self.assertIn("show_search_submitted(ret.name || title, ret.search_id)", navigation)
        self.assertIn("show_search_submitted(keyword, ret.search_id)", search)
        self.assertNotIn("正在提交搜索", navigation)
        self.assertNotIn("正在提交重新搜索", search)
        self.assertNotIn("show_refresh_process(\"正在提交搜索", navigation)
        self.assertNotIn("show_refresh_process(`正在提交搜索", navigation)
        self.assertNotIn("show_refresh_process(\"正在提交重新搜索", search)
        self.assertNotIn("function wait_search_result", navigation)
        self.assertNotIn("wait_search_result(ret.search_id", navigation + search)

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

    def test_web_search_records_and_labels_no_result_history(self):
        search_torrents = (ROOT_DIR / "web/backend/search_torrents.py").read_text(encoding="utf-8")
        action = (ROOT_DIR / "web/action.py").read_text(encoding="utf-8")
        search = (ROOT_DIR / "web/templates/search.html").read_text(encoding="utf-8")

        self.assertIn('result_status = "success" if media_list else "no_result"', search_torrents)
        self.assertIn("insert_search_history_marker", search_torrents)
        self.assertIn("is_search_history_marker(item)", action)
        self.assertIn("History.has_results", search)
        self.assertIn("未搜索到资源", search)

    def test_download_modal_posts_search_id(self):
        navigation = (ROOT_DIR / "web/templates/navigation.html").read_text(encoding="utf-8")
        search = (ROOT_DIR / "web/templates/search.html").read_text(encoding="utf-8")

        self.assertIn('id="search_download_search_id"', navigation)
        self.assertIn('"search_id": search_id', navigation)
        self.assertIn("torrent.search_id", search)

    def test_download_action_uses_safe_current_username_for_api_requests(self):
        action = (ROOT_DIR / "web/action.py").read_text(encoding="utf-8")

        self.assertIn("def safe_current_username()", action)
        self.assertIn("media.user_name = safe_current_username()", action)
        self.assertNotIn("current_user.username", action)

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

    def test_search_result_typography_has_scoped_visual_hierarchy(self):
        search = (ROOT_DIR / "web/templates/search.html").read_text(
            encoding="utf-8"
        )

        self.assertIn('class="page-body search-results-page"', search)
        self.assertIn('class="search-result-title mb-0"', search)
        self.assertIn(
            'class="accordion-header search-result-group-heading"',
            search
        )
        self.assertIn("search-result-group-button", search)
        self.assertIn("search_results_torrent search-result-torrent", search)
        self.assertIn('class="search-result-torrent-title"', search)
        self.assertIn('class="search-result-badges"', search)
        self.assertIn("-apple-system, BlinkMacSystemFont", search)
        self.assertIn(".search-page-header .page-title", search)
        self.assertIn("letter-spacing: 0;", search)
        group_style = search.split(
            ".search-result-group-button {", 1
        )[1].split("}", 1)[0]
        self.assertIn("font-size: 0.8125rem;", group_style)
        self.assertIn("font-weight: 500;", group_style)
        self.assertIn("line-height: 1.25rem;", group_style)
        self.assertIn(
            "accordion-button search-result-group-button px-2 py-1",
            search
        )
        self.assertNotIn('<h2 class="accordion-header">', search)

    def test_search_result_accordions_keep_the_viewport_stable_and_scope_each_season(self):
        search = (ROOT_DIR / "web/templates/search.html").read_text(
            encoding="utf-8"
        )
        stylesheet = (ROOT_DIR / "web/static/css/style.css").read_text(
            encoding="utf-8"
        )

        self.assertIn("scrollbar-gutter: stable;", stylesheet)
        self.assertIn(
            'id="search_results_accordion_{{ Item.key }}_'
            "{{ SE_key.replace(' ', '') }}\"",
            search,
        )
        self.assertIn(
            'data-bs-parent="#search_results_accordion_{{ Item.key }}_'
            "{{ SE_key.replace(' ', '') }}\"",
            search,
        )
        self.assertNotIn(
            'id="search_results_accordion_{{ Item.key }}"',
            search,
        )
        self.assertNotIn(
            'data-bs-parent="#search_results_accordion_{{ Item.key }}"',
            search,
        )
        self.assertIn(
            'aria-expanded="{{ \'true\' if loop.first else \'false\' }}"',
            search,
        )

    def test_search_history_navigation_copy_keeps_legacy_permission_name(self):
        navbar = (ROOT_DIR / "web/static/components/layout/navbar/index.js").read_text(encoding="utf-8")
        searchbar = (ROOT_DIR / "web/static/components/layout/searchbar/index.js").read_text(encoding="utf-8")
        users = (ROOT_DIR / "web/templates/setting/users.html").read_text(encoding="utf-8")

        self.assertIn('name: "资源搜索"', navbar)
        self.assertIn('this.layout_userpris.includes("资源搜索")', searchbar)
        self.assertIn('history_link("查看搜索历史", "search")', searchbar)
        self.assertIn('ajax_post("get_search_history", {page: 1, page_size: 5}', searchbar)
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
        stylesheet = (ROOT_DIR / "web/static/css/style.css").read_text(encoding="utf-8")
        rating_assets = ROOT_DIR / "web/static/img/ratings"

        self.assertIn("rating_logo_url(rating.source)", navigation)
        self.assertIn("rating_logo_url(rating.source)", mediainfo)
        self.assertIn("rating_link_url(rating)", navigation)
        self.assertIn("rating_link_url(rating)", mediainfo)
        self.assertIn("rating-platform-chip-link", navigation)
        self.assertIn("rating-platform-chip-value", navigation)
        self.assertIn(".rating-platform-chip-value", stylesheet)
        self.assertIn("lit-media-info-rating-link", mediainfo)
        self.assertIn("lit-media-info-rating-value", mediainfo)
        self.assertIn('target="_blank"', mediainfo)
        self.assertIn('rel="noopener noreferrer"', mediainfo)
        self.assertTrue((rating_assets / "rating-imdb.svg").exists())
        self.assertTrue((rating_assets / "rating-tmdb.svg").exists())
        self.assertTrue((rating_assets / "rating-rotten_tomatoes.svg").exists())
        self.assertTrue((rating_assets / "rating-mdblist.svg").exists())

    def test_subscription_calendar_uses_compact_release_and_rating_meta(self):
        template = (ROOT_DIR / "web/templates/rss/rss_calendar.html").read_text(encoding="utf-8")
        stylesheet = (ROOT_DIR / "web/static/css/style.css").read_text(encoding="utf-8")

        self.assertIn("calendar_rating_display", template)
        self.assertIn("calendar_event_meta", template)
        self.assertIn("media-calendar-meta", template)
        self.assertIn(".media_calendar_item_info", stylesheet)
        self.assertIn("min-width: 0", stylesheet)
        self.assertIn(".media-calendar-meta", stylesheet)
        self.assertIn(".fc-daygrid-event .fc-event-main", stylesheet)
        self.assertIn(".fc-daygrid-event .card.card-link", stylesheet)
        self.assertNotIn("' 评分: '", template)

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

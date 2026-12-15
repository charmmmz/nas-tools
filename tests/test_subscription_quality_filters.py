# -*- coding: utf-8 -*-

import sqlite3
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase

from app import filter as filter_module

ROOT_DIR = Path(__file__).resolve().parents[1]


class SubscriptionQualityFilterTest(TestCase):
    def setUp(self):
        filter_class = filter_module.Filter.__closure__[0].cell_contents
        self.filter = object.__new__(filter_class)
        self.filter.check_rules = lambda meta_info, rulegroup=None: (True, 0, "不过滤")

    def test_episode_range_excludes_mixed_packs_and_other_episodes(self):
        for episodes, expected in (([1],False), ([2],True), ([2, 3],True), ([3, 4],False), ([],False)):
            meta_info = self._meta(edition="WEB-DL", audio="DDP 5.1")
            meta_info.get_episode_list = lambda: episodes
            matched, _, _ = self.filter.check_torrent_filter(
                meta_info=meta_info, filter_args={"episode_bounds": (2, 3), "rule": -1})
            self.assertEqual(matched, expected, episodes)

    def test_video_quality_filter_accepts_any_selected_value(self):
        meta_info = self._meta(edition="WEB-DL DOVI", audio="DDP 5.1")

        matched, _, _ = self.filter.check_torrent_filter(
            meta_info=meta_info,
            filter_args={"restype": ["REMUX", "DOLBY"], "rule": -1}
        )

        self.assertTrue(matched)

    def test_video_quality_filter_rejects_when_no_selected_value_matches(self):
        meta_info = self._meta(edition="WEB-DL HDR", audio="DDP 5.1")

        matched, _, message = self.filter.check_torrent_filter(
            meta_info=meta_info,
            filter_args={"restype": ["REMUX", "DOLBY"], "rule": -1}
        )

        self.assertFalse(matched)
        self.assertIn("不符合视频质量 REMUX, DOLBY 要求", message)

    def test_audio_quality_filter_accepts_any_selected_value(self):
        meta_info = self._meta(edition="WEB-DL", audio="Atmos TrueHD 7.1")

        matched, _, _ = self.filter.check_torrent_filter(
            meta_info=meta_info,
            filter_args={"audio": ["DTS", "Atmos"], "rule": -1}
        )

        self.assertTrue(matched)

    def test_audio_quality_filter_rejects_when_no_selected_value_matches(self):
        meta_info = self._meta(edition="WEB-DL", audio="DDP 5.1")

        matched, _, message = self.filter.check_torrent_filter(
            meta_info=meta_info,
            filter_args={"audio": ["Atmos", "TrueHD"], "rule": -1}
        )

        self.assertFalse(matched)
        self.assertIn("不符合音频质量 Atmos, TrueHD 要求", message)

    def test_video_and_audio_quality_filters_must_both_match(self):
        meta_info = self._meta(edition="WEB-DL DOVI", audio="DDP 5.1")

        matched, _, message = self.filter.check_torrent_filter(
            meta_info=meta_info,
            filter_args={"restype": ["DOLBY"], "audio": ["Atmos"], "rule": -1}
        )

        self.assertFalse(matched)
        self.assertIn("不符合音频质量 Atmos 要求", message)

    @staticmethod
    def _meta(edition, audio):
        return SimpleNamespace(
            org_string="Example.Movie.2026.2160p",
            subtitle=None,
            resource_pix="2160p",
            resource_team=None,
            audio_encode=audio,
            size=0,
            get_edtion_string=lambda: edition,
            get_episode_list=lambda: [],
            get_volume_factor_string=lambda: "",
        )


class SubscriptionFilterSchemaTest(TestCase):
    def test_ensure_subscription_filter_schema_adds_filter_audio_columns(self):
        from app.subscription_filter_schema import ensure_subscription_filter_schema

        with tempfile.NamedTemporaryFile(suffix=".db") as db_file:
            with sqlite3.connect(db_file.name) as conn:
                conn.execute("CREATE TABLE RSS_MOVIES (ID INTEGER PRIMARY KEY, FILTER_RESTYPE TEXT)")
                conn.execute("CREATE TABLE RSS_TVS (ID INTEGER PRIMARY KEY, FILTER_RESTYPE TEXT)")
                conn.commit()

            ensure_subscription_filter_schema(db_file.name)

            with sqlite3.connect(db_file.name) as conn:
                movie_columns = {
                    row[1]
                    for row in conn.execute("PRAGMA table_info('RSS_MOVIES')")
                }
                tv_columns = {
                    row[1]
                    for row in conn.execute("PRAGMA table_info('RSS_TVS')")
                }

        self.assertIn("FILTER_AUDIO", movie_columns)
        self.assertIn("FILTER_AUDIO", tv_columns)


class SubscriptionFilterPersistenceSourceTest(TestCase):
    def test_subscription_audio_filter_is_plumbed_through_backend_sources(self):
        web_action = (ROOT_DIR / "web/action.py").read_text(encoding="utf-8")
        subscribe = (ROOT_DIR / "app/subscribe.py").read_text(encoding="utf-8")
        db_helper = (ROOT_DIR / "app/helper/db_helper.py").read_text(encoding="utf-8")
        apiv1 = (ROOT_DIR / "web/apiv1.py").read_text(encoding="utf-8")
        rss = (ROOT_DIR / "app/rss.py").read_text(encoding="utf-8")
        rsschecker = (ROOT_DIR / "app/rsschecker.py").read_text(encoding="utf-8")

        self.assertIn('filter_audio = data.get("filter_audio")', web_action)
        self.assertIn("filter_audio=filter_audio", web_action)
        self.assertIn("filter_audio=None", subscribe)
        self.assertIn('"filter_audio": filter_audio', subscribe)
        self.assertIn("FILTER_AUDIO=serialize_filter_values(filter_audio)", db_helper)
        self.assertIn("filter_audio = rss_movie.FILTER_AUDIO", subscribe)
        self.assertIn("filter_audio = rss_tv.FILTER_AUDIO", subscribe)
        self.assertIn('parser.add_argument(\'filter_audio\'', apiv1)
        self.assertIn('"audio": match_rss_info.get(\'filter_audio\')', rss)
        self.assertIn('"audio": data.get("audio")', web_action)
        self.assertIn('filter_audio=taskinfo.get("filter_args", {}).get("audio")', rsschecker)


class SubscriptionFilterTemplateSourceTest(TestCase):
    def test_subscription_modal_uses_multi_select_video_and_audio_quality(self):
        navigation = (ROOT_DIR / "web/templates/navigation.html").read_text(encoding="utf-8")
        user_rss = (ROOT_DIR / "web/templates/rss/user_rss.html").read_text(encoding="utf-8")
        main = (ROOT_DIR / "web/main.py").read_text(encoding="utf-8")

        self.assertIn('AudioDict = ModuleConf.TORRENT_SEARCH_PARAMS.get("audio")', main)
        self.assertIn("AudioDict=AudioDict", main)
        self.assertIn('name="rss_restype"', navigation)
        self.assertIn('name="rss_audio"', navigation)
        self.assertIn('select_GetSelectedVAL("rss_restype")', navigation)
        self.assertIn('select_GetSelectedVAL("rss_audio")', navigation)
        self.assertIn("select_SelectPart(rss_setting.filter_restype, 'rss_restype')", navigation)
        self.assertIn("select_SelectPart(rss_setting.filter_audio, 'rss_audio')", navigation)
        self.assertIn("select_SelectPart(ret.detail.filter_restype, 'rss_restype')", navigation)
        self.assertIn("select_SelectPart(ret.detail.filter_audio, 'rss_audio')", navigation)
        self.assertIn('name="userrss_rss_restype"', user_rss)
        self.assertIn('name="userrss_rss_audio"', user_rss)
        self.assertIn("select_GetSelectedVAL('userrss_rss_restype')", user_rss)
        self.assertIn("select_GetSelectedVAL('userrss_rss_audio')", user_rss)
        self.assertIn("select_SelectPart(detail.filter_args.audio, 'userrss_rss_audio')", user_rss)

    def test_subscription_cards_show_video_and_audio_quality_badges(self):
        movie_template = (ROOT_DIR / "web/templates/rss/movie_rss.html").read_text(encoding="utf-8")
        tv_template = (ROOT_DIR / "web/templates/rss/tv_rss.html").read_text(encoding="utf-8")

        for template in (movie_template, tv_template):
            self.assertIn("Attr.filter_audio", template)
            self.assertIn('title="视频质量"', template)
            self.assertIn('title="音频质量"', template)
            self.assertIn("{% for Audio in Attr.filter_audio %}", template)

# -*- coding: utf-8 -*-

from pathlib import Path
from unittest import TestCase


class LibrarySubtitleUiTest(TestCase):
    def test_library_subtitle_page_contains_list_and_assrt_download_flow(self):
        template = Path("web/templates/library/subtitles.html").read_text(encoding="utf-8")

        self.assertIn('id="library_subtitle_items"', template)
        self.assertIn('ajax_post("list_library_subtitles"', template)
        self.assertIn('ajax_post("download_subtitle"', template)
        self.assertIn('id="modal-library-assrt-subtitles"', template)
        self.assertIn("download_library_assrt_subtitle", template)

    def test_existing_subtitle_badges_render_compact_source_language_extension(self):
        template = Path("web/templates/library/subtitles.html").read_text(encoding="utf-8")

        self.assertIn("library_subtitle_badge_label", template)
        self.assertIn('assrt: "Assrt"', template)
        self.assertIn('join(".")', template)
        self.assertNotIn("来源:", template)

    def test_library_subtitle_page_has_route_and_navigation_entry(self):
        main = Path("web/main.py").read_text(encoding="utf-8")
        navbar = Path("web/static/components/layout/navbar/index.js").read_text(encoding="utf-8")

        self.assertIn("@App.route('/library_subtitles'", main)
        self.assertIn('name: "字幕下载"', navbar)
        self.assertIn('page: "library_subtitles"', navbar)
        self.assertLess(navbar.index('name: "下载管理"'), navbar.index('name: "字幕下载"'))
        self.assertLess(navbar.index('name: "字幕下载"'), navbar.index('name: "媒体整理"'))

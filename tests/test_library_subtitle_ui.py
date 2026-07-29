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
        self.assertIn(
            'NastoolUI.showModal("#modal-library-assrt-subtitles")',
            template
        )
        self.assertIn(
            'NastoolUI.hideModal("#modal-library-assrt-subtitles")',
            template
        )
        self.assertIn("spinner-border-sm", template)

    def test_library_subtitle_page_can_sort_movies_by_date_created(self):
        template = Path("web/templates/library/subtitles.html").read_text(encoding="utf-8")
        api = Path("web/apiv1.py").read_text(encoding="utf-8")

        self.assertIn('id="library_subtitle_sort"', template)
        self.assertIn('<option value="title">按标题排序</option>', template)
        self.assertIn(
            '<option value="date_created" selected>按入库时间（最新优先）</option>',
            template
        )
        self.assertIn('sort_by: $("#library_subtitle_sort").val()', template)
        self.assertIn("library_subtitle_date_created_text(item.date_created)", template)
        self.assertIn("入库 ${library_subtitle_escape(dateCreated)}", template)
        self.assertIn("parser.add_argument('sort_by'", api)

    def test_existing_subtitle_badges_render_compact_source_language_extension(self):
        template = Path("web/templates/library/subtitles.html").read_text(encoding="utf-8")

        self.assertIn("library_subtitle_badge_label", template)
        self.assertIn('assrt: "Assrt"', template)
        self.assertIn('join(".")', template)
        self.assertNotIn("来源:", template)

    def test_library_subtitle_page_uses_responsive_resource_rows(self):
        template = Path("web/templates/library/subtitles.html").read_text(encoding="utf-8")

        self.assertIn('class="card library-subtitle-toolbar mb-3"', template)
        self.assertIn('class="library-subtitle-list-head"', template)
        self.assertIn('class="library-subtitle-row"', template)
        self.assertIn("build_library_subtitle_loading", template)
        self.assertIn('id="library_subtitle_prev"', template)
        self.assertIn('id="library_subtitle_next"', template)
        self.assertIn("update_library_subtitle_pagination", template)
        self.assertNotIn('class="table table-vcenter card-table"', template)
        self.assertNotIn("library-subtitle-eyebrow", template)
        self.assertNotIn("item.library || item.server", template)

    def test_library_subtitle_page_has_route_and_navigation_entry(self):
        main = Path("web/main.py").read_text(encoding="utf-8")
        navbar = Path("web/static/components/layout/navbar/index.js").read_text(encoding="utf-8")

        self.assertIn("@App.route('/library_subtitles'", main)
        self.assertIn('name: "字幕下载"', navbar)
        self.assertIn('page: "library_subtitles"', navbar)
        self.assertLess(navbar.index('name: "下载管理"'), navbar.index('name: "字幕下载"'))
        self.assertLess(navbar.index('name: "字幕下载"'), navbar.index('name: "媒体整理"'))

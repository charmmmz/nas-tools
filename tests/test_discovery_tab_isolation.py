# -*- coding: utf-8 -*-

from pathlib import Path
from unittest import TestCase


ROOT_DIR = Path(__file__).resolve().parents[1]


class DiscoveryTabIsolationUITest(TestCase):
    def test_explore_menu_keeps_up_next_and_ranking_as_separate_entries(self):
        navbar = (ROOT_DIR / "web/static/components/layout/navbar/index.js").read_text(encoding="utf-8")

        self.assertIn('name: "Up Next"', navbar)
        self.assertIn('page: "ranking?tab=upnext"', navbar)
        self.assertIn('name: "榜单推荐"', navbar)
        self.assertIn('page: "ranking?tab=ranking"', navbar)

    def test_discovery_component_does_not_render_cross_navigation_tabs(self):
        component = (ROOT_DIR / "web/static/components/page/discovery/index.js").read_text(encoding="utf-8")

        self.assertNotIn('role="tablist"', component)
        self.assertNotIn("up-next-tabs", component)
        self.assertNotIn("up-next-tab", component)
        self.assertIn("_render_up_next_filters()", component)
        self.assertIn(
            'this._active_tab === "upnext" ? this._render_up_next_filters() : nothing',
            component
        )

    def test_up_next_card_uses_shared_rating_badge_style(self):
        component = (ROOT_DIR / "web/static/components/page/discovery/index.js").read_text(encoding="utf-8")
        stylesheet = (ROOT_DIR / "web/static/css/style.css").read_text(encoding="utf-8")

        self.assertIn("_render_up_next_rating_badge(item)", component)
        self.assertIn("recommendation-card-rating", component)
        self.assertIn("rating_logo_url(rating.source)", component)
        self.assertNotIn("_days_until_text", component)
        self.assertNotIn("_rating_text", component)
        self.assertNotIn("daysText", component)
        self.assertIn(".up-next-poster > img", stylesheet)
        self.assertNotIn(".up-next-poster img {", stylesheet)
        self.assertIn(".up-next-card .recommendation-card-rating .rating-platform-logo", stylesheet)
        self.assertIn("min-height: 0", stylesheet)

    def test_up_next_toolbar_only_exposes_region_filter(self):
        component = (ROOT_DIR / "web/static/components/page/discovery/index.js").read_text(encoding="utf-8")

        self.assertIn("_up_next_regions", component)
        self.assertIn("_change_up_next_region", component)
        self.assertNotIn("_up_next_day_options", component)
        self.assertNotIn("_change_up_next_days", component)
        self.assertNotIn("${days}天", component)

    def test_up_next_loads_more_by_extending_internal_day_window(self):
        component = (ROOT_DIR / "web/static/components/page/discovery/index.js").read_text(encoding="utf-8")

        self.assertIn("_up_next_day_steps = [45, 60, 90]", component)
        self.assertIn("days: this._up_next_window_days", component)
        self.assertIn("_load_more_up_next()", component)
        self.assertIn("IntersectionObserver", component)
        self.assertIn("data-up-next-sentinel", component)
        self.assertIn("_up_next_loading_more", component)

# -*- coding: utf-8 -*-

from pathlib import Path
from unittest import TestCase


ROOT_DIR = Path(__file__).resolve().parents[1]


class IOSQueryTabSourceTest(TestCase):
    def test_search_tab_supports_commands_and_history(self):
        app_root = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/AppRootView.swift"
        ).read_text(encoding="utf-8")
        search_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Search/SearchView.swift"
        ).read_text(encoding="utf-8")

        self.assertIn('case .search: "搜索"', app_root)
        self.assertIn('case .search: "magnifyingglass"', app_root)
        self.assertIn('KeyboardShortcut("k", modifiers: .command)', app_root)
        self.assertIn('SectionHeading(title: "搜索"', search_view)
        self.assertIn('store.query = ">"', search_view)
        self.assertIn("navigate(destination)", search_view)
        self.assertIn("store.showHistory()", search_view)
        self.assertIn('Image(systemName: "clock.arrow.circlepath")', search_view)
        self.assertIn('return "暂无搜索记录"', search_view)

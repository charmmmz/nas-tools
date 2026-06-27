# -*- coding: utf-8 -*-

from pathlib import Path
from unittest import TestCase


ROOT_DIR = Path(__file__).resolve().parents[1]


class IOSQueryTabSourceTest(TestCase):
    def test_search_tab_is_named_query(self):
        app_root = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/AppRootView.swift"
        ).read_text(encoding="utf-8")
        search_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Search/SearchView.swift"
        ).read_text(encoding="utf-8")

        self.assertIn('case .search:\n            "Query"', app_root)
        self.assertIn(".navigationTitle(\"Query\")", search_view)
        self.assertIn('Label("Query History", systemImage: "clock.arrow.circlepath")', search_view)
        self.assertIn('Section("Query History")', search_view)
        self.assertIn('return "No Query History"', search_view)

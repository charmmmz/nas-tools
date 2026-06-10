# -*- coding: utf-8 -*-

from pathlib import Path
from unittest import TestCase


ROOT_DIR = Path(__file__).resolve().parents[1]


class IOSHomeViewSourceTest(TestCase):
    def test_detail_rating_badges_use_system_links(self):
        home_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift"
        ).read_text(encoding="utf-8")

        self.assertIn("Link(destination: url)", home_view)
        self.assertIn(".contentShape(Capsule())", home_view)
        self.assertNotIn("openURL(url)", home_view)

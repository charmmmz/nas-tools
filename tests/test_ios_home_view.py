# -*- coding: utf-8 -*-

from pathlib import Path
from unittest import TestCase


ROOT_DIR = Path(__file__).resolve().parents[1]


class IOSHomeViewSourceTest(TestCase):
    def test_detail_rating_badges_open_urls_explicitly(self):
        home_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift"
        ).read_text(encoding="utf-8")

        self.assertIn("UIApplication.shared.open(url, options: [:])", home_view)
        self.assertIn("[HomeDetailRating] tap", home_view)
        self.assertIn(".contentShape(Capsule())", home_view)
        self.assertIn(".accessibilityAddTraits(.isButton)", home_view)
        self.assertNotIn("Link(destination: url)", home_view)
        self.assertNotIn("openURL(url)", home_view)

    def test_detail_rating_badges_do_not_use_horizontal_scroll(self):
        home_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift"
        ).read_text(encoding="utf-8")

        self.assertIn("HomeRatingFlowLayout", home_view)
        self.assertNotIn("ScrollView(.horizontal, showsIndicators: false)", home_view)

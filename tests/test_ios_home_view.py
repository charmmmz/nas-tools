# -*- coding: utf-8 -*-

from pathlib import Path
from unittest import TestCase


ROOT_DIR = Path(__file__).resolve().parents[1]


class IOSHomeViewSourceTest(TestCase):
    def test_featured_hero_opens_emby_item_url(self):
        home_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift"
        ).read_text(encoding="utf-8")

        self.assertIn("movie.mediaServerURL", home_view)
        self.assertIn('"Emby",', home_view)
        self.assertIn('systemImage: "play.rectangle.fill"', home_view)
        self.assertIn("onOpenMediaServer", home_view)

    def test_featured_hero_adds_movie_to_continue_watching(self):
        home_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift"
        ).read_text(encoding="utf-8")
        api_client = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/API/NastoolAPIClient.swift"
        ).read_text(encoding="utf-8")

        self.assertIn("onAddToContinue", home_view)
        self.assertIn('"plus"', home_view)
        self.assertIn('"checkmark"', home_view)
        self.assertIn("HStack(spacing: 0)", home_view)
        self.assertIn(".frame(width: 1, height: 20)", home_view)
        self.assertIn(
            'path: "/api/v1/mobile/home/featured/continue"',
            api_client
        )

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

    def test_detail_rating_badges_wait_for_lazy_detail(self):
        home_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift"
        ).read_text(encoding="utf-8")

        self.assertIn("isLoadingDetail, hydratedItem == nil", home_view)
        self.assertIn("HomeDetailRating.badges(for: hydratedItem)", home_view)

    def test_detail_rating_badges_use_hydrated_detail_only(self):
        home_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift"
        ).read_text(encoding="utf-8")

        self.assertIn("guard let hydratedItem else", home_view)
        self.assertIn("HomeDetailRating.badges(for: hydratedItem)", home_view)
        self.assertIn("Ratings unavailable", home_view)
        self.assertIn("No ratings available", home_view)
        self.assertIn("@MainActor\n    private func loadMediaDetailIfNeeded()", home_view)
        self.assertIn("loadMediaDetailIfNeeded()", home_view)
        self.assertIn("[HomeDetail] appear", home_view)
        self.assertIn("[HomeDetail] detail load start", home_view)

    def test_detail_view_uses_in_memory_detail_cache(self):
        home_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift"
        ).read_text(encoding="utf-8")

        self.assertIn("@State private var detailCache = HomeMediaDetailCache()", home_view)
        self.assertIn("detailCache: $detailCache", home_view)
        self.assertIn("detailCache.detail(for: cacheKey)", home_view)
        self.assertIn("detailCache.store(detail, for: cacheKey)", home_view)

# -*- coding: utf-8 -*-

from pathlib import Path
from unittest import TestCase


ROOT_DIR = Path(__file__).resolve().parents[1]


class IOSHomeViewSourceTest(TestCase):
    def test_featured_hero_opens_configured_media_server(self):
        home_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift"
        ).read_text(encoding="utf-8")

        self.assertIn("movie.mediaServerURL", home_view)
        self.assertIn('MediaServerBrandLabel(mediaServer: movie.mediaServer)', home_view)
        self.assertIn('("Emby", "emby-logo")', home_view)
        self.assertIn('("Jellyfin", "jellyfin-logo")', home_view)
        self.assertIn("onOpenMediaServer", home_view)

    def test_featured_hero_uses_authenticated_image_loader(self):
        home_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift"
        ).read_text(encoding="utf-8")

        self.assertIn("imageAPI: authenticatedImageAPI", home_view)
        self.assertIn(
            """HomeAuthenticatedRemoteImage(
                path: movie.backdropPath ?? movie.posterPath""",
            home_view,
        )

    def test_authenticated_image_is_constrained_to_parent_geometry(self):
        home_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift"
        ).read_text(encoding="utf-8")

        loader = home_view.split(
            "private struct HomeAuthenticatedRemoteImage: View",
            1,
        )[1].split(
            "private struct HomeRegionOption",
            1,
        )[0]

        self.assertIn("GeometryReader { proxy in", loader)
        self.assertIn("width: proxy.size.width", loader)
        self.assertIn("height: proxy.size.height", loader)
        self.assertIn(".clipped()", loader)

    def test_for_you_teaser_remains_visible_and_can_retry(self):
        home_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift"
        ).read_text(encoding="utf-8")

        self.assertIn("errorMessage: forYouStore.errorMessage", home_view)
        self.assertIn("await forYouStore.reload()", home_view)
        self.assertIn('Text("点击重试")', home_view)
        self.assertNotIn(
            "if !forYouStore.cards.isEmpty || forYouStore.isLoading",
            home_view,
        )

    def test_for_you_draw_uses_preferences_and_three_hidden_cards(self):
        home_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift"
        ).read_text(encoding="utf-8")
        deck = home_view.split(
            "private struct ForYouDeckView: View",
            1,
        )[1].split(
            "private struct ForYouDeckBackground",
            1,
        )[0]

        self.assertIn('Text("先说说今晚想看什么")', deck)
        self.assertIn('Label("洗牌，给我三张"', deck)
        self.assertIn('Text("从三张里选一张")', deck)
        self.assertIn('mediaServer: card.item.mediaServer', deck)
        self.assertIn('title: "今晚就看它"', deck)
        self.assertIn("ForYouDrawBuilder.draw(", deck)
        self.assertNotIn("moveToNext", deck)
        self.assertNotIn('Label("详情"', deck)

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
        self.assertIn('if movie.mediaServer == "emby"', home_view)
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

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
            "struct HomeAuthenticatedRemoteImage: View",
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

        self.assertIn('forYouStore.errorMessage != nil && forYouStore.cards.isEmpty ? "重新加载馆内推荐"', home_view)
        self.assertIn("await forYouStore.reload()", home_view)
        self.assertIn('.disabled(forYouStore.isLoading)', home_view)
        self.assertIn('isShowingForYouDeck = true', home_view)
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

        badge = home_view.split("struct HomeDetailRatingBadgeView: View", 1)[1].split(
            "struct HomeRatingFlowLayout", 1
        )[0]
        self.assertIn("UIApplication.shared.open(url, options: [:])", badge)
        self.assertIn("[HomeDetailRating] tap", badge)
        self.assertIn(".contentShape(Capsule())", badge)
        self.assertIn(".accessibilityAddTraits(.isButton)", badge)
        self.assertNotIn("Link(destination: url)", badge)
        self.assertNotIn("openURL(url)", badge)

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
        self.assertIn("HomeDetailRating.badges(for: displayItem)", home_view)

    def test_detail_rating_badges_prefer_loaded_detail_and_keep_fallback_on_failure(self):
        home_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift"
        ).read_text(encoding="utf-8")

        self.assertIn("hydratedItem ?? item", home_view)
        self.assertIn("hydratedItem = item.merged(with: detail)", home_view)
        self.assertIn("let detailLoadErrorMessage, !didLoadDetail, detailRatingBadges.isEmpty", home_view)
        self.assertIn("暂时无法获取影片资料", home_view)
        self.assertIn("暂无评分", home_view)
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

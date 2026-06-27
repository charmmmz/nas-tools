# -*- coding: utf-8 -*-

from pathlib import Path
from unittest import TestCase


ROOT_DIR = Path(__file__).resolve().parents[1]


class IOSAmbientBackgroundSourceTest(TestCase):
    def test_app_root_hosts_shared_ambient_state_inside_tab_content_roots(self):
        app_root = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/AppRootView.swift"
        ).read_text(encoding="utf-8")

        self.assertIn("@State private var ambientBackdropState = AmbientPosterBackdropState()", app_root)
        self.assertIn("TabView(selection: $selectedTab)", app_root)
        self.assertIn("AmbientTabContentRoot(state: ambientBackdropState) {", app_root)
        self.assertIn("private struct AmbientTabContentRoot<Content: View>: View", app_root)
        self.assertIn("AmbientPosterBackdrop(state: state)", app_root)
        self.assertIn("onAmbientPosterPathsChange:", app_root)
        self.assertIn("ambientBackdropState.update(paths: deduplicatedPaths, baseURL:", app_root)
        self.assertIn("var tabTitle: String", app_root)
        self.assertIn('"Down"', app_root)
        self.assertIn("Label(tab.tabTitle, systemImage: tab.systemImage)", app_root)
        self.assertIn(".frame(maxWidth: .infinity, maxHeight: .infinity)", app_root)
        self.assertIn(".preferredColorScheme(.dark)", app_root)
        self.assertIn(".toolbarBackground(.hidden, for: .navigationBar)", app_root)
        self.assertNotIn("ZStack {\n                    AmbientPosterBackdrop(state: ambientBackdropState)\n\n                    TabView", app_root)
        self.assertNotIn("AppFloatingTabBar", app_root)
        self.assertNotIn(".tabViewStyle(.page(indexDisplayMode: .never))", app_root)
        self.assertNotIn(".toolbar(.hidden, for: .tabBar)", app_root)
        self.assertNotIn("UITabBarAppearance()", app_root)
        self.assertNotIn("UITabBar.appearance()", app_root)
        self.assertNotIn("@State private var visibleURL", app_root)
        self.assertIn("var visibleImage: UIImage?", app_root)
        self.assertIn("Image(uiImage: visibleImage)", app_root)
        self.assertIn("GeometryReader { proxy in", app_root)
        self.assertIn(".frame(width: proxy.size.width, height: proxy.size.height)", app_root)
        self.assertIn(".frame(maxWidth: .infinity, maxHeight: .infinity)", app_root)
        self.assertIn(".clipped()", app_root)

    def test_home_reports_current_posters_to_shared_ambient_background(self):
        home_view = (
            ROOT_DIR
            / "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift"
        ).read_text(encoding="utf-8")

        self.assertIn("let onAmbientPosterPathsChange: ([String]) -> Void", home_view)
        self.assertIn("HomeAmbientPosterPaths.paths(from: store.items)", home_view)
        self.assertIn(".onChange(of: store.items)", home_view)
        self.assertIn(".scrollContentBackground(.hidden)", home_view)
        self.assertIn(".background(.clear)", home_view)
        self.assertIn("return Array((backdropPaths + posterPaths).prefix(limit))", home_view)
        self.assertNotIn(".background(Color(.systemGroupedBackground))", home_view)

    def test_secondary_tabs_allow_shared_ambient_background_to_remain_visible(self):
        paths = [
            "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Downloads/DownloadsView.swift",
            "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Search/SearchView.swift",
            "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Subscriptions/SubscriptionsView.swift",
            "ios/NASTOOLMobile/NASTOOLMobileApp/Features/Settings/SettingsView.swift",
        ]

        for relative_path in paths:
            source = (ROOT_DIR / relative_path).read_text(encoding="utf-8")
            with self.subTest(relative_path=relative_path):
                self.assertIn(".scrollContentBackground(.hidden)", source)
                self.assertIn(".background(.clear)", source)

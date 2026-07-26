# -*- coding: utf-8 -*-

from pathlib import Path
from unittest import TestCase


ROOT_DIR = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT_DIR / "web"
TEMPLATES_DIR = WEB_DIR / "templates"
STATIC_DIR = WEB_DIR / "static"
UI_RUNTIME = STATIC_DIR / "js/ui.js"
UI_STYLES = STATIC_DIR / "css/ui-modern.css"
NAVBAR_COMPONENT = STATIC_DIR / "components/layout/navbar/index.js"
SEARCHBAR_COMPONENT = STATIC_DIR / "components/layout/searchbar/index.js"


class UiModernizationTest(TestCase):

    def test_full_pages_use_chinese_language_and_ui_runtime(self):
        for template_name in (
            "navigation.html",
            "login.html",
            "404.html",
            "500.html",
            "test.html",
        ):
            contents = (TEMPLATES_DIR / template_name).read_text(encoding="utf-8")

            self.assertIn('<html lang="zh-CN">', contents)
            self.assertIn("../static/js/ui.js", contents)
            self.assertLess(
                contents.index("tabler.min.js"),
                contents.index("../static/js/ui.js"),
                f"{template_name} loads the UI runtime after Tabler"
            )

    def test_ui_runtime_wraps_tabler_and_enhances_dynamic_pages(self):
        runtime = UI_RUNTIME.read_text(encoding="utf-8")
        navigation = (TEMPLATES_DIR / "navigation.html").read_text(
            encoding="utf-8"
        )

        self.assertIn("Component.getOrCreateInstance", runtime)
        self.assertIn("showModal(target, options)", runtime)
        self.assertIn("hideModal(target)", runtime)
        self.assertIn("toggleDropdown(target, options)", runtime)
        self.assertIn('root.querySelectorAll(".modal")', runtime)
        self.assertIn("new MutationObserver", runtime)
        self.assertIn('"modal-wait": "正在处理"', runtime)
        self.assertIn('"nastool:page-ready"', runtime)
        self.assertIn("NastoolUI.enhancePage", navigation)
        self.assertIn('NastoolUI.showModal("#system-fail-modal")', navigation)

    def test_shell_components_use_safe_link_actions(self):
        navbar = NAVBAR_COMPONENT.read_text(encoding="utf-8")
        searchbar = SEARCHBAR_COMPONENT.read_text(encoding="utf-8")

        self.assertNotIn('href="javascript:', navbar)
        self.assertNotIn('href="javascript:', searchbar)
        self.assertNotIn("@keypress=", searchbar)
        self.assertIn('aria-label="打开用户菜单"', searchbar)
        self.assertIn('aria-label="高级搜索"', searchbar)

    def test_login_and_global_shell_have_modern_structure(self):
        login = (TEMPLATES_DIR / "login.html").read_text(encoding="utf-8")
        styles = UI_STYLES.read_text(encoding="utf-8")

        self.assertIn("nastool-login-shell", login)
        self.assertIn("nastool-login-intro", login)
        self.assertIn("登录控制台", login)
        self.assertIn('autocomplete="username"', login)
        self.assertIn('autocomplete="current-password"', login)
        self.assertIn("--nastool-accent-gradient", styles)
        self.assertIn(".nastool-login-feature-list", styles)
        self.assertIn(".nastool-page-title", styles)
        searchbar = SEARCHBAR_COMPONENT.read_text(encoding="utf-8")
        self.assertIn(".nastool-command-search", searchbar)
        self.assertIn(".nastool-sidebar-brand", (
            NAVBAR_COMPONENT.read_text(encoding="utf-8")
        ))

    def test_message_center_label_points_to_existing_title(self):
        navigation = (TEMPLATES_DIR / "navigation.html").read_text(
            encoding="utf-8"
        )

        self.assertIn('aria-labelledby="offcanvasEndLabel"', navigation)
        self.assertIn('id="offcanvasEndLabel"', navigation)

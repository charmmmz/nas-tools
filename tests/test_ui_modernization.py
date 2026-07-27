# -*- coding: utf-8 -*-

import re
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
        self.assertIn("bindAction(target, handler, options = {})", runtime)
        self.assertIn("delegateAction(selector, handler, options = {})", runtime)
        self.assertIn("element.removeEventListener", runtime)
        self.assertIn("root.removeEventListener", runtime)
        self.assertIn("showModal(target, options)", runtime)
        self.assertIn("hideModal(target)", runtime)
        self.assertIn("toggleDropdown(target, options)", runtime)
        self.assertIn('root.querySelectorAll(".modal")', runtime)
        self.assertIn("new MutationObserver", runtime)
        self.assertIn('"modal-wait": "正在处理"', runtime)
        self.assertIn('"nastool:page-ready"', runtime)
        self.assertIn("NastoolUI.enhancePage", navigation)
        self.assertIn('NastoolUI.showModal("#system-fail-modal")', navigation)

    def test_setting_modals_use_shared_tabler_runtime(self):
        setting_templates = tuple((TEMPLATES_DIR / "setting").glob("*.html"))

        self.assertTrue(setting_templates)
        for template in setting_templates:
            contents = template.read_text(encoding="utf-8")
            self.assertNotIn(
                ".modal(",
                contents,
                f"{template.name} bypasses the shared Tabler runtime"
            )

    def test_setting_templates_avoid_inline_script_actions(self):
        setting_templates = tuple((TEMPLATES_DIR / "setting").glob("*.html"))

        self.assertTrue(setting_templates)
        for template in setting_templates:
            contents = template.read_text(encoding="utf-8")
            self.assertIsNone(
                re.search(r'href=["\']javascript:', contents),
                f"{template.name} still uses JavaScript URLs"
            )
            self.assertIsNone(
                re.search(
                    r"\s(?:onclick|onchange|oninput|onkeydown|onkeyup|"
                    r"onsubmit|onerror)=",
                    contents
                ),
                f"{template.name} still uses inline DOM events"
            )

    def test_modernized_settings_use_safe_actions_and_native_modal_triggers(self):
        basic = (TEMPLATES_DIR / "setting/basic.html").read_text(
            encoding="utf-8"
        )
        downloader = (TEMPLATES_DIR / "setting/downloader.html").read_text(
            encoding="utf-8"
        )

        notification = (
            TEMPLATES_DIR / "setting/notification.html"
        ).read_text(encoding="utf-8")
        customwords = (
            TEMPLATES_DIR / "setting/customwords.html"
        ).read_text(encoding="utf-8")
        filterrule = (
            TEMPLATES_DIR / "setting/filterrule.html"
        ).read_text(encoding="utf-8")
        directorysync = (
            TEMPLATES_DIR / "setting/directorysync.html"
        ).read_text(encoding="utf-8")
        download_setting = (
            TEMPLATES_DIR / "setting/download_setting.html"
        ).read_text(encoding="utf-8")

        for template_name, contents in (
            ("basic.html", basic),
            ("downloader.html", downloader),
            ("notification.html", notification),
            ("customwords.html", customwords),
            ("filterrule.html", filterrule),
            ("directorysync.html", directorysync),
            ("download_setting.html", download_setting),
        ):
            self.assertIsNone(
                re.search(r'href=["\']javascript:', contents),
                f"{template_name} still uses JavaScript URLs"
            )
            self.assertIsNone(
                re.search(
                    r"\s(?:onclick|onchange|oninput|onkeydown|onkeyup|onsubmit)=",
                    contents
                ),
                f"{template_name} still uses inline DOM events"
            )
        self.assertIn('href="#modal-user-script"', basic)
        self.assertIn('href="#modal-scraper"', basic)
        self.assertIn(
            'NastoolUI.bindAction("#basic_system_btn"',
            basic
        )
        self.assertIn(
            'NastoolUI.hideModal("#modal-release-groups")',
            basic
        )
        self.assertIn(
            'href="#modal-speedlimit"',
            downloader
        )
        self.assertIn(
            'data-nastool-action="show-downloaddir"',
            downloader
        )
        self.assertIn(
            'data-nastool-action="add-message-client"',
            notification
        )
        self.assertIn(
            'data-nastool-action="add-custom-word-group"',
            customwords
        )
        self.assertIn(
            'data-nastool-action="add-filter-group"',
            filterrule
        )
        self.assertIn(
            'data-nastool-action="add-sync-path"',
            directorysync
        )
        self.assertIn(
            'data-nastool-action="add-download-setting"',
            download_setting
        )

    def test_remaining_settings_pages_use_delegated_actions(self):
        action_markers = {
            "users.html": 'data-nastool-action="add-user"',
            "library.html": 'data-nastool-action="add-library-path"',
            "indexer.html": 'data-nastool-action="test-indexer"',
            "mediaserver.html": 'data-nastool-action="test-media-server"',
            "subtitle.html": 'data-nastool-action="save-subtitle"',
            "douban.html": 'data-nastool-action="save-douban-config"',
            "trakt.html": 'data-nastool-action="start-trakt-auth"',
            "mdblist.html": 'data-nastool-action="save-mdblist-config"',
        }

        for template_name, marker in action_markers.items():
            contents = (TEMPLATES_DIR / "setting" / template_name).read_text(
                encoding="utf-8"
            )
            self.assertIn(marker, contents)
            self.assertIn("NastoolUI.", contents)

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
        self.assertIn('data-bs-theme="light"', login)
        self.assertIn("--nastool-login-wallpaper", login)
        self.assertIn('autocomplete="username"', login)
        self.assertIn('autocomplete="current-password"', login)
        self.assertIn("--nastool-accent-gradient", styles)
        self.assertIn(".nastool-login-feature-list", styles)
        self.assertIn("filter: brightness(0)", styles)
        self.assertIn(".nastool-login-card .text-muted", styles)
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

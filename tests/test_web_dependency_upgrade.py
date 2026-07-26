# -*- coding: utf-8 -*-

import hashlib
import json
import re
from pathlib import Path
from unittest import TestCase


ROOT_DIR = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT_DIR / "web"
TEMPLATES_DIR = WEB_DIR / "templates"
COMPONENTS_DIR = WEB_DIR / "static/components"
NAVIGATION_TEMPLATE = TEMPLATES_DIR / "navigation.html"
TEST_TEMPLATE = TEMPLATES_DIR / "test.html"
JQUERY_VENDOR_DIR = WEB_DIR / "static/vendor/jquery"
MODERN_UI_STYLES = WEB_DIR / "static/css/ui-modern.css"


class WebDependencyUpgradeTest(TestCase):

    def test_full_pages_load_versioned_jquery_before_tabler(self):
        for template in (NAVIGATION_TEMPLATE, TEST_TEMPLATE):
            contents = template.read_text(encoding="utf-8")
            jquery_path = "../static/vendor/jquery/4.0.0/jquery.min.js"
            tabler_path = "../static/vendor/tabler/1.4.0/tabler.min.js"

            self.assertIn(jquery_path, contents)
            self.assertIn(tabler_path, contents)
            self.assertLess(contents.index(jquery_path), contents.index(tabler_path))

    def test_legacy_jquery_and_font_awesome_assets_are_not_referenced(self):
        forbidden_references = (
            "jquery-3.3.1.min.js",
            "font-awesome.min.css",
            "fontawesome-webfont",
        )

        for template in TEMPLATES_DIR.rglob("*.html"):
            contents = template.read_text(encoding="utf-8")
            for reference in forbidden_references:
                self.assertNotIn(
                    reference,
                    contents,
                    f"{template.relative_to(ROOT_DIR)} still uses {reference}"
                )

        self.assertFalse((WEB_DIR / "static/js/jquery-3.3.1.min.js").exists())
        self.assertFalse((WEB_DIR / "static/css/font-awesome.min.css").exists())
        for font_name in (
            "FontAwesome.otf",
            "fontawesome-webfont.eot",
            "fontawesome-webfont.svg",
            "fontawesome-webfont.ttf",
            "fontawesome-webfont.woff",
            "fontawesome-webfont.woff2",
        ):
            self.assertFalse((WEB_DIR / "static/fonts" / font_name).exists())

    def test_project_code_uses_modern_jquery_event_registration(self):
        legacy_event_api = re.compile(r"\.(?:bind|unbind)\s*\(")
        legacy_event_shorthand = re.compile(
            r"\.(?:change|click|mousedown|mouseup|scroll)\s*"
            r"\(\s*(?:async\s+)?function"
        )

        sources = list(TEMPLATES_DIR.rglob("*.html"))
        sources.extend(COMPONENTS_DIR.rglob("*.js"))
        sources.append(WEB_DIR / "static/js/jquery.filetree.js")
        for source in sources:
            contents = source.read_text(encoding="utf-8")
            self.assertIsNone(
                legacy_event_api.search(contents),
                f"{source.relative_to(ROOT_DIR)} still uses bind/unbind"
            )
            self.assertIsNone(
                legacy_event_shorthand.search(contents),
                f"{source.relative_to(ROOT_DIR)} still uses an event shorthand"
            )
            self.assertNotIn(
                ".isFunction(",
                contents,
                f"{source.relative_to(ROOT_DIR)} still uses jQuery.isFunction"
            )

    def test_vendored_jquery_matches_manifest(self):
        manifest = json.loads(
            (JQUERY_VENDOR_DIR / "manifest.json").read_text(encoding="utf-8")
        )
        version_dir = JQUERY_VENDOR_DIR / manifest["version"]
        javascript = (version_dir / "jquery.min.js").read_text(encoding="utf-8")

        self.assertEqual("jquery", manifest["package"])
        self.assertEqual("4.0.0", manifest["version"])
        self.assertIn("jQuery v4.0.0", javascript[:200])
        self.assertTrue((version_dir / "LICENSE").is_file())

        for relative_path, expected_digest in manifest["files"].items():
            asset = JQUERY_VENDOR_DIR / relative_path
            actual_digest = hashlib.sha256(asset.read_bytes()).hexdigest()
            self.assertEqual(
                expected_digest,
                f"sha256-{actual_digest}",
                f"{relative_path} does not match the vendored manifest"
            )

    def test_full_page_templates_load_project_ui_layer_after_tabler(self):
        entry_templates = (
            "navigation.html",
            "login.html",
            "404.html",
            "500.html",
            "test.html",
        )

        for template_name in entry_templates:
            contents = (TEMPLATES_DIR / template_name).read_text(encoding="utf-8")
            self.assertIn("../static/css/ui-modern.css", contents)
            self.assertLess(
                contents.index("tabler.min.css"),
                contents.index("../static/css/ui-modern.css"),
                f"{template_name} loads project styles before Tabler"
            )

        styles = MODERN_UI_STYLES.read_text(encoding="utf-8")
        self.assertIn("--nastool-sidebar-bg", styles)
        self.assertIn('[data-bs-theme="dark"]', styles)
        self.assertIn("@media (prefers-reduced-motion: reduce)", styles)

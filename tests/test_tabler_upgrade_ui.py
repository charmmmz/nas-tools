# -*- coding: utf-8 -*-

import hashlib
import json
from pathlib import Path
from unittest import TestCase


ROOT_DIR = Path(__file__).resolve().parents[1]
TEMPLATES_DIR = ROOT_DIR / "web/templates"
NAVIGATION_TEMPLATE = ROOT_DIR / "web/templates/navigation.html"
THEME_SCRIPT = ROOT_DIR / "web/static/js/theme.js"
TABLER_VENDOR_DIR = ROOT_DIR / "web/static/vendor/tabler"


class TablerUpgradeUiTest(TestCase):

    def test_navigation_uses_versioned_tabler_assets_without_demo_bundle(self):
        navigation = NAVIGATION_TEMPLATE.read_text(encoding="utf-8")

        self.assertIn(
            "../static/vendor/tabler/1.4.0/tabler.min.css",
            navigation
        )
        self.assertIn(
            "../static/vendor/tabler/1.4.0/tabler.min.js",
            navigation
        )
        self.assertNotIn("../static/css/demo.min.css", navigation)
        self.assertNotIn("../static/js/demo.min.js", navigation)
        self.assertNotIn("../static/js/demo-theme.min.js", navigation)

    def test_all_full_page_templates_use_versioned_tabler_assets(self):
        entry_templates = (
            "navigation.html",
            "login.html",
            "404.html",
            "500.html",
            "test.html",
        )
        legacy_references = (
            "static/css/tabler.min.css",
            "static/js/tabler.min.js",
            "static/css/demo.min.css",
            "static/js/demo.min.js",
            "static/js/demo-theme.min.js",
        )

        for template in TEMPLATES_DIR.rglob("*.html"):
            contents = template.read_text(encoding="utf-8")
            for legacy_reference in legacy_references:
                self.assertNotIn(
                    legacy_reference,
                    contents,
                    f"{template.relative_to(ROOT_DIR)} still uses {legacy_reference}"
                )

        for template_name in entry_templates:
            contents = (TEMPLATES_DIR / template_name).read_text(encoding="utf-8")
            self.assertIn("../static/js/theme.js", contents)
            self.assertIn(
                "../static/vendor/tabler/1.4.0/tabler.min.css",
                contents
            )
            self.assertIn(
                "../static/vendor/tabler/1.4.0/tabler.min.js",
                contents
            )
            self.assertLess(
                contents.index("../static/js/theme.js"),
                contents.index("tabler.min.css"),
                f"{template_name} loads the theme bridge after Tabler styles"
            )

    def test_theme_bridge_runs_before_tabler_styles_and_preserves_legacy_key(self):
        navigation = NAVIGATION_TEMPLATE.read_text(encoding="utf-8")
        theme_script = THEME_SCRIPT.read_text(encoding="utf-8")

        self.assertLess(
            navigation.index("../static/js/theme.js"),
            navigation.index("tabler.min.css")
        )
        self.assertIn('setAttribute("data-bs-theme", theme)', theme_script)
        self.assertIn('"theme-light", "theme-dark"', theme_script)
        self.assertIn('"tabler-theme"', theme_script)
        self.assertIn('"tablerTheme"', theme_script)

    def test_dynamic_tooltips_use_shared_tabler_runtime_without_duplicate_instances(self):
        navigation = NAVIGATION_TEMPLATE.read_text(encoding="utf-8")
        ui_runtime = (
            ROOT_DIR / "web/static/js/ui.js"
        ).read_text(encoding="utf-8")

        self.assertIn(
            'NastoolUI.getComponent("Tooltip", tooltipTriggerEl)',
            navigation
        )
        self.assertIn("Component.getOrCreateInstance", ui_runtime)
        self.assertNotIn("bootstrap.Tooltip", navigation)

    def test_jquery_loads_before_tabler_for_legacy_component_plugins(self):
        navigation = NAVIGATION_TEMPLATE.read_text(encoding="utf-8")

        self.assertLess(
            navigation.index("../static/vendor/jquery/4.0.0/jquery.min.js"),
            navigation.index("../static/vendor/tabler/1.4.0/tabler.min.js")
        )

    def test_vendored_assets_match_manifest_version(self):
        manifest = json.loads(
            (TABLER_VENDOR_DIR / "manifest.json").read_text(encoding="utf-8")
        )
        version_dir = TABLER_VENDOR_DIR / manifest["version"]
        css = (version_dir / "tabler.min.css").read_text(encoding="utf-8")
        javascript = (version_dir / "tabler.min.js").read_text(encoding="utf-8")

        self.assertEqual("@tabler/core", manifest["package"])
        self.assertEqual("1.4.0", manifest["version"])
        self.assertIn("Tabler v1.4.0", css[:300])
        self.assertIn("Tabler v1.4.0", javascript[:300])
        self.assertTrue((version_dir / "LICENSE").is_file())

        for relative_path, expected_digest in manifest["files"].items():
            asset = TABLER_VENDOR_DIR / relative_path
            actual_digest = hashlib.sha256(asset.read_bytes()).hexdigest()
            self.assertEqual(
                expected_digest,
                f"sha256-{actual_digest}",
                f"{relative_path} does not match the vendored manifest"
            )

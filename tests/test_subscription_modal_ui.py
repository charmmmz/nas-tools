# -*- coding: utf-8 -*-

from pathlib import Path
from unittest import TestCase


ROOT_DIR = Path(__file__).resolve().parents[1]


class SubscriptionModalUITest(TestCase):
    def test_manual_subscription_modal_uses_modern_layout_classes(self):
        navigation = (ROOT_DIR / "web/templates/navigation.html").read_text(encoding="utf-8")

        self.assertIn("manual-rss-modal", navigation)
        self.assertIn("manual-rss-modal__header", navigation)
        self.assertIn("manual-rss-section", navigation)
        self.assertIn("manual-rss-quality-grid", navigation)
        self.assertIn("manual-rss-selectgroup", navigation)

    def test_manual_subscription_modal_styles_define_responsive_quality_groups(self):
        stylesheet = (ROOT_DIR / "web/static/css/style.css").read_text(encoding="utf-8")

        self.assertIn(".manual-rss-modal .modal-content", stylesheet)
        self.assertIn(".manual-rss-section", stylesheet)
        self.assertIn(".manual-rss-quality-grid", stylesheet)
        self.assertIn(".manual-rss-selectgroup", stylesheet)
        self.assertIn("@media (max-width: 767.98px)", stylesheet)

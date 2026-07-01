import unittest
from pathlib import Path

from flask import Flask, render_template


ROOT_DIR = Path(__file__).resolve().parents[1]


class WebSettingsUITest(unittest.TestCase):

    def test_subtitle_settings_renders_without_existing_subtitle_config(self):
        app = Flask(__name__, template_folder=str(ROOT_DIR / "web/templates"))

        with app.app_context():
            html = render_template(
                "setting/subtitle.html",
                Config={},
                ChromeOk=False
            )

        self.assertIn("字幕", html)
        self.assertIn("modal-assrt", html)
        self.assertIn("subtitle.assrt.token", html)

    def test_layout_navbar_is_viewport_bounded_and_scrollable(self):
        navbar = (ROOT_DIR / "web/static/components/layout/navbar/index.js").read_text(encoding="utf-8")

        self.assertIn("height:100vh", navbar)
        self.assertIn("max-height:100vh", navbar)
        self.assertIn("overflow-y:auto!important", navbar)


if __name__ == "__main__":
    unittest.main()

# -*- coding: utf-8 -*-

from pathlib import Path
from unittest import TestCase


class MediaFileSubtitleUiTest(TestCase):
    def test_mediafile_template_contains_assrt_candidate_selection_ui(self):
        template = Path("web/templates/rename/mediafile.html").read_text(encoding="utf-8")

        self.assertIn('id="modal-assrt-subtitles"', template)
        self.assertIn('id="assrt_subtitle_candidates"', template)
        self.assertIn("show_assrt_subtitle_modal", template)
        self.assertIn("download_assrt_subtitle", template)

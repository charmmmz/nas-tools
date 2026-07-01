# -*- coding: utf-8 -*-

from pathlib import Path
from unittest import TestCase


ROOT_DIR = Path(__file__).resolve().parents[1]


class DownloadHistoryDeduplicationTest(TestCase):
    def test_download_history_update_uses_same_identity_match_as_existing_check(self):
        db_helper = (ROOT_DIR / "app/helper/db_helper.py").read_text(encoding="utf-8")

        self.assertIn("DOWNLOADHISTORY.TMDBID == media_info.tmdb_id", db_helper)
        self.assertIn('"TITLE": media_info.title', db_helper)
        self.assertNotIn(
            "filter(DOWNLOADHISTORY.TITLE == media_info.title,\n"
            "                                                   DOWNLOADHISTORY.TMDBID == media_info.tmdb_id,\n"
            "                                                   DOWNLOADHISTORY.TYPE == media_info.type.value)",
            db_helper,
        )

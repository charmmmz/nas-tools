# -*- coding: utf-8 -*-

from unittest import TestCase
from unittest.mock import patch

from app.media.meta import MetaInfo
from app.media.meta.metainfo import is_anime
from app.utils.types import MediaType
from tests.cases.meta_cases import meta_cases


class MetaInfoTest(TestCase):
    def setUp(self) -> None:
        self.words_patcher = patch("app.media.meta.metainfo.WordsHelper")
        words_helper = self.words_patcher.start().return_value
        words_helper.process.side_effect = lambda value: (
            value,
            [],
            {"ignored": [], "replaced": [], "offset": []}
        )

    def tearDown(self) -> None:
        self.words_patcher.stop()

    def test_metainfo(self):
        for info in meta_cases:
            if not info.get("title"):
                continue
            meta_info = MetaInfo(title=info.get("title"), subtitle=info.get("subtitle"))
            target = {
                "type": meta_info.type.value,
                "cn_name": meta_info.cn_name or "",
                "en_name": meta_info.en_name or "",
                "year": meta_info.year or "",
                "part": meta_info.part or "",
                "season": meta_info.get_season_string(),
                "episode": meta_info.get_episode_string(),
                "restype": meta_info.get_edtion_string(),
                "pix": meta_info.resource_pix or "",
                "video_codec": meta_info.video_encode or "",
                "audio_codec": meta_info.audio_encode or ""
            }
            self.assertEqual(target, info.get("target"))

    def test_resolution_bracket_does_not_select_anime_parser(self):
        title = "Project Hail Mary (2026) [1080p] [WEBRip] [5.1]"

        self.assertFalse(is_anime(title))
        meta_info = MetaInfo(title=title)

        self.assertEqual("MetaVideo", type(meta_info).__name__)
        self.assertEqual("WEBRip", meta_info.resource_type)
        self.assertEqual("1080p", meta_info.resource_pix)
        self.assertEqual("5.1", meta_info.audio_encode)

    def test_episode_bracket_still_selects_anime_parser(self):
        title = "[字幕组][作品名][09][1080p][HEVC][简中]"

        self.assertTrue(is_anime(title))
        self.assertEqual("MetaAnime", type(MetaInfo(title=title)).__name__)

    def test_explicit_movie_type_overrides_anime_name_heuristic(self):
        title = "Example Movie (2026) [09] [1080p] [WEBRip]"

        self.assertTrue(is_anime(title))
        meta_info = MetaInfo(title=title, mtype=MediaType.MOVIE)

        self.assertEqual("MetaVideo", type(meta_info).__name__)
        self.assertEqual("WEBRip", meta_info.resource_type)

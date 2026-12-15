# -*- coding: utf-8 -*-

from unittest import TestCase
from unittest.mock import patch

from app.media.meta import MetaInfo
from app.media.meta.metainfo import is_anime
from app.utils.types import MediaType
from tests.cases.meta_cases import meta_cases
from tests.cases.movie_filenames import MOVIE_FILES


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

    def test_directory_review_movie_filenames(self):
        for case in MOVIE_FILES:
            with self.subTest(filename=case.filename):
                movie = MetaInfo(case.filename)
                self.assertEqual(movie.type, MediaType.MOVIE)
                self.assertEqual(movie.get_name(), case.name)
                self.assertEqual(movie.year, case.year)
                self.assertEqual(movie.part, case.part)
                self.assertIsNone(movie.begin_season)
                self.assertIsNone(movie.begin_episode)
                self.assertEqual(movie.org_string, case.filename)

    def test_season_boundaries(self):
        for title, season, episode in (
            ("Example.S01E02.1080p.mkv", "S01", "E02"),
            ("Example.S1E2.mkv", "S01", "E02"),
            ("ExampleS02E13.mkv", "S02", "E13"),
            ("ExampleS02.E13.mkv", "S02", "E13"),
            ("Example.S01S02.1080p", "S01-S02", ""),
            ("Example.s01-s03.1080p", "S01-S03", ""),
            ("Example S98 1080p", "S98", ""),
            ("Example.S02E04.1080p.x265.FS99.Joy.mkv", "S02", "E04"),
            ("fulcrum-shogun.s01e10.2160p.dvhdr.mkv", "S01", "E10"),
        ):
            with self.subTest(title=title):
                item = MetaInfo(title)
                self.assertEqual(item.type, MediaType.TV)
                self.assertEqual((item.get_season_string(), item.get_episode_string()), (season, episode))
        for tag in ("FS97", "FS98", "fs99", "FS100"):
            item = MetaInfo(f"Movie (2001) [2160p x265 10bit {tag} Joy].mkv")
            self.assertEqual((item.type, item.resource_pix, item.video_encode),
                             (MediaType.MOVIE, "2160p", "X265 10bit"))
            short = MetaInfo(f"My.Film.{tag}.Joy.mkv")
            self.assertEqual((short.type, short.get_name()), (MediaType.MOVIE, "My Film"))
        self.assertEqual(MetaInfo("fulcrum-tgd.s05e03.webrip.mkv").get_name(), "Fulcrum Tgd")

    def test_earlier_movies_with_fs_quality_tags(self):
        for filename, name, year in (
            ("Donnie Darko (2001) DC  [2160p x265 10bit FS98 Joy].mkv", "Donnie Darko", "2001"),
            ("Secondhand Lions (2003)  [1080p x265 q22 FS97 Joy].mkv", "Secondhand Lions", "2003"),
        ):
            with self.subTest(filename=filename):
                movie = MetaInfo(filename)
                self.assertEqual((movie.type, movie.get_name(), movie.year), (MediaType.MOVIE, name, year))
                self.assertIsNone(movie.begin_season)

    def test_movie_title_punctuation_is_not_necessarily_a_group_or_an_alias(self):
        for filename, name in (
            ("Spider-Man (2002) 1080p.mkv", "Spider Man"),
            ("Mission Impossible - Fallout (2018) 1080p ENG-ITA.mkv", "Mission Impossible Fallout"),
            ("Die Hard - With a Vengeance (1995) 1080p ITA-ENG.mkv", "Die Hard With A Vengeance"),
            ("The Lord Of The Rings - The Two Towers (2002) 1080p.mkv", "The Lord Of The Rings The Two Towers"),
            ("Unknown-Title.2019.1080p.mkv", "Unknown Title"),
            ("Fulcrum (2020) 1080p.mkv", "Fulcrum"),
            ("Flight 202 (2002).mkv", "Flight 202"),
            ("Dune Part 2 (2024).mkv", "Dune Part 2"),
        ):
            with self.subTest(filename=filename):
                item = MetaInfo(filename)
                self.assertEqual((item.get_name(), item.part), (name, None))
                self.assertIsNone(item.alternate_name)

    def test_disc_numbers_without_year_and_group_prefixes(self):
        for filename, part in (("Ocean-cd1.avi", "cd1"), ("Ocean.Disc02.mkv", "Disc02"),
                               ("Ocean-disk2.mp4", "disk2"), ("Ocean.CD.1.avi", "CD1")):
            with self.subTest(filename=filename):
                item = MetaInfo(filename)
                self.assertEqual((item.get_name(), item.part, item.type), ("Ocean", part, MediaType.MOVIE))
        for filename, group in (("exvid-earthlings-cd1.avi", "exvid"),
                                ("fulcrum-sly.202.1080p.web.mkv", "fulcrum")):
            self.assertEqual(MetaInfo(filename).resource_team.lower(), group)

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

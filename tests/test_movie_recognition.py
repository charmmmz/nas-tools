"""Run the actual file lookup and destination logic with offline TMDB responses."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from app.filetransfer import FileTransfer
from app.media import Media
from app.media.meta import MetaInfo
from app.utils.types import MediaType
from tests.cases.movie_filenames import MOVIE_FILES


class MovieRecognitionTest(TestCase):
    def setUp(self):
        words = patch("app.media.meta.metainfo.WordsHelper")
        words.start().return_value.process.side_effect = lambda text: (text, [], {})
        self.addCleanup(words.stop)
        self.media = object.__new__(Media)
        self.media.tmdb = Mock()
        self.media.meta = Mock()
        self.media.meta.get_meta_data_by_key.return_value = {}
        self.media.search = Mock()
        self.media.search.movies.side_effect = self.movies
        self.media.search.tv_shows.return_value = []
        self.media.get_tmdb_info = Mock(side_effect=self.details)
        self.entries = {
            # Year, title, original title, alternate titles
            31743: (1987, "Hachiko", "ハチ公物語", ["Hachiko Monogatari"]),
            30238: (2005, "Earthlings", "Earthlings", []),
            556984: (2020, "The Trial of the Chicago 7", "The Trial of the Chicago 7", []),
            76170: (2013, "The Wolverine", "The Wolverine", []),
            2080: (2009, "X-Men Origins: Wolverine", "X-Men Origins: Wolverine", []),
            152742: (2013, "The Best Offer", "La migliore offerta", []),
            1146302: (2023, "Sly", "Sly", []),
            1891: (1980, "The Empire Strikes Back", "The Empire Strikes Back",
                   ["Star Wars: Episode V - The Empire Strikes Back"]),
            11: (1977, "Star Wars", "Star Wars", ["Star Wars: Episode IV - A New Hope"]),
            101: (1994, "Léon: The Professional", "Léon", []),
        }

    def details(self, mtype, tmdbid, **kwargs):
        self.assertEqual(mtype, MediaType.MOVIE)
        year, title, original, aliases = self.entries[int(tmdbid)]
        return dict(id=int(tmdbid), title=title, original_title=original, media_type=mtype,
                    release_date=f"{year}-01-01", alternative_titles={"titles": [{"title": n} for n in aliases]})

    def movies(self, query):
        return [self.details(MediaType.MOVIE, mid) for mid, row in self.entries.items()
                if not query.get("year") or str(row[0]) == str(query["year"])]

    def test_actual_files_from_review_resolve_to_the_correct_movies(self):
        with TemporaryDirectory() as tmp:
            for case in MOVIE_FILES:
                with self.subTest(filename=case.filename):
                    path = Path(tmp) / "movie" / case.folder / case.filename
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.touch()
                    self.media.search.movies.reset_mock()
                    movie = self.media.get_media_info_on_files([str(path)])[str(path)]
                    self.assertEqual(movie.tmdb_id, case.tmdb_id)
                    self.assertEqual(movie.type, MediaType.MOVIE)
                    self.assertEqual(movie.part, case.part)
                    query = self.media.search.movies.call_args_list[0].args[0]
                    self.assertEqual(query["query"], case.name)
                    if case.folder:
                        self.assertEqual(query["year"], str(self.entries[case.tmdb_id][0]))

    def test_bilingual_title_tries_translation_before_relaxing_the_year(self):
        case = next(c for c in MOVIE_FILES if c.tmdb_id == 152742)
        self.media.search.movies.side_effect = lambda q: self.movies(q) if q["query"] == "The Best Offer" else []
        result = self.media.get_media_info(case.filename)
        self.assertEqual(result.tmdb_id, case.tmdb_id)
        self.assertEqual([c.args[0] for c in self.media.search.movies.call_args_list],
                         [{"query": "La Migliore Offerta", "year": "2013"},
                          {"query": "The Best Offer", "year": "2013"}])

    def test_yearless_alias_preserves_the_movie_type_in_mixed_search(self):
        case = next(c for c in MOVIE_FILES if c.tmdb_id == 31743)
        self.media.search.multi.return_value = [
            {"id": case.tmdb_id, "title": "Hachiko", "original_title": "ハチ公物語", "media_type": "movie"}
        ]
        result = self.media.get_media_info(case.filename)
        self.assertEqual((result.type, result.tmdb_id), (MediaType.MOVIE, case.tmdb_id))

    def test_accent_fallback_requires_year_and_one_match_and_prefers_exact_title(self):
        search = self.media._Media__search_movie_by_name
        self.assertFalse(search("Leon The Professional", None))
        self.assertFalse(self.media._Media__search_tmdb("Leon The Professional", MediaType.MOVIE, "1993"))
        self.entries[201] = (1994, "León: The Professional", "Other", [])
        self.assertFalse(search("Leon The Professional", "1994"))
        self.entries[202] = (1994, "Leon: The Professional", "Other", [])
        self.assertEqual(search("Leon The Professional", "1994")["id"], 202)

    def test_split_files_never_share_a_destination_even_without_a_part_placeholder(self):
        transfer = object.__new__(FileTransfer)
        transfer.media = Mock()
        transfer.media.get_episode_title.return_value = ""
        transfer._movie_dir_rmt_format = "{original_title} ({year})"
        for template in ("{original_title} ({year})", "{original_title}-{part} ({year}) - {videoFormat}",
                         "{original_title}_{part}", "{original_name}"):
            transfer._movie_file_rmt_format = template
            with self.subTest(template=template), patch("app.filetransfer.Media") as handler:
                handler.return_value.get_tmdb_en_title.return_value = "Earthlings"
                for case in (c for c in MOVIE_FILES if c.tmdb_id == 30238):
                    movie = MetaInfo(case.filename, mtype=MediaType.MOVIE)
                    movie.set_tmdb_info(self.details(MediaType.MOVIE, case.tmdb_id))
                    folder, name = transfer.get_moive_dest_path(movie)
                    self.assertEqual(folder, "Earthlings (2005)")
                    self.assertEqual(name.lower().count(case.part), 1)

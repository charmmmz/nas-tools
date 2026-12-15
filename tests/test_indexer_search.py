# -*- coding: utf-8 -*-

import datetime
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from app import indexer_search_config
from app.indexer.client._base import _IIndexClient
from app.utils.types import MediaType


class _TestIndexClient(_IIndexClient):
    index_type = "TEST"

    def __init__(self):
        self.progress = Mock()

    def match(self, ctype):
        return True

    def get_status(self):
        return True

    def get_indexers(self):
        return []

    def search(self, order_seq, indexer, key_word, filter_args, match_media, in_from):
        return []


class IndexerSearchTest(TestCase):
    def test_site_lookup_does_not_return_the_whole_list_for_a_removed_site(self):
        from app.indexer.client.builtin import BuiltinIndexer

        client = object.__new__(BuiltinIndexer)
        client.sites = Mock()
        client.sites.get_public_sites.return_value = [("example.invalid", {})]
        site = SimpleNamespace(id=12, domain="example.invalid")
        with (
            patch("app.indexer.client.builtin.Sites") as sites,
            patch("app.indexer.client.builtin.Config") as config,
            patch("app.indexer.client.builtin.ChromeHelper"),
            patch("app.indexer.client.builtin.IndexerHelper") as helper,
        ):
            sites.return_value.get_sites.return_value = []
            config.return_value.get_config.return_value = {}
            helper.return_value.get_indexer.return_value = site
            self.assertEqual(client.get_indexers(), [site])
            self.assertIs(client.get_indexers(indexer_id="12"), site)
            self.assertIsNone(client.get_indexers(indexer_id="missing"))
            self.assertEqual(client.list("missing"), [])

    def test_remote_indexer_default_workers_are_capped(self):
        workers = indexer_search_config.resolve_search_workers(
            indexer_count=20,
            client_type="JACKETT",
            client_config={}
        )

        self.assertEqual(5, workers)

    def test_remote_indexer_workers_use_config_without_exceeding_indexer_count(self):
        workers = indexer_search_config.resolve_search_workers(
            indexer_count=3,
            client_type="PROWLARR",
            client_config={"search_threads": "8"}
        )

        self.assertEqual(3, workers)

    def test_builtin_indexer_keeps_full_parallelism(self):
        workers = indexer_search_config.resolve_search_workers(
            indexer_count=12,
            client_type="BUILTIN",
            client_config={}
        )

        self.assertEqual(12, workers)

    def test_torznab_timeout_uses_config_with_default(self):
        self.assertEqual(10, indexer_search_config.resolve_torznab_timeout({}))
        self.assertEqual(25, indexer_search_config.resolve_torznab_timeout({"search_timeout": "25"}))

    def test_torznab_limit_uses_pt_site_search_result_num(self):
        self.assertEqual(100, indexer_search_config.resolve_torznab_limit({}))
        self.assertEqual(50, indexer_search_config.resolve_torznab_limit({"site_search_result_num": "50"}))

    def test_media_name_match_rejects_obvious_different_titles(self):
        self.assertFalse(
            indexer_search_config.is_probable_same_media_name("Pretty Obsession", ["Obsession"])
        )

    def test_media_name_match_rejects_episode_subtitle_hits(self):
        self.assertFalse(
            indexer_search_config.is_probable_same_media_name(
                "Love Story 2026 S01E07 Obsession",
                ["Obsession"]
            )
        )

    def test_media_name_match_accepts_punctuation_variants(self):
        self.assertTrue(
            indexer_search_config.is_probable_same_media_name(
                "Puss in Boots The Last Wish",
                ["Puss in Boots: The Last Wish"]
            )
        )

    def test_media_name_match_allows_different_scripts_for_tmdb_lookup(self):
        self.assertTrue(
            indexer_search_config.is_probable_same_media_name("Obsession", ["迷恋"])
        )

    @patch("app.indexer.client._base.MetaInfo")
    def test_known_media_type_is_forwarded_to_torrent_parser(self, meta_info):
        meta_info.return_value.get_name.return_value = None
        client = _TestIndexClient()
        indexer = SimpleNamespace(id="test", name="Test", public=True)
        match_media = SimpleNamespace(type=MediaType.MOVIE)

        client.filter_search_results(
            result_array=[{"title": "Movie (2026) [1080p] [WEBRip]"}],
            order_seq=100,
            indexer=indexer,
            filter_args={"type": MediaType.MOVIE},
            match_media=match_media,
            start_time=datetime.datetime.now()
        )

        meta_info.assert_called_once_with(
            title="Movie (2026) [1080p] [WEBRip]",
            subtitle=None,
            mtype=MediaType.MOVIE
        )

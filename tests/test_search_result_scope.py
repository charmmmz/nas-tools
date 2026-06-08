# -*- coding: utf-8 -*-

from types import SimpleNamespace
from unittest import TestCase

from app.search_result_scope import (
    finish_search_task,
    get_search_task,
    new_search_id,
    search_result_matches,
    start_search_task,
)


class SearchResultScopeTest(TestCase):
    def test_new_search_id_is_unique_and_non_empty(self):
        first = new_search_id()
        second = new_search_id()

        self.assertTrue(first)
        self.assertNotEqual(first, second)

    def test_search_result_matches_filters_by_search_id_when_present(self):
        scoped_item = SimpleNamespace(SEARCH_ID="search-a")
        legacy_item = SimpleNamespace()

        self.assertTrue(search_result_matches(scoped_item, "search-a"))
        self.assertFalse(search_result_matches(scoped_item, "search-b"))
        self.assertFalse(search_result_matches(legacy_item, "search-a"))
        self.assertTrue(search_result_matches(legacy_item, None))

    def test_search_task_lifecycle_tracks_completion(self):
        search_id = new_search_id()

        start_search_task(search_id, keyword="Arrival")
        running = get_search_task(search_id)

        self.assertEqual("running", running["state"])
        self.assertEqual("Arrival", running["keyword"])

        finish_search_task(search_id, code=1, msg="not found")
        finished = get_search_task(search_id)

        self.assertEqual("finished", finished["state"])
        self.assertEqual(1, finished["code"])
        self.assertEqual("not found", finished["msg"])

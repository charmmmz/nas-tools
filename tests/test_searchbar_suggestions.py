# -*- coding: utf-8 -*-

from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from app.utils.types import MediaType
from web.action import WebAction
from web.backend.web_utils import WebUtils


ROOT_DIR = Path(__file__).resolve().parents[1]
SEARCHBAR_COMPONENT = (
    ROOT_DIR / "web/static/components/layout/searchbar/index.js"
)
WEB_ACTION = ROOT_DIR / "web/action.py"


class FakeMedia:
    def __init__(self, title, *, original_title="", media_type=MediaType.MOVIE,
                 media_id=1, vote=0, popularity=0, vote_count=0):
        self.title = title
        self.original_title = original_title
        self.type = media_type
        self.tmdb_info = {
            "popularity": popularity,
            "vote_count": vote_count,
        }
        self._data = {
            "id": media_id,
            "tmdb_id": media_id,
            "title": title,
            "year": "2026",
            "type": media_type.value,
            "media_type": media_type.value,
            "vote": vote,
            "image": f"https://image.example/{media_id}.jpg",
            "overview": f"{title} overview",
        }

    def to_dict(self):
        return dict(self._data)


class SearchbarSuggestionTest(TestCase):

    def test_exact_title_match_wins_before_popularity(self):
        medias = [
            FakeMedia("三体：大史", media_id=1, popularity=900, vote_count=5000),
            FakeMedia("三体", media_id=2, popularity=30, vote_count=100),
        ]

        result = WebUtils.build_media_search_suggestions(
            medias=medias,
            keyword="三体",
            source="tmdb",
        )

        self.assertEqual([item["id"] for item in result], [2, 1])

    def test_original_title_participates_in_relevance_ranking(self):
        medias = [
            FakeMedia("沙丘宇宙", original_title="Dune Universe",
                      media_id=1, popularity=500),
            FakeMedia("沙丘", original_title="Dune",
                      media_id=2, popularity=10),
        ]

        result = WebUtils.build_media_search_suggestions(
            medias=medias,
            keyword="dune",
            source="tmdb",
        )

        self.assertEqual([item["id"] for item in result], [2, 1])

    def test_popularity_and_vote_count_order_same_match_tier(self):
        medias = [
            FakeMedia("星际计划 A", media_id=1, popularity=20, vote_count=900),
            FakeMedia("星际计划 B", media_id=2, popularity=80, vote_count=10),
            FakeMedia("星际计划 C", media_id=3, popularity=80, vote_count=500),
        ]

        result = WebUtils.build_media_search_suggestions(
            medias=medias,
            keyword="星际",
            source="tmdb",
        )

        self.assertEqual([item["id"] for item in result], [3, 2, 1])
        self.assertEqual(result[0]["popularity"], 80)
        self.assertEqual(result[0]["vote_count"], 500)

    def test_suggestion_shape_and_limit_are_bounded(self):
        medias = [
            FakeMedia(f"电影 {index}", media_id=index, popularity=index)
            for index in range(12)
        ]

        result = WebUtils.build_media_search_suggestions(
            medias=medias,
            keyword="电影",
            source="TMDB",
            limit=99,
        )

        self.assertEqual(len(result), 10)
        self.assertEqual(result[0]["source"], "tmdb")
        self.assertEqual(result[0]["type"], "MOV")
        self.assertIn("tmdbid", result[0])
        self.assertNotIn("_match_rank", result[0])
        self.assertNotIn("_provider_rank", result[0])

    def test_web_action_uses_lightweight_suggestion_builder(self):
        media = FakeMedia("三体", media_id=2, popularity=30)
        built = [{
            "id": 2,
            "tmdbid": 2,
            "title": "三体",
            "year": "2026",
        }]
        with patch.object(WebUtils, "search_media_infos", return_value=[media]) as search, \
                patch.object(WebUtils, "build_media_search_suggestions",
                             return_value=built) as build, \
                patch("web.action.MediaServer") as mediaserver:
            mediaserver.return_value.check_item_exists.return_value = True
            result = WebAction.search_media_suggestions({
                "keyword": " 三体 ",
                "searchtype": "tmdb",
                "limit": 50,
            })

        self.assertEqual(result, {
            "code": 0,
            "result": [{
                "id": 2,
                "tmdbid": 2,
                "title": "三体",
                "year": "2026",
                "in_library": True,
            }]
        })
        search.assert_called_once_with(keyword="三体", source="tmdb", page=1)
        build.assert_called_once_with(
            medias=[media],
            keyword="三体",
            source="tmdb",
            limit=10,
        )
        mediaserver.return_value.check_item_exists.assert_called_once_with(
            title="三体",
            year="2026",
            tmdbid=2,
        )

    def test_web_action_skips_provider_for_short_query(self):
        with patch.object(WebUtils, "search_media_infos") as search:
            result = WebAction.search_media_suggestions({
                "keyword": "三",
                "searchtype": "tmdb",
            })

        self.assertEqual(result, {"code": 0, "result": []})
        search.assert_not_called()

    def test_searchbar_has_debounce_race_and_keyboard_guards(self):
        searchbar = SEARCHBAR_COMPONENT.read_text(encoding="utf-8")
        action = WEB_ACTION.read_text(encoding="utf-8")

        self.assertIn('"search_media_suggestions": self.search_media_suggestions', action)
        self.assertIn('ajax_post("search_media_suggestions"', searchbar)
        self.assertIn("@input=${this._handle_input}", searchbar)
        self.assertIn("}, 320);", searchbar)
        self.assertIn("requestSeq !== this._search_request_seq", searchbar)
        self.assertIn("event.isComposing", searchbar)
        self.assertIn('role="combobox"', searchbar)
        self.assertIn('role="listbox"', searchbar)
        self.assertIn('event.key === "ArrowDown"', searchbar)
        self.assertIn('event.key === "Escape"', searchbar)

    def test_suggestion_card_opens_detail_and_has_direct_search_action(self):
        searchbar = SEARCHBAR_COMPONENT.read_text(encoding="utf-8")

        self.assertIn("this._open_suggestion(item)", searchbar)
        self.assertIn(
            'aria-label=${`查看 ${item.title} 详情${item.in_library ? "，已入库" : ""}`}',
            searchbar
        )
        self.assertIn("this._search_suggestion(item)", searchbar)
        self.assertIn("media_search(`${detailId}`, title, mediaType)", searchbar)
        self.assertIn('class="nastool-search-suggestion-action"', searchbar)
        self.assertIn('aria-label=${`搜索 ${item.title}`}', searchbar)
        self.assertIn("item.in_library", searchbar)
        self.assertIn("nastool-search-suggestion-poster", searchbar)
        self.assertIn("nastool-search-suggestion-library-state", searchbar)
        self.assertIn('title="已入库" aria-hidden="true"', searchbar)
        self.assertIn('<path d="M5 12l4 4L19 6"></path>', searchbar)
        self.assertNotIn(">已入库</span>", searchbar)
        self.assertNotIn('<line x1="5" y1="12" x2="19" y2="12"></line>', searchbar)

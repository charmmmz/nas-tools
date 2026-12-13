import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from app.media.for_you import ForYouService, ForYouStore
from app.utils.types import MediaServerType


class MemoryDict:
    def __init__(self):
        self.values = {}

    def get(self, dtype, key):
        return self.values.get((dtype, key), "")

    def set(self, dtype, key, value, note=""):
        self.values[(dtype, key)] = value
        return True

    def delete(self, dtype, key):
        self.values.pop((dtype, key), None)
        return True


class FakeStore:
    def __init__(self, hidden=None):
        self.hidden = set(hidden or [])
        self.cards = {}

    def hidden_keys(self, scope):
        return set(self.hidden)

    def get_card(self, server_type, item_id):
        return self.cards.get((server_type, str(item_id)))

    def set_card(self, server_type, item_id, card):
        self.cards[(server_type, str(item_id))] = dict(card)
        return True

    def hide(self, scope, item_key, section=""):
        self.hidden.add(item_key)
        return "a" * 32

    def undo(self, scope, token):
        return token == "a" * 32


class FakeMediaServer:
    def __init__(self, candidates, history):
        self.candidates = candidates
        self.history = history
        self.calls = []

    @staticmethod
    def get_type():
        return MediaServerType.EMBY

    def get_library_recommendation_data(self, user_id=None, history_limit=50):
        self.calls.append((user_id, history_limit))
        return {
            "candidates": self.candidates,
            "history": self.history
        }

    @staticmethod
    def get_web_item_url(item_id):
        return "https://emby.example/item/%s" % item_id


class FakeMedia:
    @staticmethod
    def get_tmdb_info(mtype, tmdbid):
        return {
            "poster_path": "/poster-%s.jpg" % tmdbid,
            "backdrop_path": "/backdrop-%s.jpg" % tmdbid,
            "vote_average": 8.1
        }

    @staticmethod
    def get_tmdb_trending(mtype, time_window, page=1):
        return [
            {
                "id": 900,
                "tmdbid": 900,
                "title": "本地化标题",
                "original_title": "Original Trending",
                "year": "2026",
                "overview": "Trending overview",
                "image": "https://image.example/poster.jpg",
                "backdrop": "https://image.example/backdrop.jpg",
                "ratings": [{
                    "source": "tmdb",
                    "display": "8.8",
                    "value": 8.8
                }]
            }
        ]


class FakeRanker:
    @staticmethod
    def rank_candidates(candidates, history, seed):
        ranked = []
        for index, item in enumerate(candidates):
            if item.get("played") or not item.get("overview") or not item.get("tmdbid"):
                continue
            value = dict(item)
            value["score"] = 1 - index / 100
            value["reason"] = (
                "继续看完"
                if item.get("playback_position_ticks")
                else "因为你常看科幻片"
            )
            ranked.append(value)
        return ranked


def movie(index, **overrides):
    payload = {
        "id": str(index),
        "title": "本地化电影%s" % index,
        "original_title": "Original Movie %s" % index,
        "year": 2026,
        "overview": "Overview %s" % index,
        "genres": ["Science Fiction"] if index % 2 else ["Crime"],
        "community_rating": 8.5 - index / 100,
        "critic_rating": 80,
        "date_created": "2026-07-%02dT12:00:00Z" % ((index % 26) + 1),
        "tmdbid": str(index),
        "runtime_ticks": 72000000000,
        "played": False,
        "playback_position_ticks": 0,
        "last_played_date": ""
    }
    payload.update(overrides)
    return payload


class ForYouStoreTest(TestCase):
    def test_hide_and_undo_round_trip(self):
        helper = MemoryDict()
        store = ForYouStore(dict_helper=helper, now=lambda: 1000)

        token = store.hide("emby:user-1", "local:42", "top_picks")

        self.assertRegex(token, r"^[a-f0-9]{32}$")
        self.assertEqual(store.hidden_keys("emby:user-1"), {"local:42"})
        self.assertTrue(store.undo("emby:user-1", token))
        self.assertEqual(store.hidden_keys("emby:user-1"), set())

    def test_rejects_invalid_feedback_key(self):
        store = ForYouStore(dict_helper=MemoryDict(), now=lambda: 1000)
        self.assertIsNone(store.hide("emby:user-1", "../movie", "top_picks"))


class ForYouServiceTest(TestCase):
    def service(self, hidden=None):
        candidates = [
            movie(
                1,
                playback_position_ticks=18000000000,
                last_played_date="2026-07-27T08:00:00Z"
            )
        ] + [movie(index) for index in range(2, 42)]
        history = [
            movie(
                100,
                title="本地化锚点",
                original_title="Anchor Original",
                genres=["Science Fiction"],
                played=True
            )
        ]
        server = FakeMediaServer(candidates, history)
        return ForYouService(
            media_server=server,
            media=FakeMedia(),
            store=FakeStore(hidden),
            now=lambda: 1785124800,
            max_workers=1,
            ranker=FakeRanker()
        ), server

    def test_builds_explainable_sections_and_keeps_original_titles(self):
        service, server = self.service()

        result = service.get_page(user_id="user-1", limit=6)

        self.assertEqual(result["code"], 0)
        self.assertTrue(result["personalized"])
        self.assertEqual(server.calls, [("user-1", 100)])
        sections = {section["id"]: section for section in result["sections"]}
        self.assertIn("continue", sections)
        self.assertIn("top_picks", sections)
        self.assertIn("because_watched", sections)
        self.assertIn("recent", sections)
        self.assertIn("high_rated", sections)
        self.assertIn("trending", sections)
        self.assertEqual(
            sections["continue"]["items"][0]["progress_percent"],
            25.0
        )
        self.assertEqual(
            sections["continue"]["items"][0]["backdrop"],
            "/mediaserver/image?item_id=1&image_type=Backdrop"
        )
        self.assertEqual(
            sections["top_picks"]["items"][0]["title"],
            "Original Movie 2"
        )
        self.assertEqual(sections["top_picks"]["items"][0]["display_title"], "本地化电影2")
        self.assertEqual(
            sections["trending"]["items"][0]["title"],
            "Original Trending"
        )
        self.assertIn(
            "Anchor Original",
            sections["because_watched"]["title"]
        )
        self.assertEqual(
            sections["top_picks"]["items"][0]["image"],
            "/mediaserver/image?item_id=2&image_type=Primary"
        )
        self.assertEqual(
            sections["top_picks"]["items"][0]["genres"],
            ["Crime"]
        )
        self.assertEqual(
            sections["top_picks"]["items"][0]["runtime_minutes"],
            120
        )

    def test_library_home_loads_only_resume_and_recent_shelves(self):
        service, _ = self.service()

        full_page = service.get_page(user_id="user-1", limit=6)
        with patch.object(service._media, "get_tmdb_trending") as trending:
            home = service.get_page(user_id="user-1", limit=6, library_home=True)

        self.assertEqual(home["code"], 0)
        self.assertEqual([section["id"] for section in home["sections"]], ["continue", "recent"])
        self.assertEqual(home["sections"], [section for section in full_page["sections"]
                                          if section["id"] in ("continue", "recent")])
        trending.assert_not_called()

    def test_hidden_item_is_removed_from_all_sections(self):
        service, _ = self.service(hidden={"local:2", "tmdb:900"})

        result = service.get_page(user_id="user-1", limit=6)

        keys = {
            item["key"]
            for section in result["sections"]
            for item in section["items"]
        }
        self.assertNotIn("local:2", keys)
        self.assertNotIn("tmdb:900", keys)

    def test_feedback_methods_use_same_user_scope(self):
        store = FakeStore()
        service, _ = self.service()
        service._store = store

        hidden = service.hide("user-1", "local:42", "top_picks")
        undone = service.undo("user-1", hidden["undo_token"])

        self.assertEqual(hidden["code"], 0)
        self.assertEqual(undone["code"], 0)


class ForYouWebContractTest(TestCase):
    def test_mobile_payload_excludes_internal_recommendation_scope(self):
        from web.action import WebAction

        service_result = {
            "code": 0,
            "personalized": True,
            "scope": "emby:user-1",
            "sections": [{
                "id": "top_picks",
                "title": "馆内精选",
                "subtitle": "优先从你的媒体库中挑选",
                "items": []
            }]
        }
        with patch.object(
            WebAction,
            "get_for_you",
            return_value=service_result
        ):
            result = WebAction.get_mobile_for_you({"limit": 6})

        self.assertEqual(result, {
            "code": 0,
            "personalized": True,
            "sections": service_result["sections"]
        })

    def test_mobile_payload_preserves_service_error(self):
        from web.action import WebAction

        service_error = {"code": 1, "msg": "媒体服务器不可用"}
        with patch.object(
            WebAction,
            "get_for_you",
            return_value=service_error
        ):
            result = WebAction.get_mobile_for_you()

        self.assertEqual(result, service_error)

    def test_page_route_actions_navigation_and_loading_shell_exist(self):
        repo = Path(__file__).resolve().parents[1]
        main = (repo / "web/main.py").read_text(encoding="utf-8")
        action = (repo / "web/action.py").read_text(encoding="utf-8")
        apiv1 = (repo / "web/apiv1.py").read_text(encoding="utf-8")
        navbar = (
            repo / "web/static/components/layout/navbar/index.js"
        ).read_text(encoding="utf-8")
        template = (
            repo / "web/templates/discovery/for_you.html"
        ).read_text(encoding="utf-8")

        self.assertIn("@App.route('/for_you'", main)
        self.assertIn("@App.route('/mediaserver/image'", main)
        self.assertIn('"get_for_you": self.get_for_you', action)
        self.assertIn('"get_mobile_for_you": self.get_mobile_for_you', action)
        self.assertIn('"hide_for_you_item": self.hide_for_you_item', action)
        self.assertIn('"undo_for_you_feedback": self.undo_for_you_feedback', action)
        self.assertIn("@mobile.route('/for-you')", apiv1)
        self.assertIn("@mobile.route('/for-you/hide')", apiv1)
        self.assertIn("@mobile.route('/for-you/undo')", apiv1)
        self.assertIn("@mobile.route('/for-you/continue')", apiv1)
        self.assertIn("cmd='get_mobile_for_you'", apiv1)
        self.assertIn("cmd='hide_for_you_item'", apiv1)
        self.assertIn("cmd='undo_for_you_feedback'", apiv1)
        self.assertIn("cmd='add_library_featured_to_continue'", apiv1)
        self.assertIn('name: "为你推荐"', navbar)
        self.assertIn('page: "for_you"', navbar)
        self.assertIn('id="for-you-featured"', template)
        self.assertIn("for-you-section-placeholder", template)
        self.assertIn("for_you_request_featured(offset", template)
        self.assertIn("for_you_prefetch_next_featured(ret)", template)
        self.assertIn("(function init_for_you() {", template)
        self.assertIn("is_active_for_you_instance()", template)
        self.assertLess(
            template.index("(function init_for_you() {"),
            template.index("const FOR_YOU_FEATURED_OFFSET_KEY")
        )
        self.assertLess(
            template.index("const FOR_YOU_FEATURED_OFFSET_KEY"),
            template.index(
                "})();",
                template.index("const FOR_YOU_FEATURED_OFFSET_KEY")
            )
        )
        self.assertIn(
            'document.getElementById("for-you-featured") === for_you_featured_root',
            template
        )
        self.assertIn(
            'document.getElementById("for-you-sections") === for_you_sections_root',
            template
        )
        self.assertIn('ajax_post("get_for_you"', template)
        self.assertIn('data-for-you-action="hide"', template)
        self.assertIn('class="for-you-card-poster" data-for-you-action="detail"', template)
        self.assertNotIn('data-for-you-action="detail">详情</button>', template)
        self.assertIn("rating-imdb.svg", template)
        self.assertIn("for-you-card-action is-icon is-media-server", template)
        self.assertIn("libraryMediaServerBrand(item.media_server)", template)
        self.assertIn("updateLibraryMediaServerLink(mediaControl, mediaButton, data)", template)
        self.assertIn('aria-label="不感兴趣"', template)

"""Private Row 9 bookmarks and a fake Jellyfin shelf. No live server or account."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.models import CONFIGUSERS, DiscoveryOption, ViewingProfile
from app.film_favorites import sync_pending_favorites
from app.mediaserver.client.jellyfin import Jellyfin
from app.viewing_profiles import ViewingProfiles
from tests import test_web_ui as webcase


def film(item="a", kind="Movie", mid="101", selected=True):
    return {"Id": item, "Type": kind, "Name": "Film", "ProviderIds": {"Tmdb": mid},
            "Path": "/private", "UserData": {"IsFavorite": selected, "PlaybackPositionTicks": 275}}


class PersonalFavoritesTest(TestCase):
    def setUp(self):
        self.web = webcase.WebUiTest()
        self.web.setUp()
        self.addCleanup(self.web.doCleanups)
        self.web.login()
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        for table in (DiscoveryOption, ViewingProfile, CONFIGUSERS):
            table.__table__.create(engine)
        self.owner = self.web.user.account_key
        with Session(engine) as db, db.begin():
            db.add(CONFIGUSERS(ACCOUNT_KEY=self.owner, PRIS="探索,我的媒体库"))
        self.profiles = ViewingProfiles(engine)
        self.profiles.kind = "jellyfin"
        self.profiles.users = lambda: {"one": "A", "two": "B"}
        self.profiles.assign(self.owner, "one")
        self.scope = self.profiles.revision(self.owner)

        def mocked(target, **kwargs):
            wrapper = patch(target, **kwargs)
            self.addCleanup(wrapper.stop)
            return wrapper.start()

        mocked("web.backend.discover_pages.ViewingProfiles", return_value=self.profiles)
        mocked("app.film_favorites.ViewingProfiles", return_value=self.profiles)
        self.server = mocked("app.film_favorites.MediaServer").return_value.server
        self.server.server_type = "Jellyfin"
        self.db = mocked("app.film_favorites.MediaDb").return_value
        self.db.film_rows.return_value = [SimpleNamespace(ITEM_ID="a")]
        self.items = []
        self.server.favorite_items.side_effect = self.query
        self.server.set_favorite.side_effect = self.change
        self.payload = {"action": "save", "revision": self.scope, "key": "MOV:101",
                        "card": {"title": "Film", "tmdbid": "101", "type": "MOV"}}
        self.get = lambda: self.web.client.get("/api/web/discover/preferences").get_json()
        self.post = lambda body: self.web.post("discover/preferences", body)

    def query(self, user, ids=None):
        self.assertEqual(user, "one")
        return [r for r in self.items if (r["UserData"]["IsFavorite"] if ids is None else r["Id"] in ids)]

    def change(self, user, item, state):
        self.assertEqual(user, "one")
        next(r for r in self.items if r["Id"] == item)["UserData"]["IsFavorite"] = state

    def test_jellyfin_to_web_and_mobile_including_external_removal(self):
        self.items = [film(), film("b", "Series"), film("c", mid=None), film("d")]
        web = self.get()["saved"]
        self.assertEqual([x["key"] for x in web], ["MOV:101", "TV:101", "local:c"])
        self.assertNotIn("UserData", str(web))
        self.assertNotIn("/private", str(web))
        path = "/api/v1/mobile/companion/favorites"
        headers = {"Authorization": "personal-test"}
        with patch("web.security.token_user", return_value=self.web.user):
            mobile = self.web.client.get(path, headers=headers).get_json()
            self.assertEqual(mobile, {"saved": web, "revision": self.scope})
            self.assertEqual(self.web.client.post(path, headers=headers,
                             json=dict(self.payload, action="layout")).status_code, 400)
            result = self.web.client.post(path, headers=headers, json=dict(self.payload, action="unsave"))
            self.assertEqual([r["key"] for r in result.get_json()["saved"]], ["TV:101", "local:c"])
            self.assertEqual(self.server.set_favorite.call_count, 2)
            self.assertEqual(self.web.client.post(path, headers=headers, json=self.payload).status_code, 200)
        self.server.set_favorite.assert_called_with("one", "a", True)
        self.assertEqual(len(self.get()["saved"]), 3)
        self.change("one", "a", False)
        self.assertNotIn("MOV:101", [r["key"] for r in self.get()["saved"]])
        self.assertEqual(self.server.set_favorite.call_count, 3)

    def test_import_only_visible_exact_matches_once(self):
        self.items = [film(kind="Series", selected=False)]
        self.assertTrue(self.post(self.payload).get_json()["saved"][0]["pending"])
        snapshot = [{"type": "Movie", "id": "a", "tmdbid": "101"}]
        sync_pending_favorites(snapshot)
        self.server.set_favorite.assert_not_called()
        self.items = [film(selected=False)]
        sync_pending_favorites(snapshot)
        self.server.set_favorite.assert_called_once_with("one", "a", True)
        self.assertNotIn("pending", self.get()["saved"][0])
        self.change("one", "a", False)
        sync_pending_favorites(snapshot)
        self.assertEqual(self.get()["saved"], [])
        self.server.set_favorite.assert_called_once()

    def test_cancel_before_import_and_rebinding(self):
        self.assertTrue(self.post(self.payload).get_json()["saved"][0]["pending"])
        self.assertEqual(self.post(dict(self.payload, action="unsave")).get_json()["saved"], [])
        self.items = [film(selected=False)]
        sync_pending_favorites([{"type": "Movie", "id": "a", "tmdbid": "101"}])
        self.profiles.assign(self.owner, "two")
        self.assertEqual(self.post(self.payload).status_code, 409)
        self.server.set_favorite.assert_not_called()

    def test_jellyfin_favorite_before_library_sync_completes_pending_save(self):
        self.assertTrue(self.post(self.payload).get_json()["saved"][0]["pending"])
        self.items = [film()]
        self.assertNotIn("pending", self.get()["saved"][0])
        self.change("one", "a", False)
        sync_pending_favorites([{"type": "Movie", "id": "a", "tmdbid": "101"}])
        self.assertEqual(self.get()["saved"], [])
        self.server.set_favorite.assert_not_called()

    def test_unknown_state_cannot_write_or_create_a_false_local_copy(self):
        self.server.favorite_items.side_effect = TimeoutError
        self.assertIn("favorites_error", self.get())
        self.assertEqual(self.post(self.payload).status_code, 503)
        self.server.favorite_items.side_effect = self.query
        self.items = [film(selected=False)]
        self.server.set_favorite.side_effect = TimeoutError
        self.assertEqual(self.post(self.payload).status_code, 503)
        self.assertEqual(self.get()["saved"], [])

    def test_provider_only_bookmark_stays_local_and_cannot_spoof_a_movie(self):
        data = dict(self.payload, key="TV:BG:101", card={"title": "Show", "type": "TV", "tmdbid": ""})
        card = self.post(data).get_json()["saved"][0]
        self.assertEqual(card["key"], "TV:BG:101")
        self.assertNotIn("pending", card)
        self.assertEqual(self.post(dict(data, key="MOV:101")).status_code, 400)
        self.server.set_favorite.assert_not_called()

    def test_disabled_or_without_rights_never_queries_or_writes_personal_data(self):
        self.web.user.pris = "探索"
        self.assertNotIn("pending", self.post(self.payload).get_json()["saved"][0])
        self.profiles.set_enabled(self.owner, False)
        self.web.user.pris = "我的媒体库,探索"
        self.assertEqual(self.get()["saved"], [])
        self.server.favorite_items.assert_not_called()
        self.server.set_favorite.assert_not_called()


class JellyfinTransportTest(TestCase):
    @patch("app.mediaserver.client.jellyfin.requests.request")
    def test_pagination_and_explicit_user_on_reads_and_writes(self, request):
        client = object.__new__(Jellyfin)
        client._host, client._apikey, client._user = "https://media/", "secret", "admin"
        request.return_value.status_code = 200
        request.return_value.json.side_effect = [
            {"Items": [film()], "TotalRecordCount": 2},
            {"Items": [film("b")], "TotalRecordCount": 2},
            {"IsFavorite": True}, {"IsFavorite": False}, {"IsFavorite": False},
        ]
        self.assertEqual(len(client.favorite_items("viewer")), 2)
        self.assertTrue(request.call_args.kwargs["params"]["IsFavorite"])
        self.assertEqual(request.call_args.kwargs["params"]["StartIndex"], 1)
        client.set_favorite("viewer", "a", True)
        client.set_favorite("viewer", "a", False)
        self.assertEqual(request.call_args.args, ("DELETE", "https://media/UserFavoriteItems/a"))
        with self.assertRaises(RuntimeError):
            client.set_favorite("viewer", "a", True)
        with self.assertRaises(ValueError):
            client.favorite_items("")
        for call in request.call_args_list:
            self.assertEqual(call.kwargs["params"]["UserId"], "viewer")
            self.assertNotIn("secret", str(call.args))
            self.assertFalse(call.kwargs["allow_redirects"])

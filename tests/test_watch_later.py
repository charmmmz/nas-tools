"""Watch Later contract across Web, Companion and the paired Jellyfin plugin."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import requests
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.models import DiscoveryOption, ViewingProfile
from app.viewing_profiles import ViewingProfiles
from app.watch_later import retire_binding, revoke_stale
from config import Config
from tests import test_web_ui as webcase

USER, OTHER = "1" * 32, "2" * 32
MOVIE, SERIES, EPISODE, ENTRY = (c * 32 for c in "abcd")
ROOT = "https://library.invalid/jf"
SERVICE = f"/Row9/WatchLater/v1/users/{USER}"
WEB = "/api/web/watch-later"
MOBILE = "/api/v1/mobile/companion/watch-later"


class WatchLaterTest(TestCase):
    def setUp(self):
        self.web = webcase.WebUiTest()
        self.web.setUp()
        self.addCleanup(self.web.doCleanups)
        self.web.login()
        self.owner = self.web.user.account_key
        self.client = self.web.client
        self.engine = create_engine("sqlite://")
        self.addCleanup(self.engine.dispose)
        for table in (DiscoveryOption, ViewingProfile):
            table.__table__.create(self.engine)

        def start(mock):
            self.addCleanup(mock.stop)
            return mock.start()

        start(patch("app.viewing_profiles._Engine", self.engine))
        start(patch.dict(Config().get_config(), {
            "media": {"media_server": "jellyfin"},
            "jellyfin": {"host": ROOT, "api_key": "test-only-key"},
        }))
        start(patch.object(ViewingProfiles, "users", return_value={USER: "One", OTHER: "Two"}))
        self.profiles = ViewingProfiles()
        self.profiles.assign(self.owner, USER)
        self.rev = self.profiles.revision(self.owner)
        self.http = start(patch("app.watch_later.requests.request", side_effect=self.call))
        self.rows = start(patch("web.backend.discover_pages.MediaDb")).return_value.film_rows
        self.rows.return_value = [
            SimpleNamespace(ITEM_TYPE="Movie", TITLE="Amber", YEAR="2026", TMDBID="101")
        ]
        self.items = []
        self.calls = []
        self.failure = {}
        self.changed = None

    def call(self, method, url, *, headers, params, allow_redirects, timeout):
        self.assertFalse(allow_redirects)
        self.assertTrue(timeout)
        self.assertTrue(url.startswith(ROOT))
        self.assertNotIn("test-only-key", url)
        path = url[len(ROOT):]
        binding = headers.get("X-Row9-Binding")
        self.calls.append((method, path, binding))
        if method in self.failure:
            return self.failure[method]
        if path.startswith("/Shows/"):
            self.assertIsNone(binding)
            self.assertEqual(params["UserId"], USER)
            state = {"Played": False, "PlaybackPositionTicks": 0}
            ep = dict(Type="Episode", Id=EPISODE, SeriesId=SERIES, ParentIndexNumber=1,
                      IndexNumber=2, Name="Two", UserData=state, Path="/private")
            return Mock(status_code=200, json=lambda: {"Items": [
                ep, dict(ep, IsMissing=True), dict(ep, LocationType="Virtual"), dict(ep, SeriesId=MOVIE)
            ], "TotalRecordCount": 4})
        self.assertRegex(binding, "^[0-9a-f]{64}$")
        self.assertNotEqual(binding, self.rev)
        if method == "GET":
            return Mock(status_code=200, json=lambda: {"Items": list(self.items)})
        if method == "PUT":
            fresh = not self.items
            if fresh:
                row = dict(Id=ENTRY, Item=path.split("/")[-1], Type="Movie", Title="Amber", Path="/private")
                if row["Item"] == EPISODE:
                    row.update(Type="Episode", SeriesId=SERIES, Season=1, Episode=2)
                self.items.append(row)
            if self.changed:
                self.changed()
            return Mock(status_code=200, json=lambda: dict(self.items[0], Added=fresh))
        self.assertEqual(method, "DELETE")
        self.items.clear()
        return Mock(status_code=204)

    def read(self):
        response = self.client.get(WEB)
        self.assertEqual(response.status_code, 200, response.data)
        return response.get_json()

    def change(self, action="add", mode="plugin", item=MOVIE, **params):
        body = dict(action=action, mode=mode, revision=self.rev, **params)
        if action != "preference":
            body["item_id"] = item
        return self.web.post("watch-later", body)

    def test_shared_preference_and_one_time_local_override(self):
        self.assertEqual(self.read()["mode"], "local")
        with patch("web.security.token_user", return_value=self.web.user):
            saved = self.client.post(MOBILE, headers={"Authorization": "personal-test"},
                                     json=dict(action="preference", mode="plugin", revision=self.rev))
            self.assertEqual(saved.status_code, 200)
        self.assertEqual(self.read()["mode"], "plugin")
        once = self.change(mode="local").get_json()
        self.assertEqual(once["mode"], "plugin")
        self.assertEqual(once["items"][0]["mode"], "local")
        self.assertFalse(self.items)
        self.web.user.account_key = "user2"
        self.web.login()
        self.profiles.assign("user2", OTHER)
        other = self.read()
        self.assertEqual((other["name"], other["mode"], other["items"]), ("Two", "local", []))
        self.assertEqual(self.change().status_code, 409)

    def test_only_bound_user_no_implicit_or_client_identity(self):
        self.assertEqual(self.web.post("watch-later", {}, csrf="wrong").status_code, 403)
        self.assertEqual(self.client.get(MOBILE).get_json()["error"], "invalid_session")
        with patch("web.security.is_api_key_authorized", return_value=True):
            self.assertEqual(self.client.get(MOBILE, headers={"Authorization": "shared"}).status_code, 401)
        for extra in ({"user": OTHER}, {"entry_id": ENTRY}, {"progress": 10}, {"item": "../x"}):
            self.assertEqual(self.change(**extra).status_code, 400)
        self.web.user.pris = "探索"
        self.assertEqual(self.client.get(WEB).status_code, 403)
        self.web.user.pris = "探索,我的媒体库"
        self.profiles.assign(self.owner, "")
        self.assertFalse(self.read()["enabled"])
        self.assertEqual(self.change().status_code, 409)
        self.http.assert_not_called()

    def test_add_is_idempotent_and_undo_targets_the_exact_entry(self):
        state = self.change().get_json()
        self.assertTrue(state["added"])
        self.assertNotIn("/private", str(state))
        self.assertNotIn("test-only-key", str(state))
        self.assertNotIn(self.calls[0][2], str(state))
        self.assertEqual(self.calls[1][:2], ("PUT", SERVICE + "/items/" + MOVIE))
        again = self.change().get_json()
        self.assertFalse(again["added"])
        self.assertEqual(state["items"], again["items"])
        self.assertEqual(self.change("remove", entry_id=EPISODE).status_code, 409)
        self.assertEqual(self.change("remove", item=SERIES, entry_id=ENTRY).status_code, 409)
        self.assertEqual(self.change("remove", entry_id=ENTRY).get_json()["items"], [])
        self.assertEqual(self.calls[-1][:2], ("DELETE", SERVICE + "/items/" + ENTRY))

    def test_offline_or_unpaired_does_not_fall_back(self):
        self.change("preference")
        self.failure["GET"] = Mock(status_code=403)
        state = self.read()
        self.assertFalse(state["available"])
        self.assertTrue(state["reason"])
        self.assertEqual(state["mode"], "plugin")
        self.assertEqual(self.change().status_code, 503)
        self.assertEqual(self.read()["items"], [])
        self.assertEqual(self.change(mode="local").status_code, 200)
        self.http.side_effect = requests.Timeout("test-only-key")
        state = self.read()
        self.assertFalse(state["available"])
        self.assertNotIn("test-only-key", str(state))
        self.assertEqual(state["items"][0]["mode"], "local")

    def test_transfer_from_existing_queue_keeps_source_on_failure(self):
        self.change(mode="local")
        original = self.read()["items"][0]["entry_id"]
        self.failure["PUT"] = Mock(status_code=409, json=lambda: {"Status": "inProgress"})
        self.assertEqual(self.change(move_entry_id=original).status_code, 409)
        self.assertEqual(self.read()["items"][0]["entry_id"], original)
        self.failure.clear()
        self.assertEqual(self.change(item=SERIES, move_entry_id=original).status_code, 409)
        self.assertEqual(self.change("remove", mode="local", entry_id=original).status_code, 200)
        new = self.change(mode="local").get_json()["items"][0]["entry_id"]
        self.assertNotEqual(new, original)
        self.assertEqual(self.change(move_entry_id=original).status_code, 409)
        result = self.change(move_entry_id=new).get_json()
        self.assertEqual([item["mode"] for item in result["items"]], ["plugin"])
        self.assertEqual(result["mode"], "local")

    def test_series_transfer_requires_explicit_episode_of_that_series(self):
        self.rows.return_value[0].ITEM_TYPE = "Series"
        local = self.change(mode="local", item=SERIES).get_json()["items"][0]
        query = WEB + "/episodes?item_id=" + SERIES
        self.assertEqual(self.client.get(query).status_code, 409)
        episodes = self.client.get(query + "&revision=" + self.rev).get_json()["items"]
        self.assertEqual([e["item_id"] for e in episodes], [EPISODE])
        self.assertNotIn("/private", str(episodes))
        self.assertEqual(self.change(item=MOVIE, move_entry_id=local["entry_id"]).status_code, 409)
        state = self.change(item=EPISODE, move_entry_id=local["entry_id"]).get_json()
        mark, = state["items"]
        self.assertEqual((mark["series_id"], mark["item_id"], mark["episode"]), (SERIES, EPISODE, 2))

    def test_disable_while_offline_retries_without_replaying_add(self):
        self.change("preference")
        self.change()
        binding = self.calls[-1][2]
        self.failure["DELETE"] = Mock(status_code=503)
        response = self.web.post("viewing", {"enabled": False}).get_json()
        self.assertTrue(response["warning"])
        self.assertFalse(response["enabled"])
        self.failure.clear()
        self.assertFalse(self.read()["enabled"])
        self.assertEqual(self.calls[-1], ("DELETE", SERVICE + "/binding", binding))
        count = len(self.calls)
        self.read()
        self.assertEqual(len(self.calls), count)
        self.web.post("viewing", {"enabled": True})
        state = self.read()
        self.assertEqual((state["mode"], state["items"]), ("local", []))
        self.assertNotEqual(self.calls[-1][2], binding)
        self.assertEqual(self.change().status_code, 409)

    def test_rebind_during_put_keeps_old_results_out_of_response(self):
        self.changed = lambda: self.profiles.assign(self.owner, OTHER)
        response = self.change()
        self.assertEqual(response.status_code, 409)
        self.assertNotIn("Amber", str(response.get_json()))
        self.assertTrue(revoke_stale(self.profiles))
        self.assertEqual(self.calls[-1][:2], ("DELETE", SERVICE + "/binding"))
        self.assertEqual(self.read()["name"], "Two")

    def test_rights_changed_only_retires_bridge(self):
        self.change(mode="local")
        self.change()
        binding = self.calls[-1][2]
        with Session(self.engine) as db, db.begin():
            retire_binding(db, self.owner)
        self.assertTrue(revoke_stale(self.profiles))
        self.assertEqual(self.calls[-1], ("DELETE", SERVICE + "/binding", binding))
        state = self.read()
        self.assertNotEqual(self.calls[-1][2], binding)
        self.assertEqual(state["revision"], self.rev)
        self.assertEqual([i["mode"] for i in state["items"]], ["local"])

    def test_library_choice_does_not_guess_edition(self):
        with patch("web.backend.film_detail.MediaServer") as media, patch("web.backend.film_detail.MediaDb") as db:
            media.return_value.get_type.return_value.value = "Jellyfin"
            media.return_value.get_iteminfo.return_value = {}
            media.return_value.get_web_item_url.return_value = ""
            db.return_value.film_rows.return_value = [SimpleNamespace(ITEM_ID=MOVIE, PATH=None)]
            url = "/api/web/films/MOV/101/library"
            self.assertEqual(self.client.get(url).json["item_id"], MOVIE)
            self.assertFalse(self.client.get(url + "?item=" + OTHER).json["item_id"])
            db.return_value.film_rows.return_value.append(SimpleNamespace(ITEM_ID=OTHER, PATH=None))
            self.assertFalse(self.client.get(url).json["item_id"])
            self.assertEqual(self.client.get(url + "?item=" + OTHER).json["item_id"], OTHER)

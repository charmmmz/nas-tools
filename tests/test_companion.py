"""Native views use account tokens, independent of a browser login on the same host."""
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from sqlalchemy import create_engine

from app.activity import ActivityLog
from app.db.models import Base
from web.backend.companion import download_locations, shelf_spec
from web.backend.user import User
from web.main import App


class CompanionTest(TestCase):
    prefix = "/api/v1/mobile/companion/"
    headers = {"Authorization": "personal-test"}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        engine = create_engine("sqlite:///" + str(Path(folder.name) / "events.db"))
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.store = ActivityLog(engine)
        self.user = User({"id": 42, "name": "viewer", "account_key": "viewer",
                          "pris": "下载管理,我的媒体库,资源搜索"})
        for mock in (patch("app.activity._Engine", engine),
                     patch("web.security.is_api_key_authorized", side_effect=lambda t: t == "shared"),
                     patch("web.security.token_user", side_effect=lambda t: self.user if t == "personal-test" else None)):
            mock.start()
            self.addCleanup(mock.stop)
        self.client = App.test_client()

    def test_session_and_shared_key_do_not_replace_account(self):
        with self.client.session_transaction() as session:
            session["_user_id"] = 42
            session["account_key"] = "viewer"
        for token in ("", "shared"):
            response = self.client.get(self.prefix + "activity", headers={"Authorization": token})
            self.assertNotIn("items", response.json)
        response = self.client.get(self.prefix + "films/MOV/1/subscriptions", headers=self.headers)
        self.assertEqual(response.status_code, 403)
        response = self.client.post(self.prefix + "activity/action", headers=self.headers, json={
            "id": 1, "revision": 1, "operation": "keep"})
        self.assertEqual(response.status_code, 403)

    def test_read_all_is_scoped_and_reversible(self):
        for owner in ("viewer", "other"):
            self.store.create(owner, {"title": owner, "subscription": True})
        inbox = self.client.get(self.prefix + "activity", headers=self.headers).json
        self.assertEqual([row["title"] for row in inbox["items"]], ["viewer"])
        self.assertEqual(inbox["unread"], 1)
        url = self.prefix + "activity/read"
        result = self.client.post(url, headers=self.headers, json={"operation": "all", "revision": inbox["revision"]})
        self.assertEqual(self.store.inbox("viewer", False)["unread"], 0)
        self.assertEqual(self.store.inbox("other", False)["unread"], 1)
        self.client.post(url, headers=self.headers, json={"operation": "undo", "batch": result.json["batch"]})
        self.assertEqual(self.store.inbox("viewer", False)["unread"], 1)
        self.assertEqual(self.client.post(url, headers=self.headers, data={}).status_code, 400)

    def test_search_does_not_mix_accounts_or_types(self):
        for owner, kind, resolution in (("viewer", "MOV", "4K"), ("other", "MOV", "720p"), ("viewer", "TV", "8K")):
            self.store.create(owner, {"tmdbid": "91", "type": kind, "title": "A", "subscription": True,
                                      "resolution": resolution})
        rows = [{"tmdbid": "91", "type": "MOV", "title": "A"}, {"tmdbid": "92", "type": "MOV", "title": "A"}]
        with patch("web.ui.search_films", return_value=(rows, False)), patch("web.ui.add_library"):
            result = self.client.get(self.prefix + "films?q=A&source=tmdb", headers=self.headers).json
        self.assertEqual(result["items"][0]["task"]["resolution"], "4K")
        self.assertNotIn("task", result["items"][1])
        self.assertNotIn("local", result["items"][0])

    def test_shelf_never_infers_specs_from_parent(self):
        item = SimpleNamespace(ITEM_TYPE="Movie", PATH="/4K.HDR/Arrival.1080p.mkv")
        self.assertEqual(shelf_spec(item), {"resolution": "1080p", "effect": ""})
        item.PATH = "/Movies/A.2160p.HDR10.mkv"
        self.assertEqual(shelf_spec(item), {"resolution": "4K", "effect": "HDR10"})
        item.PATH = "/Movies/A.2160p.HDR10.TrueHD.Atmos.mkv"
        self.assertEqual(shelf_spec(item), {"resolution": "4K", "effect": "HDR10"})

    def test_online_match_and_legacy_shelf_use_the_same_movie_version(self):
        movie = SimpleNamespace(ID=7, ITEM_TYPE="Movie", TMDBID="5", ITEM_ID="local", PATH="/private",
                                SHELF_SPECS=json.dumps([
                                    dict(resolution="4K", effect="vision", enhanced=True, sound="atmos", carrier="ddp"),
                                    dict(resolution="1080p", effect="hdr", sound="thd", carrier="thd"),
                                ]))
        expected = dict(resolution="4K", effect="DV", enhanced=True, sound="atmos", carrier="ddp")
        self.assertEqual(shelf_spec(movie), expected)
        rows = [dict(key="MOV:5", type="MOV", tmdbid="5", title="A", original_title="", year="2024")]
        with patch("web.ui.search_films", return_value=(rows, False)), patch("web.backend.film_search.MediaServer") as media, \
                patch("web.backend.film_search.MediaDb") as db:
            media.return_value.get_type.return_value.value = "Jellyfin"
            media.return_value.get_web_item_url.return_value = ""
            db.return_value.search_candidates.return_value = [movie]
            result = self.client.get("/api/v1/search/films?scope=online&source=tmdb&q=A", headers=self.headers)
        self.assertEqual(result.status_code, 200)
        item = result.json["items"][0]
        self.assertEqual({k: item[k] for k in expected}, expected)
        self.assertNotIn("private", result.text)

    def test_shelf_returns_only_catalog_and_held_specs(self):
        movie = SimpleNamespace(ID=2, ITEM_ID="held", TITLE="A", ORGIN_TITLE="A", YEAR=2020,
                                TMDBID="8", ITEM_TYPE="Movie", LIBRARY="Films", PATH="/private/A.4K.SDR.mkv")
        self.store.create("viewer", {"type": "MOV", "tmdbid": "8", "title": "A", "subscription": True})
        with patch("web.ui.MediaServer") as media, patch("web.ui.MediaDb") as db:
            media.return_value.get_type.return_value.value = "Jellyfin"
            media.return_value.get_web_item_url.return_value = ""
            db.return_value.list_synced_items.return_value = ([movie], 1)
            response = self.client.get(self.prefix + "library", headers=self.headers)
        item = response.json["items"][0]
        self.assertEqual((item["resolution"], item["effect"]), ("4K", "SDR"))
        self.assertNotIn("private", response.text)
        self.assertNotIn("task", item)
        self.assertNotIn("subscriptions", item)

    def test_web_and_mobile_write_paths_are_separate(self):
        url = "activity/read"
        payload = {"operation": "all", "revision": 4}
        self.assertEqual(self.client.post("/api/web/" + url, headers=self.headers, json=payload).status_code, 401)
        self.assertNotEqual(self.client.get(self.prefix + url, headers=self.headers).status_code, 200)

    def test_download_locations_only_stat_the_configured_mapping(self):
        client = SimpleNamespace(get_download_dirs=lambda: ["/qb", "/missing"],
                                 get_download_visit_dir=lambda path: "/vol/local" if path == "/qb" else "")
        with patch("web.backend.companion.os.path.isdir", return_value=True), \
                patch("web.backend.companion.disk_usage", return_value=SimpleNamespace(free=500)) as usage:
            result = download_locations(client)
        usage.assert_called_once_with("/vol/local")
        self.assertEqual(result["locations"], [{"path": "/missing", "free": None}, {"path": "/qb", "free": 500}])

    @patch("web.backend.discover_pages.Media")
    def test_profile_only_uses_the_personal_explore_session(self, media):
        url = self.prefix + "discover/people/45/profile"
        self.assertTrue(self.client.get(self.prefix + "capabilities", headers=self.headers).json["personProfile"])
        self.assertEqual(self.client.get(url, headers=self.headers).status_code, 403)
        self.user.pris = "探索"
        for token in ("", "shared"):
            self.assertNotIn("biography", self.client.get(url, headers={"Authorization": token}).json)
        media.assert_not_called()
        media.return_value.person.details.return_value = {"id": 45, "biography": "Biography"}
        self.assertEqual(self.client.get(url, headers=self.headers).json,
                         {"id": "45", "biography": "Biography", "image": ""})

    @patch("web.backend.discover_pages.Media")
    def test_filmography_requires_personal_explore_access_and_pages_by_kind(self, media):
        url = self.prefix + "discover/people/45"
        self.assertTrue(self.client.get(self.prefix + "capabilities", headers=self.headers).json["filmography"])
        self.assertEqual(self.client.get(url, headers=self.headers).status_code, 403)
        self.user.pris = "探索"
        for token in ("", "shared"):
            self.assertNotIn("items", self.client.get(url, headers={"Authorization": token}).json)
        for path in ("0", "name", "45?kind=all", "45?page=0", "45?page=501"):
            self.assertEqual(self.client.get(self.prefix + "discover/people/" + path,
                                             headers=self.headers).status_code, 400)
        media.assert_not_called()
        credits = media.return_value.person.combined_credits
        credits.return_value = {
            "cast": [{"id": i, "title": f"Movie {i}", "media_type": "movie", "character": "Lead",
                      "release_date": f"{2000+i}-01-01"} for i in range(1, 21)] + [
                {"id": 20, "name": "Show", "media_type": "tv", "character": "Guest", "first_air_date": "2024-01-01"},
            ],
            "crew": [{"id": 20, "title": "Movie 20", "media_type": "movie", "job": "Producer"},
                     {"id": 21, "title": "Earlier", "media_type": "movie", "job": "Director", "release_date": "1995"}],
        }
        movies = self.client.get(url + "?kind=MOV&page=1", headers=self.headers).json
        self.assertEqual(len(movies["items"]), 20)
        self.assertTrue(movies["more"])
        self.assertEqual(movies["items"][0]["role"], "Lead")
        self.assertEqual(movies["items"][0]["key"], "MOV:20")
        last = self.client.get(url + "?kind=MOV&page=2", headers=self.headers).json
        self.assertFalse(last["more"])
        self.assertEqual([(f["key"], f["role"]) for f in last["items"]], [("MOV:21", "Director")])
        tv = self.client.get(url + "?kind=TV", headers=self.headers).json
        self.assertEqual([(f["key"], f["year"], f["role"]) for f in tv["items"]], [("TV:20", "2024", "Guest")])
        credits.assert_called_with(person_id="45")
        credits.side_effect = TimeoutError
        self.assertEqual(self.client.get(url, headers=self.headers).status_code, 503)

    def test_capabilities_and_location_access_ignore_cookies(self):
        capabilities = self.client.get(self.prefix + "capabilities", headers=self.headers)
        self.assertEqual(capabilities.json["permissions"], sorted(self.user.pris.split(",")))
        self.assertIn("no-store", capabilities.headers["Cache-Control"])
        with patch("web.ui.Downloader") as downloader:
            downloader.return_value.get_download_dirs.return_value = []
            response = self.client.get(self.prefix + "locations", headers=self.headers)
            self.assertEqual(response.json, {"locations": []})
            self.user.pris = "资源搜索"
            self.assertEqual(self.client.get(self.prefix + "locations", headers=self.headers).status_code, 403)

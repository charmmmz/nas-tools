"""Classic addresses are bookmarks only. A link never authorizes an operation."""

from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from web.backend.user import User
from web.main import App


class WebBookmarks(TestCase):
    def setUp(self):
        self.user = User({"id": 71, "account_key": "reader-71", "name": "reader", "pris": "探索"})
        users = patch("web.main.User")
        self.addCleanup(users.stop)
        loader = users.start().return_value
        loader.get.return_value = loader.get_user.return_value = self.user
        self.client = App.test_client()

    def login(self):
        with self.client.session_transaction() as sess:
            sess["_user_id"] = self.user.id
            sess["account_key"] = self.user.account_key

    def test_all_dashboard_urls_are_bookmarks_with_and_without_login(self):
        destinations = {
            "index": "", "for_you": "/discover", "search": "/resources",
            "recommend": "/discover", "discovery_person": "/discover", "media_detail": "",
            "ranking": "/discover?tab=ranking", "bangumi": "/discover?tab=sources&source=bangumi",
            "movie_rss": "/subscriptions", "tv_rss": "/subscriptions",
            "rss_history": "/subscriptions?tab=history", "rss_calendar": "/following?calendar=1",
            "user_rss": "/subscriptions?tab=feeds", "rss_parser": "/subscriptions?tab=feeds",
            "resources": "/manage?item=sitelist", "downloading": "/activity?tools=1&view=queue",
            "downloaded": "/activity?tools=1&view=history&history=submitted", "service": "/operations?tab=schedule",
            "history": "/files?tab=history", "unidentification": "/activity?tab=issues",
            "mediafile": "/files", "library_subtitles": "/library", "viewing": "/profile",
        }
        for source in ("tmdb", "douban"):
            for section, kind in (("movie", "MOV"), ("tv", "TV")):
                destinations[f"{source}_{section}"] = f"/discover?tab=sources&source={source}&kind={kind}"
        for name in (
            "site sitelist statistics brushtask userdownloader torrent_remove tmdbcache basic customwords "
            "directorysync douban trakt mdblist downloader download_setting indexer library mediaserver "
            "notification subtitle users filterrule"
        ).split():
            destinations[name] = "/manage?item=" + name
        anonymous = App.test_client()
        self.user.id = 0
        self.login()
        for name, route in destinations.items():
            with self.subTest(name=name):
                link = "/" + name
                expected = "/ui/" + ("#" + route if route else "")
                first = anonymous.get(link)
                self.assertEqual(first.status_code, 302)
                self.assertEqual(parse_qs(urlsplit(first.location).query), {"next": [link]})
                for r in (self.client.get(link), self.client.get(first.location)):
                    self.assertEqual(r.status_code, 302)
                    self.assertEqual(r.location, expected)
                    self.assertIn("no-store", r.cache_control)
        self.assertEqual(self.client.get("/unknown-dashboard").status_code, 404)

    def test_restricted_settings_reject_bookmarks_and_api_calls(self):
        self.login()
        for path in ("users", "mediaserver", "basic", "trakt"):
            for link in ("/" + path, "/?next=" + path, "/api/web/manage/" + path):
                with self.subTest(link=link):
                    self.assertEqual(self.client.get(link).status_code, 403)
        self.assertEqual(self.client.get("/api/web/downloads/manager").status_code, 403)

    def test_unauthenticated_bookmark_survives_password_login(self):
        first = self.client.get("/search?sid=abc-123&pick=32")
        target = parse_qs(urlsplit(first.location).query)["next"][0]
        with patch("web.main.get_login_wallpaper", return_value=None):
            login = self.client.get(first.location)
        self.assertIn('name="next" value="search?sid=abc-123&amp;pick=32"', login.text)
        with patch.object(self.user, "verify_password", return_value=True):
            result = self.client.post("/", data={"username": "reader", "password": "test", "next": target})
        self.assertEqual(result.location, "/ui/#/resources/abc-123?view=download&pick=32")
        self.assertEqual(self.client.get("/api/web/searches/abc-123").status_code, 403)

    def test_only_safe_page_state_survives_both_kinds_of_bookmark(self):
        self.login()
        partial = self.client.get("/?next=media_detail?type=TV&id=56&password=private")
        self.assertEqual(partial.location, "/ui/#/?film=56&kind=TV")
        cases = {
            "ranking?tab=upnext": "/discover?tab=upcoming",
            "search?sid=history-47_1&pick=2": "/resources/history-47_1?view=download&pick=2",
            "search?search_id=../users&pick=12": "/resources",
            "search?page=7&token=hidden": "/resources?page=7",
            "search?search_id=row&pick=oops": "/resources/row",
            "media_detail?type=TV&id=56&library_item=secret": "/?film=56&kind=TV",
            "media_detail?type=MOV&id=DB:77": "/?film=DB%3A77&kind=MOV",
            "unidentification?focus=1&preview=secret&path=private": "/activity?tab=issues",
            "recommend?type=TRAKT&subtype=show": "/discover?tab=sources&source=trakt&kind=TV",
            "recommend?type=SEARCH&keyword=A%26B&source=DOUBAN": "/search?source=douban&q=A%26B",
            "site?edit=1&password=secret": "/manage?item=site",
        }
        for name, route in cases.items():
            with self.subTest(name=name):
                link = "/ui/#" + route
                self.assertEqual(self.client.get("/" + name).location, link)
                self.assertEqual(self.client.get("/", query_string={"next": name}).location, link)

    def test_unknown_targets_and_external_redirects_use_authorized_home(self):
        self.login()
        for target in ("", "index", "ui/", "/ui/", "//evil.invalid", r"/\evil.invalid", "https://evil.invalid",
                       "/do?cmd=logout", "ui/#/admin", "media_detail?id=../", "classic", "users/../do"):
            with self.subTest(target=target):
                self.assertEqual(self.client.get("/", query_string={"next": target}).location, "/ui/")

    def test_post_to_retired_page_does_not_replay_body_or_trigger_actions(self):
        self.login()
        with patch("web.main.WebAction") as action:
            response = self.client.post("/downloading", data={"cmd": "remove", "id": "sensitive"})
            self.assertEqual(response.status_code, 303)
            self.assertEqual(response.location, "/ui/#/activity?tools=1&view=queue")
            action.assert_not_called()

    def test_server_rendered_access_error_has_protected_sign_out(self):
        self.user.pris = ""
        self.login()
        self.assertEqual(self.client.get("/").location, "/ui/")
        page = self.client.get("/ui/")
        self.assertEqual(page.status_code, 403)
        self.assertNotIn("data-session", page.text)
        with self.client.session_transaction() as sess:
            csrf = sess["_ui_csrf"]
        self.assertIn(f'name="csrf" value="{csrf}"', page.text)
        self.assertEqual(self.client.get("/logout").status_code, 405)
        self.assertEqual(self.client.post("/logout", data={"csrf": "stale"}).status_code, 403)
        response = self.client.post("/logout", data={"csrf": csrf})
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.location, "/")
        self.assertEqual(self.client.get("/api/web/account-version").status_code, 401)

    def test_vue_sources_do_not_offer_the_retired_shell(self):
        root = Path(__file__).resolve().parents[1] / "frontend/src"
        for path in root.rglob("*"):
            if path.suffix in (".ts", ".vue"):
                self.assertNotRegex(path.read_text(), r"返回原版|原版入口|体验新版|/\?next=|\bclassic\(", path)

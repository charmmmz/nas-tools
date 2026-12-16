"""Owner-bound resource replays, direct indexer lookup and version upgrade inputs."""
from unittest import TestCase
from unittest.mock import patch

from app.db.models import SEARCHRESULTINFO
from app.media.meta import MetaVideo
from app.search_result_scope import finish_search_task
from app.utils.types import MediaType
from tests import test_account_isolation
from web.backend.search_torrents import search_medias_for_web


class ResourcePages(TestCase):
    def setUp(self):
        fx = self.fx = test_account_isolation.AccountIsolation()
        self.addCleanup(fx.doCleanups)
        fx.setUp()
        fx.config["pt"] = {"search_indexer": "jackett", "api_key": "hidden"}

    @patch("web.action.ThreadHelper")
    def test_active_searches_follow_the_account_across_web_and_mobile(self, threads):
        fx = self.fx
        token = {"Authorization": fx.token("viewer")}
        web = "/api/web/search-tasks"
        mobile = "/api/v1/mobile/companion/"
        first = fx.post(fx.viewer, "searches/release", keyword="Example 2024").json["search_id"]
        self.addCleanup(finish_search_task, first, owner=fx.b.account_key)
        response = fx.viewer.post(mobile + "searches", headers=token,
                                  json={"type": "TV", "id": "95", "title": "Show", "season": 2})
        self.assertEqual(response.status_code, 200)
        second = response.json["search_id"]
        self.addCleanup(finish_search_task, second, owner=fx.b.account_key)
        rows = fx.viewer.get(web).json["items"]
        self.assertEqual([(item["search_id"], item["title"]) for item in rows],
                         [(second, "Show 第2季"), (first, "Example 2024")])
        self.assertEqual(set(rows[0]), {"search_id", "title", "started_at"})
        self.assertEqual(fx.admin.get(web + "?owner=" + fx.b.account_key).json["items"], [])
        self.assertEqual(fx.admin.get(mobile + "search-tasks", headers=token).json["items"], rows)
        self.assertNotIn("items", fx.viewer.get(mobile + "search-tasks").json)
        finish_search_task(first, code=-1, owner=fx.b.account_key)
        self.assertEqual(fx.viewer.get(web).json["items"], [rows[0]])
        finish_search_task(second, owner=fx.b.account_key)
        self.assertEqual(fx.admin.get(mobile + "search-tasks", headers=token).json["items"], [])
        self.assertEqual(threads.return_value.start_thread.call_count, 2)

    @patch("web.action.ThreadHelper")
    def test_raw_search_uses_full_release_not_submitted_owner_or_flags(self, threads):
        fx = self.fx
        word = "A Title 2024 S01E02 2160p.TrueHD-Orbit"
        path = "searches/release"
        self.assertEqual(fx.viewer.post("/api/web/" + path, json={"keyword": word}).status_code, 403)
        for invalid in (" ", {}, "word\nmore", "a" * 251):
            self.assertEqual(fx.post(fx.viewer, path, keyword=invalid).status_code, 400)
        response = fx.post(fx.viewer, path, keyword="  " + word, owner="not-mine", tmdbid="123", filters={})
        self.assertEqual(response.status_code, 200)
        args = threads.return_value.start_thread.call_args.args[1]
        self.assertEqual(args, (response.json["search_id"], word, False, {"release_name": True},
                                None, None, fx.b.account_key))
        with patch("web.backend.search_torrents.Searcher") as indexer, \
                patch("web.backend.search_torrents.Media") as media, \
                patch("web.backend.search_torrents.ProgressHelper"):
            indexer.return_value.search_medias.return_value = []
            code, _, key = search_medias_for_web(*args[1:-1], args[0], owner=args[-1])
            self.assertEqual(code, 1)
            self.assertEqual(indexer.return_value.search_medias.call_args.kwargs["key_word"], word)
            media.assert_not_called()
        history = fx.viewer.get("/api/web/searches")
        self.assertEqual(history.json["indexer"], "Jackett")
        self.assertEqual(history.json["items"][0]["keyword"], word)
        self.assertNotIn("hidden", history.text)
        self.assertEqual(fx.post(fx.viewer, "searches/" + key + "/repeat").status_code, 200)
        self.assertEqual(threads.return_value.start_thread.call_args.args[1][1:], args[1:])

    @patch("web.action.ThreadHelper")
    def test_direct_results_keep_episode_and_promotion_without_replacing_title_query(self, threads):
        fx = self.fx
        owner = fx.b.account_key
        word = "Example.S01E03.2160p.HEVC.DDP5.1.REMUX-Orbit"
        item = MetaVideo(word)
        item.tmdb_id = "789"
        item.set_torrent_info(site="one", enclosure="private-link", download_volume_factor=0,
                              size=40 * 1024 ** 3, seeders=24)
        fx.sessions.add(SEARCHRESULTINFO(OWNER_KEY=owner, SEARCH_ID="film", TMDBID="789",
                                         TITLE="Example", TYPE="TV", ES_STRING="S01 E03",
                                         SEARCH_KEY="tmdb:TV:789", TORRENT_NAME="existing"))
        fx.sessions.commit()
        key = fx.post(fx.viewer, "searches/release", keyword=word).json["search_id"]
        with patch("web.backend.search_torrents.Searcher") as indexer, \
                patch("web.backend.search_torrents.ProgressHelper"):
            indexer.return_value.search_medias.return_value = [item]
            worker, args = threads.return_value.start_thread.call_args.args
            worker(*args)
        result = fx.viewer.get("/api/web/searches/" + key)
        self.assertNotIn("private-link", result.text)
        self.assertTrue(result.json["by_name"])
        self.assertEqual(result.json["keyword"], word)
        row = result.json["items"][0]
        self.assertEqual((row["episode"], row["downloadvalue"], row["available"]), ("S01 E03", 0, True))
        self.assertFalse(fx.viewer.get("/api/web/searches/film").json["expired"])
        self.assertTrue(fx.post(fx.viewer, "searches/" + key + "/delete").json["deleted"])
        self.assertIsNone(fx.viewer.get("/api/web/searches/" + key).json["keyword"])

    @patch("web.action.ThreadHelper")
    def test_stop_discards_late_results_without_touching_previous_search(self, threads):
        fx = self.fx
        word = "Example 2024 2160p"
        response = fx.post(fx.viewer, "searches/release", keyword=word)
        args = threads.return_value.start_thread.call_args.args[1]
        key = response.json["search_id"]
        path = "searches/" + key

        def in_progress(**_):
            self.assertTrue(fx.viewer.get("/api/web/" + path).json["can_stop"])
            self.assertEqual(fx.post(fx.admin, path + "/stop").status_code, 409)
            self.assertTrue(fx.post(fx.viewer, path + "/stop").json["stopped"])
            self.assertNotIn(key, [t["search_id"] for t in fx.viewer.get("/api/web/search-tasks").json["items"]])
            return []

        with patch("web.backend.search_torrents.Searcher") as indexer, \
                patch("web.backend.search_torrents.DbHelper") as db, \
                patch("web.backend.search_torrents.ProgressHelper"):
            indexer.return_value.search_medias.side_effect = in_progress
            code, *_ = search_medias_for_web(*args[1:-1], args[0], owner=args[-1])
            self.assertEqual(code, -2)
            db.assert_not_called()
        self.assertTrue(fx.viewer.get("/api/web/" + path).json["stopped"])
        self.assertEqual(fx.post(fx.viewer, path + "/stop").status_code, 409)

    @patch("web.action.ThreadHelper")
    def test_replay_and_delete_use_only_saved_criteria_for_the_current_account(self, threads):
        fx = self.fx
        word = "Example 第1季 第2集"
        fx.db.insert_search_history_marker("Example", "saved", owner=fx.b.account_key,
                                          search_meta={"search_word": word, "media_type": "TV",
                                                       "tmdbid": "789", "result_status": "no_result"})
        self.assertFalse(fx.viewer.get("/api/web/searches/saved").json["expired"])
        self.assertTrue(fx.admin.get("/api/web/searches/saved").json["expired"])
        for action in ("repeat", "delete"):
            path = "searches/saved/" + action
            self.assertEqual(fx.post(fx.admin, path, owner=fx.b.account_key).status_code, 404)
            self.assertEqual(fx.viewer.post("/api/web/" + path, json={}).status_code, 403)
        response = fx.post(fx.viewer, "searches/saved/repeat", keyword="bad", tmdbid="999", unident=True)
        self.assertEqual(response.status_code, 200)
        params = threads.return_value.start_thread.call_args.args[1]
        self.assertEqual(params[1:], (word, True, None, "789", MediaType.TV, fx.b.account_key))
        fx.db.insert_search_history_marker("Other", "saved", owner=fx.a.account_key,
                                          search_meta={"result_status": "no_result"})
        self.assertTrue(fx.post(fx.viewer, "searches/saved/delete").json["deleted"])
        self.assertTrue(fx.viewer.get("/api/web/searches/saved").json["expired"])
        self.assertFalse(fx.admin.get("/api/web/searches/saved").json["expired"])

    def test_upgrades_require_both_permissions_and_an_exact_episode(self):
        fx = self.fx

        def result(key, kind, episode="", owner=fx.b.account_key, url="private-url"):
            return SEARCHRESULTINFO(OWNER_KEY=owner, SEARCH_ID=key, TITLE="Example", TYPE=kind,
                                    ENCLOSURE=url, TMDBID="789", ES_STRING=episode)

        fx.sessions.add_all([
            result("original", "MOV"), result("latest", "MOV"), result("tv", "TV", "S03 E08"),
            result("other", "MOV", owner=fx.a.account_key), result("pack", "TV", "S03 E08-E12"),
            result("none", "MOV", url=""), result("season", "TV", "S03"),
            result("anime", "ANI", "S03E09"),
        ])
        fx.sessions.commit()
        response = fx.viewer.get("/api/web/upgrades")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("private-url", response.text)
        self.assertEqual([(r["key"], r["search"], r["season"], r["episode"]) for r in response.json["items"]],
                         [("TV:789", "anime", 3, 9), ("TV:789", "tv", 3, 8), ("MOV:789", "latest", 0, 0)])
        for rights in ({"资源搜索"}, {"我的媒体库"}):
            with patch("web.ui.permissions", return_value=rights):
                self.assertEqual(fx.viewer.get("/api/web/upgrades").status_code, 403)

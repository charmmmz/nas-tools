import time
import base64

from bencode import bencode
from sqlalchemy.orm import Session

from app.activity import Task
from app.utils.types import DownloaderType
from tests.test_activity_review import ReviewFixture
from web.backend.download_manager import QB, TR, normalize


class QueueTest(ReviewFixture):
    path = "/api/web/downloads/manager"

    def setUp(self):
        super().setUp()
        self.user.pris += ",下载管理"
        dl = self.mock("web.ui.Downloader").return_value
        self.downloader = dl
        dl.get_default_client_type.return_value = QB
        self.client_api = api = dl.activity_client.return_value
        self.mock("web.backend.download_manager.Config").return_value.get_config.return_value = {}
        self.mock("web.backend.download_manager._profiles").return_value = ({"a": (QB, {}, "QB")}, "a")
        folder = str(self.download)
        self.mock("web.backend.download_manager._locations").return_value = [
            ({"id": "disk", "label": "测试盘", "free": 100}, folder, folder)
        ]
        self.row = dict(
            name="Movie.4K",
            hash="a" * 40,
            save_path=folder,
            added_on=int(time.time()),
            state="downloading",
            progress=0.35,
            dlspeed=1024,
        )
        api.get_torrents.return_value = ([self.row], False)
        api.get_files.return_value = [{"name": "Movie.mkv", "size": 99}]
        api.get_replace_path.side_effect = lambda path: path
        self.source = dict(disk="disk", magnet="magnet:?xt=urn:btih:" + "b" * 40 + "&dn=Test")

    def post(self, op, body, expected=200):
        r = self.client.post(self.path + "/" + op, json=body, headers={"X-UI-CSRF": "test"})
        self.assertEqual(r.status_code, expected, r.text)
        return r.json

    def payload(self):
        r = self.client.get(self.path)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertNotIn(str(self.download), r.text)
        t = r.json["items"][0]
        self.assertEqual(t["progress"], 35)
        return {k: t[k] for k in ("id", "identity", "client")}

    def test_mobile_queue_preserves_files_and_binds_remove_to_personal_session(self):
        url = "/api/v1/mobile/companion/downloads/manager"
        self.mock("web.security.token_user").return_value = self.user
        headers = {"Authorization": "personal-1"}
        self.client_api.get_torrents.return_value = ([self.row, dict(self.row, hash="b"*40, progress=1)], False)
        response = self.client.get(url, headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        task, = response.json["items"]
        self.assertEqual(task["id"], self.row["hash"])
        self.assertNotIn(str(self.download), response.text)
        body = {key: task[key] for key in ("identity", "client", "id")}

        def send(operation, fields, token=headers):
            return self.client.post(url + "/" + operation, json=fields, headers=token)

        self.assertEqual(send("pause", body).status_code, 200)
        self.assertEqual(send("add", self.source).status_code, 400)
        self.assertEqual(send("review-remove", dict(body, erase=True)).status_code, 400)
        body["erase"] = False
        body["ticket"] = send("review-remove", body).json["ticket"]
        self.assertEqual(send("remove", body, {"Authorization": "personal-2"}).status_code, 409)
        self.assertEqual(send("remove", dict(body, erase=True)).status_code, 400)
        self.client_api.delete_torrents.assert_not_called()
        self.assertEqual(send("remove", body).status_code, 200)
        self.client_api.delete_torrents.assert_called_once_with(ids=self.row["hash"], delete_file=False)
        self.user.pris = "订阅管理"
        self.assertEqual(self.client.get(url, headers=headers).status_code, 403)
        self.assertEqual(send("pause", body).status_code, 403)

    def test_recent_downloads_only_include_confirmed_personal_transfers(self):
        self.mock("web.security.token_user").return_value = self.user
        for kind, owner in [("submitted", self.user.account_key), ("complete", self.user.account_key),
                            ("missing", self.user.account_key), ("ready", "someone-else")]:
            rid = self.store.create(owner, {"title": kind, "subscription": False})
            with self.store.writer() as db:
                task = db.get(Task, rid)
                task.client = QB.value
                self.store.append(db, task, kind)
        url = "/api/v1/mobile/companion/activity?tab=completed"
        r = self.client.get(url, headers={"Authorization": "personal"})
        self.assertEqual([item["title"] for item in r.json["items"]], ["complete"])

    def test_mobile_tracking_and_command_ids_are_distinct_on_transmission(self):
        self.mock("web.security.token_user").return_value = self.user
        self.downloader.get_default_client_type.return_value = TR
        self.client_api.get_torrents.return_value = (
            [dict(id=123, hashString="c"*40, name="Series", percentDone=0.2, status=4)], False)
        url = "/api/v1/mobile/companion/downloads/manager"
        item, = self.client.get(url, headers={"Authorization": "personal"}).json["items"]
        self.assertEqual(item["trackingID"], "123")
        self.assertEqual(item["id"], "c"*40)

    def test_pause_identity_csrf_and_disconnect(self):
        task = self.payload()
        self.assertEqual(self.client.post(self.path + "/pause", json=task).status_code, 403)
        self.post("pause", task)
        self.client_api.stop_torrents.assert_called_once_with(ids=self.row["hash"])
        self.row["state"] = "stoppedDL"
        self.post("pause", task, 409)
        self.post("resume", task)
        self.row["added_on"] += 50
        self.post("pause", task, 409)
        self.client_api.get_torrents.return_value = ([], True)
        self.post("files", task, 503)
        self.user.pris = "探索"
        self.assertEqual(self.client.get(self.path).status_code, 403)
        self.post("resume", task, 403)

    def test_limited_client_exposes_names_without_sensitive_client_data_or_controls(self):
        self.downloader.get_default_client_type.return_value = DownloaderType.PikPak
        self.downloader.get_web_download_progress.return_value = [
            dict(id="task1", name="Example", file_id="private", url="https://example.invalid/?token=hidden")
        ]
        response = self.client.get(self.path)
        self.assertTrue(response.json["read_only"])
        item, = response.json["items"]
        self.assertTrue(item["nomenu"])
        self.assertNotIn("private", response.text)
        self.assertNotIn("hidden", response.text)
        msg = self.post("pause", {"client": item["client"], "id": item["id"]}, 422)
        self.assertIn("下载器客户端", msg["msg"])
        self.client_api.stop_torrents.assert_not_called()

    def test_metadata_and_actionable_errors(self):
        metadata = normalize(QB, dict(self.row, state="metaDL", size=0))
        self.assertEqual(metadata["state"], "Metadata")
        self.assertTrue(metadata["noprogress"])
        self.assertTrue(normalize(QB, dict(self.row, state="queuedDL", size=0, progress=0))["noprogress"])
        tr = {"hashString": "a" * 40, "status": 4, "metadataPercentComplete": 0.4}
        self.assertEqual(normalize(TR, tr)["state"], "Metadata")
        self.row.update(state="error", errorString="no space on device /private/file")
        row = self.client.get(self.path).json["items"][0]
        self.assertIn("空间不足", row["failure"])
        self.assertNotIn("/private", str(row))
        task = self.payload()
        self.post("retry", task)
        self.client_api.start_torrents.assert_called_once_with(ids=self.row["hash"])
        self.row.update(state="missingFiles")
        self.post("retry", task, 409)
        self.row.update(state="downloading")
        self.post("retry", task, 409)
        self.client_api.start_torrents.assert_called_once()

    def test_task_history_is_personal_and_has_no_legacy_title_match(self):
        media = {"title": "Movie", "subscription": False, "type": "MOV"}
        other = self.store.create("different-user", media)
        self.store.bind(other, QB.value, "c" * 40)
        ids = []
        for i in range(31):
            key = self.store.create(self.user.account_key, media)
            self.store.bind(key, QB.value, f"{i:040x}")
            self.store.submitted(key, True)
            ids.append(key)
        url = "/api/web/downloads/history?scope=tasks"
        page = self.client.get(url).json
        self.assertTrue(page["more"])
        self.assertEqual([r["activity"] for r in page["items"]], ids[:0:-1])
        last = self.client.get(url + "&before=" + str(ids[1])).json
        self.assertFalse(last["more"])
        self.assertEqual([r["activity"] for r in last["items"]], [ids[0]])
        self.assertEqual(self.client.get(url + "&before=-1").status_code, 400)
        self.user.pris = "媒体整理"
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_keep_data_recheck_and_unauthorized_erase(self):
        t = self.payload()
        self.post("review-remove", {**t, "erase": True}, 409)
        t["erase"] = False
        receipt = self.post("review-remove", t)
        self.client_api.delete_torrents.assert_not_called()
        t["ticket"] = receipt["ticket"]
        self.client_api.get_files.return_value[0]["size"] += 1
        self.post("remove", t, 409)
        t["ticket"] = self.post("review-remove", t)["ticket"]
        self.post("remove", t)
        self.client_api.delete_torrents.assert_called_once_with(ids=t["id"], delete_file=False)

    def test_add_replay_and_isolated_erase(self):
        receipt = self.post("review-add", self.source)
        self.client_api.add_torrent.assert_not_called()
        body = dict(self.source, ticket=receipt["ticket"])
        self.post("add", dict(body, paused=True), 409)
        result = self.post("add", body)
        self.post("add", body, 409)
        self.assertEqual(self.client_api.add_torrent.call_count, 1)
        with Session(self.engine) as db:
            task = db.get(Task, result["activity"])
            self.assertEqual(task.state, "submitted")
            self.assertEqual(task.owner, self.user.account_key)
        folder = self.client_api.add_torrent.call_args.kwargs["download_dir"]
        events = "/api/web/activity?item=" + str(result["activity"])
        plan = self.client.get(events).json["items"][0]["plan"]
        self.assertEqual(plan["method"], "save")
        self.assertEqual(plan["directory"], folder)
        self.user.pris = "下载管理"
        self.assertNotIn("directory", self.client.get(events).json["items"][0]["plan"])
        self.user.pris += ",媒体整理"
        self.row.update(hash=result["id"], save_path=folder)
        t = dict(self.payload(), erase=True)
        t["ticket"] = self.post("review-remove", t)["ticket"]
        self.client_api.get_torrents.return_value[0].append(dict(self.row, hash="c" * 40))
        self.post("remove", t, 409)
        self.client_api.get_torrents.return_value[0].pop()
        self.post("remove", t)
        self.client_api.delete_torrents.assert_called_once_with(ids=t["id"], delete_file=True)
        history = self.client.get("/api/web/downloads/history?scope=tasks").json["items"]
        self.assertTrue(history[0]["removal"]["erase"])
        self.assertEqual(history[0]["stage"], "handled")
        self.assertNotIn(folder, str(history))

    def test_torrent_validation_and_duplicates(self):
        def submit(name):
            raw = bencode({"info": {"name": name, "length": 12, "pieces": b"a" * 20, "piece length": 16}})
            return {"disk": "disk", "torrent": base64.b64encode(raw).decode()}

        self.post("review-add", submit("../unsafe"), 400)
        self.assertEqual(self.post("review-add", submit("safe.mkv"))["size"], 12)
        self.post("review-add", {"disk": "disk", "magnet": "magnet:?xt=urn:btih:" + "a" * 40}, 409)
        self.client_api.add_torrent.assert_not_called()

    def test_transmission_controls_keep_numeric_hashes_distinct_from_queue_ids(self):
        from app.downloader.client.transmission import Transmission

        digest = "0" * 38 + "42"
        tr = Transmission.__new__(Transmission)
        tr.trc = self.client_api
        tr.start_torrents(digest)
        tr.stop_torrents(["42", digest])
        tr.delete_torrents(False, digest)
        self.client_api.start_torrent.assert_called_once_with(ids=digest)
        self.client_api.stop_torrent.assert_called_once_with(ids=[42, digest])
        self.client_api.remove_torrent.assert_called_once_with(ids=digest, delete_data=False)
        with self.assertRaises(ValueError):
            tr._control_ids([])

    def test_transmission_hash_and_completed_seeds(self):
        from web.backend.download_manager import _files

        self.client_api.trc.get_torrent.return_value = {
            "hashString": "d" * 40,
            "files": [{"name": "Movie.mkv", "length": 73}],
        }
        self.assertEqual(_files(self.client_api, "d" * 40, TR), [{"name": "Movie.mkv", "size": 73}])
        row = normalize(TR, dict(hashString="d" * 40, percentDone=1, status=6, rateUpload=777))
        self.assertTrue(row["complete"])
        self.assertEqual((row["up"], row["state"]), (777, "Seeding"))

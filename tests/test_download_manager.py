import time
import base64

from bencode import bencode
from sqlalchemy.orm import Session

from app.activity import Task
from tests.test_activity_review import ReviewFixture
from web.backend.download_manager import QB, TR, normalize


class QueueTest(ReviewFixture):
    path = "/api/web/downloads/manager"

    def setUp(self):
        super().setUp()
        self.user.pris += ",下载管理"
        dl = self.mock("web.ui.Downloader").return_value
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
        self.row.update(hash=result["id"], save_path=folder)
        t = dict(self.payload(), erase=True)
        t["ticket"] = self.post("review-remove", t)["ticket"]
        self.client_api.get_torrents.return_value[0].append(dict(self.row, hash="c" * 40))
        self.post("remove", t, 409)
        self.client_api.get_torrents.return_value[0].pop()
        self.post("remove", t)
        self.client_api.delete_torrents.assert_called_once_with(ids=t["id"], delete_file=True)

    def test_torrent_validation_and_duplicates(self):
        def submit(name):
            raw = bencode({"info": {"name": name, "length": 12, "pieces": b"a" * 20, "piece length": 16}})
            return {"disk": "disk", "torrent": base64.b64encode(raw).decode()}

        self.post("review-add", submit("../unsafe"), 400)
        self.assertEqual(self.post("review-add", submit("safe.mkv"))["size"], 12)
        self.post("review-add", {"disk": "disk", "magnet": "magnet:?xt=urn:btih:" + "a" * 40}, 409)
        self.client_api.add_torrent.assert_not_called()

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

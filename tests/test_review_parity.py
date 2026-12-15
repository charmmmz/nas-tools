"""Preview and approve changes only on fixture files, with isolated account state."""
import json
import os
from unittest import TestCase
from unittest.mock import patch

from sqlalchemy.orm import Session

from app.activity import Task
from app.activity_review import reconcile
from app.db.models import RSSTVS, TRANSFERUNKNOWN
from app.subscription_filters import subscription_revision
from tests import test_file_manager, test_web_studio


class ReviewParity(TestCase):
    def setUp(self):
        self.fx = fx = test_file_manager.BatchReview()
        self.addCleanup(fx.doCleanups)
        fx.setUp()
        fx.transfer._tv_path = []
        reconcile(fx.store)

    def selection(self):
        fx = self.fx
        self.assertEqual(fx.post("pending", {"q": "absent"})["items"], [])
        row, = fx.post("pending", {"q": "arrival"})["items"]
        body = {"from": "batch", "ids": [row["task"]], "revisions": [row["revision"]]}
        fx.post("locate", dict(body, revisions=[row["revision"] + 1]), 409)
        data = fx.post("locate", body)
        ref = data["reviews"][fx.source.name]
        self.assertEqual(ref, {"id": row["task"], "revision": row["revision"]})
        return dict(fx.spec, files=[dict(key=fx.source.name, review=ref)])

    def test_only_bound_review_can_publish_and_preserves_timeline(self):
        fx = self.fx
        selected = self.selection()
        old = fx.post("preview", fx.spec)
        fx.post("commit", dict(fx.spec, ticket=old["ticket"]), 409)
        preview = fx.post("preview", selected)
        result = fx.post("commit", dict(selected, ticket=preview["ticket"]), 202)
        self.assertEqual(result["task"], selected["files"][0]["review"]["id"])
        self.assertTrue(fx.target.samefile(fx.source))
        self.assertEqual(fx.post("pending", {})["items"], [])
        with Session(fx.engine) as db:
            task = db.query(Task).one()
            self.assertEqual(task.state, "sorted")
            self.assertEqual(json.loads(task.media)["title"], "Arrival")
            self.assertEqual(db.get(TRANSFERUNKNOWN, 1).STATE, "Y")

    def test_stale_or_foreign_task_does_not_grant_access(self):
        fx = self.fx
        selected = self.selection()
        preview = fx.post("preview", selected)
        with fx.store.writer() as db:
            db.query(Task).one().owner = "other-account"
        self.assertEqual(fx.post("pending", {})["items"], [])
        fx.post("commit", dict(selected, ticket=preview["ticket"]), 409)
        self.assertFalse(fx.target.exists())

    def test_cleanup_rechecks_task_and_closes_only_that_issue(self):
        fx = self.fx
        ref = self.selection()["files"][0]["review"]
        body = dict(ids=[1], mode="unknown", reviews=[ref])
        receipt = fx.post("remove-preview", body)
        fx.post("remove", dict(body, ticket=receipt["ticket"], reviews=[dict(ref, revision=900)]), 409)
        fx.post("remove", dict(body, ticket=receipt["ticket"]))
        with Session(fx.engine) as db:
            self.assertEqual(db.query(Task).one().state, "handled")
            self.assertIsNone(db.get(TRANSFERUNKNOWN, 1))
        self.assertTrue(fx.source.is_file())


class RenameParity(TestCase):
    def setUp(self):
        self.fx = fx = test_web_studio.StudioTests()
        self.addCleanup(fx.doCleanups)
        fx.setUp()
        fx.target.parent.mkdir()
        os.link(fx.source, fx.target)
        fx.target.with_suffix(".zh.srt").write_text("original")
        fx.target.with_suffix(".4K.mkv").touch()
        fx.target.with_suffix(".4K.zh.srt").write_text("other version")
        root = fx.post("files/locate", {"from": "unknown", "ids": [1]})
        links = fx.post("files/links", dict(source=root["source"], key=fx.source.name))
        self.body = dict(next(r for r in links["items"] if r["library"]), name="New.mkv", subtitles=True)

    def test_preview_blocks_conflict_and_rechecks_exact_plan(self):
        fx = self.fx
        conflict = fx.target.with_name("New.zh.srt")
        conflict.write_text("other")
        blocked = fx.post("files/rename-preview", self.body)
        self.assertNotIn("4K", str(blocked["moves"]))
        self.assertEqual([m["conflict"] for m in blocked["moves"]], [False, True])
        self.assertIsNone(blocked["ticket"])
        self.assertEqual(conflict.read_text(), "other")
        self.assertTrue(fx.target.exists())
        conflict.unlink()
        plan = fx.post("files/rename-preview", self.body)
        data = dict(self.body, ticket=plan["ticket"])
        fx.post("files/rename", dict(data, name="Other.mkv"), 409)
        fx.post("files/rename", dict(data, subtitles=False), 409)
        conflict.touch()
        fx.post("files/rename", data, 409)
        self.assertTrue(fx.source.samefile(fx.target))
        self.assertFalse(fx.target.with_name("New.mkv").exists())


class LegacyDraft(TestCase):
    def test_inert_copy_is_scoped_editable_and_keeps_legacy_rule_intact(self):
        fx = test_web_studio.StudioTests()
        self.addCleanup(fx.doCleanups)
        fx.setUp()
        with fx.store.writer() as db:
            source = RSSTVS(NAME="Test", TMDBID="42", SEASON="S02", STATE="R", FILTER_PIX="4k",
                            FILTER_RESTYPE="REMUX", FILTER_EXCLUDE="(trailer|bonus).*", FILTER_TEAM="A",
                            DESC=json.dumps({"rss_sites": ["Site A"], "save_path": "/private"}),
                            ACTIVITY_OWNER="other", SEARCH_SITES='["Site B"]', KEYWORD="Sample")
            db.add(source)
            db.flush()
            body = dict(type="TV", id=source.ID, revision=subscription_revision(source))
        view = fx.post("subscriptions/clone-preview", body)["item"]
        self.assertEqual((view["quality"], view["source"], view["rss"], view["search"]),
                         ("4k", ["REMUX"], ["Site A"], ["Site B"]))
        self.assertIn("排除表达式", view["omitted"])
        self.assertNotIn("/private", str(view))
        self.assertNotIn("other", str(view))
        fx.post("subscriptions/clone", dict(body, revision="stale"), 409)
        with patch("web.backend.subscriptions.Subscribe") as worker:
            copy = fx.post("subscriptions/clone", dict(body, enabled=True, keyword="spoof"))
            self.assertFalse(copy["enabled"])
            self.assertEqual(fx.post("subscriptions/clone", body), copy)
            saved, = fx.get("subscriptions/drafts")["items"]
            self.assertEqual((saved["state"], saved["keyword"]), ("P", "Sample"))
            with patch("web.backend.subscriptions.account_key", return_value="other"):
                self.assertEqual(fx.get("subscriptions/drafts")["items"], [])
                fx.post("subscriptions/drop-draft", saved, 409)
            fx.post("subscriptions/save-draft", dict(saved, enabled=True, keyword="Changed"))
            new, = fx.get("subscriptions/drafts")["items"]
            self.assertEqual((new["enabled"], new["keyword"]), (False, "Changed"))
            fx.post("subscriptions/drop-draft", saved, 409)
            fx.post("subscriptions/drop-draft", new)
            worker.assert_not_called()
        with Session(fx.engine) as db:
            self.assertEqual(subscription_revision(db.query(RSSTVS).one()), body["revision"])

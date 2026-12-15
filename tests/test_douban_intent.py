import datetime
from unittest import TestCase
from unittest.mock import MagicMock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.models import DoubanWatched
from app.doubansync import DoubanSync, actionable_marks


class DoubanIntentTests(TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        self.addCleanup(self.engine.dispose)
        DoubanWatched.__table__.create(self.engine)
        self.sync = DoubanSync.__new__(DoubanSync)
        for key in ("douban", "dbhelper", "searcher", "subscribe", "media", "downloader", "message"):
            setattr(self.sync, key, MagicMock())
        self.sync._interval = 1
        self.sync._days = 10
        self.sync._types = ["wish", "do", "collect"]
        self.sync._users = ["viewer"]
        self.sync._auto_search = self.sync._auto_rss = True
        self.sync.douban.get_douban_wish.side_effect = lambda **kw: (
            [] if kw["start"] or kw["dtype"] == "do" else
            [{"id": 123, "date": datetime.date.today().isoformat()}]
        )

    def test_watched_only_and_overlap_do_not_submit(self):
        with patch("app.doubansync._Engine", self.engine):
            for choice in (["collect"], ["collect", "wish"], ["wish", "do", "collect"]):
                self.sync._types = choice
                self.sync.sync()
        self.sync.douban.get_douban_detail.assert_not_called()
        self.sync.searcher.search_one_media.assert_not_called()
        self.sync.subscribe.add_rss_subscribe.assert_not_called()
        self.sync.dbhelper.insert_douban_media_state.assert_not_called()
        with Session(self.engine) as db:
            self.assertEqual(db.query(DoubanWatched).one().subject, "123")

    def test_separate_viewers_and_explicit_new_request(self):
        def select(user, **states):
            return list(actionable_marks(user, {"7": states}, self.engine))
        self.assertFalse(select("a", collect="2026-12-11", do="2026-12-11"))
        self.assertFalse(select("a", collect="2026-12-06"))
        self.assertEqual(select("b", wish="2026-12-10"), ["7"])
        self.assertFalse(select("a", wish="2026-12-10"))
        self.assertEqual(select("a", wish="2026-12-12"), ["7"])
        self.assertEqual(select("b", do="2026-12-10"), ["7"])
        self.assertFalse(select("b", other="2026-12-11"))

    def test_clear_settings_keeps_no_previous_types(self):
        with patch("app.doubansync.Config") as config:
            config.return_value.get_config.return_value = {"types": " do, invalid,collect,do"}
            self.sync.init_config()
            self.assertEqual(self.sync._types, ["do", "collect"])
            config.return_value.get_config.return_value = {"types": ""}
            self.sync.init_config()
            self.assertEqual(self.sync._types, [])

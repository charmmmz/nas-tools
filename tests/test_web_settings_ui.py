"""The settings UI uses permission-scoped APIs for both editors and read-only views."""

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from web.backend.user import User
from web.main import App


class WebSettingsUITest(TestCase):
    def setUp(self):
        self.client = App.test_client()
        self.user = User({"id": 0, "name": "admin", "pris": "系统设置"})
        users = patch("web.main.User")
        loader = users.start().return_value
        self.addCleanup(users.stop)
        loader.get.return_value = loader.get_user.return_value = self.user
        with self.client.session_transaction() as session:
            session["_user_id"] = self.user.id
            session["account_key"] = self.user.account_key
            session["_ui_csrf"] = "settings-test"

    def restrict(self, permission):
        self.user.id = 41
        self.user.pris = permission
        self.user.account_key = "restricted-user"
        with self.client.session_transaction() as session:
            session["_user_id"] = self.user.id
            session["account_key"] = self.user.account_key

    def get(self, path, status=200):
        response = self.client.get("/api/web/" + path)
        self.assertEqual(response.status_code, status, path)
        return response.get_json()

    def post(self, path, status, **values):
        response = self.client.post("/api/web/" + path, json=values,
                                    headers={"X-UI-CSRF": "settings-test"})
        self.assertEqual(response.status_code, status, path)
        return response.get_json()

    @patch("web.backend.studio.Config")
    def test_subtitle_editor_with_missing_configuration(self, config):
        config.return_value.get_config.return_value = {}
        cards = self.get("studio/subtitle")["cards"]
        assrt = next(card for card in cards if card["id"] == "assrt")
        token = next(field for field in assrt["fields"] if field["key"] == "subtitle.assrt.token")
        self.assertEqual(token["kind"], "secret")
        self.assertFalse(token["configured"])
        self.assertEqual(assrt["values"]["subtitle.assrt.token"], "")

    @patch("web.backend.management.DbHelper")
    def test_site_custom_downloader_is_read_only_without_connection_details(self, db):
        self.restrict("站点管理")
        db.return_value.get_user_downloaders.return_value = [
            SimpleNamespace(NAME="Seed", TYPE="Transmission", HOST="private", USERNAME="user", PASSWORD="secret")
        ]
        self.assertEqual(self.get("manage/userdownloader")["rows"],
                         [{"name": "Seed", "detail": "Transmission", "value": ""}])
        self.get("studio/userdownloader", 403)
        self.post("studio/userdownloader", 403, action="save", confirm=True)
        self.post("manage/userdownloader", 403, action="test", confirm=True)
        self.get("manage/douban", 403)
        self.get("manage/mdblist", 403)

    @patch("web.backend.management._config")
    def test_integrations_only_return_status_for_settings_accounts(self, config):
        self.restrict("系统设置")
        config.side_effect = {
            "douban": {"interval": 12, "users": ["hidden"], "cookie": "session-data"},
            "ratings": {"mdblist_api_key": "secret"},
        }.get
        self.assertEqual(self.get("manage/douban")["rows"],
                         [{"name": "豆瓣同步", "detail": "检查间隔", "value": "12 小时"}])
        self.assertEqual(self.get("manage/mdblist")["rows"],
                         [{"name": "MDBList", "detail": "评分来源", "value": "已配置"}])
        for key in ("douban", "mdblist"):
            self.get("studio/" + key, 403)
            self.post("studio/" + key, 403, action="save", confirm=True)
            self.post("manage/" + key, 403, action="test", confirm=True)
        self.get("manage/userdownloader", 403)
        self.get("manage/users", 403)
        self.get("manage/mediaserver", 403)

    @patch("web.backend.management._test")
    def test_service_account_can_only_check_configured_services(self, check):
        self.restrict("服务")
        check.return_value = {"message": "连接正常"}
        self.post("service-tools", 200, section="indexer", url="https://ignored.invalid")
        check.assert_called_once_with("indexer", {})
        self.post("service-tools", 400, section="users")
        self.post("studio/indexer", 403, action="test", confirm=True)
        for key in ("schedule", "backups", "system", "logs", "activity", "messages"):
            self.get("manage/" + key, 403)
        for action in ("create", "download", "prepare", "restore", "cancel-restore"):
            self.post("manage/backups", 403, action=action, confirm=True)
        self.post("manage/schedule", 403, action="run", id="sync", confirm=True)
        result = self.client.post("/api/web/backup-upload", data=b"no-file",
                                  content_type="application/zip", headers={"X-UI-CSRF": "settings-test"})
        self.assertEqual(result.status_code, 403)

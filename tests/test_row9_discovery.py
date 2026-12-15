import tempfile
from unittest import TestCase
from unittest.mock import patch

from app import row9_discovery as discovery
from web.backend.user import User
from web.main import App


class DiscoveryTest(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        config = patch("config.Config")
        config.start().return_value.get_config_path.return_value = folder.name
        self.addCleanup(config.stop)

    def test_only_plain_https_base_is_advertised(self):
        self.assertEqual(discovery.advertised_url(" https://media.example:8443/base/ "),
                         "https://media.example:8443/base")
        for url in ("http://media.example", "https://username:password@host", "https://host?token=secret",
                    "https://host/#/app", "https://host:70000", "https://host:0", "https://host/a/../b",
                    "https://host/a%2fb", "https://host\\@other", "https://host/" + "a" * 240,
                    "https://a..b", "https://.", "https://-example.net"):
            self.assertEqual(discovery.advertised_url(url), "", url)
        legacy = {"domain": "http://legacy.local"}
        data = discovery.settings(legacy)
        self.assertFalse(data["enabled"])
        self.assertEqual(discovery.validate_settings(data, legacy)["domain"], legacy["domain"])
        with self.assertRaises(ValueError):
            discovery.validate_settings(data, {})

    @patch("app.row9_discovery.local_addresses", return_value=["192.168.1.2"])
    @patch("zeroconf.Zeroconf")
    def test_lifecycle_and_service_record(self, zeroconf, addresses):
        publisher = discovery.Publisher()
        self.addCleanup(publisher.stop)
        publisher.start({"host": "::", "port": 3000}, {})
        zeroconf.assert_not_called()
        config = {"lan_discovery": True, "server_name": "客厅影院", "domain": "https://media.example/"}
        publisher.refresh(config)
        publisher.refresh(config)
        publisher_id = publisher.identity
        self.assertRegex(publisher_id, "^[a-f0-9]{16}$")
        register = zeroconf.return_value.register_service
        register.assert_called_once()
        info = register.call_args.args[0]
        self.assertEqual(info.name, "客厅影院._row9._tcp.local.")
        self.assertEqual(info.server, f"row9-{publisher_id}.local.")
        self.assertEqual(info.parsed_addresses(), ["192.168.1.2"])
        self.assertEqual(info.properties, {
            b"id": publisher_id.encode(), b"host": info.server[:-1].encode(), b"scheme": b"http",
            b"port": b"3000", b"url": b"https://media.example"})
        addresses.return_value = ["192.168.1.3"]
        publisher.refresh({**config, "domain": "http://legacy.local"})
        self.assertNotIn(b"url", register.call_args.args[0].properties)
        self.assertEqual(register.call_args.args[0].server, info.server)
        self.assertEqual(publisher.identity, publisher_id)
        publisher.refresh({"lan_discovery": False})
        self.assertIsNone(publisher.identity)
        self.assertEqual(zeroconf.return_value.unregister_service.call_count, 2)
        self.assertEqual(zeroconf.return_value.close.call_count, 2)

    @patch("app.row9_discovery.local_addresses", return_value=[])
    def test_no_interface_leaves_manual_login_available(self, addresses):
        publisher = discovery.Publisher()
        self.addCleanup(publisher.stop)
        publisher.start({"host": "127.0.0.1", "port": 3000}, {"lan_discovery": True})
        self.assertIsNone(publisher.identity)


class DiscoveryWebTest(TestCase):
    url = "/api/web/server-access"
    headers = {"X-UI-CSRF": "ok"}
    payload = {"name": "书房", "enabled": True, "domain": "https://media.example:8443/"}

    def setUp(self):
        self.client = App.test_client()
        self.config = {"app": {"port": 3000, "api_key": "hidden"}, "other": {"untouched": True}}
        for target, name in [("web.main.User", "user"), ("web.ui.Config", "settings"),
                             ("app.row9_discovery.publisher", "publisher")]:
            mock = patch(target)
            setattr(self, name, mock.start())
            self.addCleanup(mock.stop)
        self.settings.return_value.get_config.side_effect = lambda key=None: self.config[key] if key else self.config
        self.settings.return_value.save_config.side_effect = lambda cfg: setattr(self, "config", cfg)
        self.publisher.identity = None

    def login(self, uid):
        user = User({"id": uid, "name": "viewer", "account_key": "r", "pris": "我的媒体库"})
        self.user.return_value.get.return_value = user
        with self.client.session_transaction() as session:
            session.update(_user_id=user.id, account_key=user.account_key, _ui_csrf="ok")

    def test_requires_admin_session_and_csrf(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.login(3)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, headers=self.headers, json=self.payload).status_code, 403)
        self.login(0)
        self.assertEqual(self.client.post(self.url, json=self.payload).status_code, 403)
        self.settings.return_value.save_config.assert_not_called()

    def test_updates_only_connection_settings(self):
        self.login(0)
        self.assertFalse(self.client.get(self.url).get_json()["enabled"])
        response = self.client.post(self.url, headers=self.headers, json={**self.payload, "api_key": "overwrite"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"name": "书房", "domain": "https://media.example:8443",
                                               "enabled": True, "preferred": True, "publishing": False})
        self.assertEqual(self.config["app"]["api_key"], "hidden")
        self.assertEqual(self.config["other"], {"untouched": True})
        self.publisher.refresh.assert_called_once_with(self.config["app"])
        self.assertEqual(self.client.get(self.url).get_json(), response.get_json())

    def test_invalid_settings_do_not_persist(self):
        self.login(0)
        for invalid in [{"domain": "https://bad:password@example.com"}, {"name": "a.b"}, {"name": "长" * 22},
                        {"enabled": "true"}, {"domain": "http://external.example"}]:
            response = self.client.post(self.url, headers=self.headers, json={**self.payload, **invalid})
            self.assertEqual(response.status_code, 400)
        self.settings.return_value.save_config.assert_not_called()
        self.publisher.refresh.assert_not_called()

    def test_anonymous_route_exposes_only_live_identity(self):
        url = "/api/web/discovery"
        self.publisher.identity = "0123456789abcdef"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.config["app"]["lan_discovery"] = True
        response = self.client.get(url)
        self.assertEqual(response.get_json(), {"id": self.publisher.identity})
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.publisher.identity = None
        self.assertEqual(self.client.get(url).status_code, 404)

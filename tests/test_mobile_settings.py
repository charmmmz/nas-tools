# -*- coding: utf-8 -*-

from unittest import TestCase

from app.mobile_push import update_mobile_push_preferences
from app.mobile_settings import build_mobile_settings


class MobileSettingsTest(TestCase):
    def test_build_mobile_settings_summarizes_services_downloads_notifications_and_external_accounts(self):
        settings = build_mobile_settings(
            config={
                "qbittorrent": {"qbhost": "127.0.0.1", "qbport": "8080", "qbusername": "admin"},
                "jackett": {"host": "http://127.0.0.1:9117", "api_key": "jackett-key"},
                "emby": {"host": "http://emby.local:8096", "api_key": "emby-key"},
                "trakt": {"client_id": "client", "access_token": "token", "refresh_token": "refresh"},
                "douban": {"users": ["alice"], "cookie": "cookie"},
                "ratings": {"mdblist_api_key": "mdb-key"},
            },
            downloader_conf={
                "qbittorrent": {
                    "name": "Qbittorrent",
                    "test_command": "app.downloader.client.qbittorrent|Qbittorrent",
                    "config": {
                        "host": {"id": "qbittorrent.qbhost", "required": True},
                        "port": {"id": "qbittorrent.qbport", "required": True},
                    },
                }
            },
            indexer_conf={
                "jackett": {
                    "name": "Jackett",
                    "test_command": "app.indexer.client.jackett|Jackett",
                    "config": {
                        "host": {"id": "jackett.host", "required": True},
                        "api_key": {"id": "jackett.api_key", "required": True},
                    },
                }
            },
            mediaserver_conf={
                "emby": {
                    "name": "Emby",
                    "test_command": "app.mediaserver.client.emby|Emby",
                    "config": {
                        "host": {"id": "emby.host", "required": True},
                        "api_key": {"id": "emby.api_key", "required": True},
                    },
                }
            },
            message_conf={
                "client": {"telegram": {"name": "Telegram"}, "bark": {"name": "Bark"}},
                "switch": {"download_start": {"name": "新增下载"}, "transfer_finished": {"name": "入库完成"}},
            },
            message_clients={
                "7": {
                    "name": "TG",
                    "type": "telegram",
                    "enabled": 1,
                    "interactive": 0,
                    "switchs": ["download_start", "transfer_finished"],
                }
            },
            download_settings={
                "1": {"id": 1, "name": "Movies", "downloader": "Qbittorrent", "category": "movie"},
                "-1": {"id": -1, "name": "默认", "downloader": "", "category": ""},
            },
            default_download_setting="1",
            speed_limit={"bandwidth": "100", "enabled": True},
            mobile_push={
                "enabled": True,
                "team_id": "TEAM",
                "key_id": "KEY",
                "private_key": "secret",
                "push_available": True,
                "bundle_id": "com.charm.nastool.mobile",
                "environment": "development",
                "completion_notifications_enabled": False,
                "live_activity_updates_enabled": True,
            },
        )

        self.assertEqual([item["id"] for item in settings["service_status"]], [
            "downloader.qbittorrent",
            "indexer.jackett",
            "mediaserver.emby",
        ])
        self.assertTrue(settings["service_status"][0]["configured"])
        self.assertEqual(settings["service_status"][0]["subtitle"], "127.0.0.1:8080")
        self.assertEqual(settings["download_settings"][0]["id"], "1")
        self.assertTrue(settings["download_settings"][0]["is_default"])
        self.assertEqual(settings["notification_clients"][0]["type_name"], "Telegram")
        self.assertEqual(settings["notification_clients"][0]["switch_count"], 2)
        self.assertEqual(settings["mobile_push"]["completion_notifications_enabled"], False)
        self.assertEqual(settings["mobile_push"]["live_activity_updates_enabled"], True)
        self.assertEqual(settings["mobile_push"]["push_available"], True)
        self.assertEqual(settings["external_services"], [
            {"id": "trakt", "name": "Trakt", "configured": True, "authorized": True},
            {"id": "douban", "name": "豆瓣", "configured": True, "authorized": True},
            {"id": "mdblist", "name": "MDBList", "configured": True, "authorized": True},
        ])

    def test_plex_mobile_status_requires_host_and_authentication(self):
        plex_conf = {
            "plex": {
                "name": "Plex",
                "test_command": "app.mediaserver.client.plex|Plex",
                "config": {
                    "host": {"id": "plex.host", "required": True},
                    "token": {"id": "plex.token", "required": False},
                    "servername": {"id": "plex.servername", "required": False},
                    "username": {"id": "plex.username", "required": False},
                    "password": {"id": "plex.password", "required": False},
                },
            }
        }

        host_only = build_mobile_settings(
            config={"plex": {"host": "http://127.0.0.1:32400"}},
            mediaserver_conf=plex_conf,
        )
        with_token = build_mobile_settings(
            config={"plex": {"host": "http://127.0.0.1:32400", "token": "plex-token"}},
            mediaserver_conf=plex_conf,
        )
        with_account = build_mobile_settings(
            config={
                "plex": {
                    "host": "http://127.0.0.1:32400",
                    "servername": "NAS Plex",
                    "username": "user",
                    "password": "pass",
                }
            },
            mediaserver_conf=plex_conf,
        )

        self.assertFalse(host_only["service_status"][0]["configured"])
        self.assertTrue(with_token["service_status"][0]["configured"])
        self.assertTrue(with_account["service_status"][0]["configured"])

    def test_update_mobile_push_preferences_only_updates_app_controlled_switches(self):
        updated = update_mobile_push_preferences(
            {
                "enabled": True,
                "team_id": "TEAM",
                "key_id": "KEY",
                "bundle_id": "com.charm.nastool.mobile",
                "private_key": "",
                "completion_notifications_enabled": True,
                "live_activity_updates_enabled": True,
            },
            {
                "completion_notifications_enabled": "0",
                "live_activity_updates_enabled": "false",
                "private_key": "should-not-be-saved",
            }
        )

        self.assertTrue(updated["enabled"])
        self.assertEqual(updated["team_id"], "TEAM")
        self.assertEqual(updated["private_key"], "")
        self.assertFalse(updated["completion_notifications_enabled"])
        self.assertFalse(updated["live_activity_updates_enabled"])

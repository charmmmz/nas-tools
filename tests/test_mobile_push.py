# -*- coding: utf-8 -*-

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from app.mobile_push import (
    build_download_completion_notification,
    build_device_registration_response,
    build_live_activity_payload,
    build_live_activity_registration_response,
    build_push_availability,
    normalize_apns_token,
    resolve_mobile_push_config,
)
from app.mobile_apns import APNsClient, APNsResponse
from app.mobile_download_monitor import MobileDownloadMonitor
from app.mobile_push_store import MemoryMobilePushStore


class MobilePushTest(TestCase):
    def test_normalize_token_strips_wrappers_whitespace_and_lowercases(self):
        self.assertEqual(normalize_apns_token("<AA bb 00>"), "aabb00")
        self.assertEqual(normalize_apns_token(" 0A FF 10 "), "0aff10")
        self.assertEqual(normalize_apns_token(None), "")

    def test_device_registration_keeps_latest_token_for_same_device(self):
        store = MemoryMobilePushStore()

        store.register_device(
            device_id="phone-1",
            user_name="admin",
            device_token="aaa",
            bundle_id="com.charm.nastool.mobile",
            environment="development",
            app_version="0.1",
        )
        store.register_device(
            device_id="phone-1",
            user_name="admin",
            device_token="bbb",
            bundle_id="com.charm.nastool.mobile",
            environment="development",
            app_version="0.2",
        )

        device = store.devices["phone-1"]
        self.assertEqual(device["device_token"], "bbb")
        self.assertEqual(device["app_version"], "0.2")
        self.assertEqual(device["user_name"], "admin")

    def test_live_activity_registration_replaces_rotated_token(self):
        store = MemoryMobilePushStore()

        store.register_live_activity(
            device_id="phone-1",
            activity_id="activity-1",
            download_id="hash-1",
            push_token="old",
            environment="development",
            title="Movie",
            state="Downloading",
            progress=12,
            speed="down 1MB/s",
        )
        store.register_live_activity(
            device_id="phone-1",
            activity_id="activity-1",
            download_id="hash-1",
            push_token="new",
            environment="development",
            title="Movie",
            state="Downloading",
            progress=18,
            speed="down 2MB/s",
        )

        activity = store.activities[("phone-1", "activity-1")]
        self.assertEqual(activity["push_token"], "new")
        self.assertEqual(activity["progress"], 18)
        self.assertEqual(activity["speed"], "down 2MB/s")
        self.assertFalse(activity["ended"])

    def test_live_activity_update_payload_matches_activitykit_shape(self):
        payload = build_live_activity_payload(
            event="update",
            title="Movie",
            speed="down 1MB/s",
            state="Downloading",
            progress=42,
        )

        self.assertEqual(payload["aps"]["event"], "update")
        self.assertEqual(payload["aps"]["content-state"]["title"], "Movie")
        self.assertEqual(payload["aps"]["content-state"]["speedText"], "down 1MB/s")
        self.assertEqual(payload["aps"]["content-state"]["state"], "Downloading")
        self.assertEqual(payload["aps"]["content-state"]["progress"], 42)
        self.assertIn("timestamp", payload["aps"])

    def test_live_activity_end_payload_uses_final_content_state(self):
        payload = build_live_activity_payload(
            event="end",
            title="Movie",
            speed="",
            state="Finished",
            progress=100,
        )

        self.assertEqual(payload["aps"]["event"], "end")
        self.assertEqual(payload["aps"]["content-state"]["state"], "Finished")
        self.assertEqual(payload["aps"]["content-state"]["progress"], 100)

    def test_notification_payload_contains_download_completion_alert(self):
        payload = build_download_completion_notification(title="Movie")

        self.assertEqual(payload["aps"]["alert"]["title"], "下载完成")
        self.assertIn("Movie", payload["aps"]["alert"]["body"])
        self.assertEqual(payload["aps"]["sound"], "default")

    def test_push_availability_hides_private_key_material(self):
        availability = build_push_availability({
            "enabled": True,
            "team_id": "TEAM",
            "key_id": "KEY",
            "bundle_id": "com.charm.nastool.mobile",
            "environment": "development",
            "private_key": "secret",
        })

        self.assertTrue(availability["push_available"])
        self.assertNotIn("private_key", availability)
        self.assertEqual(availability["environment"], "development")

    def test_mobile_push_config_reads_private_key_file_from_environment(self):
        with TemporaryDirectory() as temp_dir:
            key_path = Path(temp_dir) / "AuthKey_TEST.p8"
            key_path.write_text(
                "-----BEGIN PRIVATE KEY-----\nsecret\n-----END PRIVATE KEY-----\n",
                encoding="utf-8"
            )

            config = resolve_mobile_push_config({}, environ={
                "NASTOOL_MOBILE_PUSH_ENABLED": "true",
                "NASTOOL_MOBILE_PUSH_TEAM_ID": "TEAM",
                "NASTOOL_MOBILE_PUSH_KEY_ID": "KEY",
                "NASTOOL_MOBILE_PUSH_BUNDLE_ID": "com.charm.nastool.mobile",
                "NASTOOL_MOBILE_PUSH_ENVIRONMENT": "development",
                "NASTOOL_MOBILE_PUSH_PRIVATE_KEY_FILE": str(key_path),
                "NASTOOL_MOBILE_PUSH_POLL_INTERVAL_SECONDS": "30",
            })

        self.assertTrue(config["enabled"])
        self.assertEqual(config["team_id"], "TEAM")
        self.assertEqual(config["key_id"], "KEY")
        self.assertEqual(config["private_key"], "-----BEGIN PRIVATE KEY-----\nsecret\n-----END PRIVATE KEY-----")
        self.assertEqual(config["poll_interval_seconds"], 30)

    def test_mobile_push_environment_overrides_database_config(self):
        config = resolve_mobile_push_config({
            "enabled": False,
            "team_id": "OLDTEAM",
            "key_id": "OLDKEY",
            "bundle_id": "old.bundle",
            "environment": "production",
            "private_key": "old-secret",
            "live_activity_updates_enabled": False,
        }, environ={
            "NASTOOL_MOBILE_PUSH_ENABLED": "1",
            "NASTOOL_MOBILE_PUSH_TEAM_ID": "NEWTEAM",
            "NASTOOL_MOBILE_PUSH_KEY_ID": "NEWKEY",
            "NASTOOL_MOBILE_PUSH_BUNDLE_ID": "com.charm.nastool.mobile",
            "NASTOOL_MOBILE_PUSH_ENVIRONMENT": "development",
            "NASTOOL_MOBILE_PUSH_PRIVATE_KEY": "line1\\nline2",
            "NASTOOL_MOBILE_PUSH_LIVE_ACTIVITY_UPDATES_ENABLED": "true",
        })

        self.assertTrue(config["enabled"])
        self.assertEqual(config["team_id"], "NEWTEAM")
        self.assertEqual(config["key_id"], "NEWKEY")
        self.assertEqual(config["bundle_id"], "com.charm.nastool.mobile")
        self.assertEqual(config["environment"], "development")
        self.assertEqual(config["private_key"], "line1\nline2")
        self.assertTrue(config["live_activity_updates_enabled"])

    def test_device_registration_response_reports_push_availability(self):
        response = build_device_registration_response(
            registered=True,
            config={
                "enabled": False,
                "bundle_id": "com.charm.nastool.mobile",
                "environment": "development",
            }
        )

        self.assertEqual(response["code"], 0)
        self.assertTrue(response["success"])
        self.assertTrue(response["data"]["device_registered"])
        self.assertFalse(response["data"]["push_available"])

    def test_live_activity_registration_response_reports_registration_state(self):
        response = build_live_activity_registration_response(
            registered=True,
            config={
                "enabled": True,
                "team_id": "TEAM",
                "key_id": "KEY",
                "bundle_id": "com.charm.nastool.mobile",
                "environment": "development",
                "private_key": "secret",
            }
        )

        self.assertEqual(response["code"], 0)
        self.assertTrue(response["data"]["activity_registered"])
        self.assertTrue(response["data"]["push_available"])

    def test_mobile_push_models_define_expected_tables_and_columns(self):
        models_path = Path(__file__).resolve().parents[1] / "app" / "db" / "models.py"
        source = models_path.read_text(encoding="utf-8")

        self.assertIn("class MOBILEDEVICE(Base):", source)
        self.assertIn("__tablename__ = 'MOBILE_DEVICE'", source)
        self.assertIn("DEVICE_ID = Column(Text", source)
        self.assertIn("DEVICE_TOKEN = Column(Text", source)
        self.assertIn("class MOBILELIVEACTIVITY(Base):", source)
        self.assertIn("__tablename__ = 'MOBILE_LIVE_ACTIVITY'", source)
        self.assertIn("ACTIVITY_ID = Column(Text", source)
        self.assertIn("DOWNLOAD_ID = Column(Text", source)
        self.assertIn("PUSH_TOKEN = Column(Text", source)
        self.assertIn("ENDED = Column(Integer", source)

    def test_system_config_contains_mobile_push_defaults(self):
        config_path = Path(__file__).resolve().parents[1] / "app" / "conf" / "systemconfig.py"
        config_source = config_path.read_text(encoding="utf-8")
        push_source = (Path(__file__).resolve().parents[1] / "app" / "mobile_push.py").read_text(encoding="utf-8")

        self.assertIn('"MobilePush": DEFAULT_MOBILE_PUSH_CONFIG', config_source)
        self.assertIn('"bundle_id": "com.charm.nastool.mobile"', push_source)
        self.assertIn('"poll_interval_seconds": 15', push_source)

    def test_scheduler_registers_mobile_download_monitor(self):
        scheduler_path = Path(__file__).resolve().parents[1] / "app" / "scheduler.py"
        source = scheduler_path.read_text(encoding="utf-8")

        self.assertIn("MobileDownloadMonitor", source)
        self.assertIn("poll_interval_seconds", source)

    def test_apns_client_uses_environment_host_and_topics(self):
        client = APNsClient({
            "team_id": "TEAM",
            "key_id": "KEY",
            "bundle_id": "com.charm.nastool.mobile",
            "environment": "development",
            "private_key": "-----BEGIN PRIVATE KEY-----\\nkey\\n-----END PRIVATE KEY-----",
        }, jwt_factory=lambda: "jwt-token")

        self.assertEqual(client.base_url, "https://api.sandbox.push.apple.com")
        alert_headers = client.build_headers(push_type="alert")
        live_headers = client.build_headers(push_type="liveactivity")
        self.assertEqual(alert_headers["authorization"], "bearer jwt-token")
        self.assertEqual(alert_headers["apns-topic"], "com.charm.nastool.mobile")
        self.assertEqual(live_headers["apns-topic"], "com.charm.nastool.mobile.push-type.liveactivity")

    def test_apns_response_marks_permanent_token_errors(self):
        response = APNsResponse(status_code=410, reason="Unregistered")

        self.assertTrue(response.permanent_token_error)

    def test_download_monitor_pushes_update_when_payload_changes(self):
        store = FakeActivityStore([
            activity_record(download_id="hash-1", last_payload="")
        ])
        downloader = FakeDownloader([
            download_task(id="hash-1", title="Movie", progress=35, state="Downloading", speed="down 1MB/s")
        ])
        sender = FakeAPNsSender()

        MobileDownloadMonitor(store=store, downloader=downloader, sender=sender).run_once()

        self.assertEqual(sender.live_activity_events, ["update"])
        self.assertEqual(store.updated_activity_ids, ["activity-1"])
        self.assertEqual(sender.alert_titles, [])

    def test_download_monitor_ends_and_notifies_once_when_download_finishes(self):
        store = FakeActivityStore([
            activity_record(download_id="hash-1", device_token="device-token")
        ])
        downloader = FakeDownloader([
            download_task(id="hash-1", title="Movie", progress=100, state="Finished", speed="")
        ])
        sender = FakeAPNsSender()

        MobileDownloadMonitor(store=store, downloader=downloader, sender=sender).run_once()

        self.assertEqual(sender.live_activity_events, ["end"])
        self.assertEqual(sender.alert_titles, ["下载完成"])
        self.assertEqual(store.ended_activity_ids, ["activity-1"])

    def test_download_monitor_completes_missing_nearly_finished_activity(self):
        store = FakeActivityStore([
            activity_record(
                download_id="hash-1",
                device_token="device-token",
                progress=98,
                title="Movie"
            )
        ])
        downloader = FakeDownloader([])
        sender = FakeAPNsSender()

        MobileDownloadMonitor(store=store, downloader=downloader, sender=sender).run_once()

        self.assertEqual(sender.live_activity_events, ["end"])
        self.assertEqual(sender.alert_titles, ["下载完成"])
        self.assertEqual(store.ended_reasons, ["finished"])


def activity_record(download_id="hash-1", last_payload="", device_token="", progress=0, title="Old"):
    return {
        "device_id": "phone-1",
        "activity_id": "activity-1",
        "download_id": download_id,
        "push_token": "activity-token",
        "device_token": device_token,
        "environment": "development",
        "title": title,
        "state": "Downloading",
        "progress": progress,
        "speed": "",
        "last_payload": last_payload,
        "ended": False
    }


def download_task(id, title, progress, state, speed):
    return {
        "id": id,
        "title": title,
        "name": title,
        "progress": progress,
        "state": state,
        "speed": speed
    }


class FakeDownloader:
    def __init__(self, tasks):
        self.tasks = tasks

    def get_downloading_progress(self):
        return self.tasks


class FakeAPNsSender:
    def __init__(self):
        self.live_activity_events = []
        self.alert_titles = []

    def send_live_activity(self, activity_token, payload):
        self.live_activity_events.append(payload["aps"]["event"])
        return APNsResponse(status_code=200)

    def send_alert(self, device_token, payload):
        self.alert_titles.append(payload["aps"]["alert"]["title"])
        return APNsResponse(status_code=200)


class FakeActivityStore:
    def __init__(self, active):
        self.active = active
        self.updated_activity_ids = []
        self.ended_activity_ids = []
        self.ended_reasons = []

    def list_active_activities(self):
        return self.active

    def update_activity_push_state(self, device_id, activity_id, payload, pushed_at):
        self.updated_activity_ids.append(activity_id)
        return True

    def mark_activity_ended(self, device_id, activity_id, reason="finished"):
        self.ended_activity_ids.append(activity_id)
        self.ended_reasons.append(reason)
        return True

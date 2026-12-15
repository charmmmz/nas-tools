# -*- coding: utf-8 -*-

from app.mobile_push import build_push_availability, matches_push_app


class MobileEventNotifier:
    """
    Sends reusable mobile alert notifications for completed server-side events.
    """
    def __init__(self, store=None, sender=None, config=None):
        self.config = config if config is not None else ({} if sender else self._default_config())
        self.store = store or self._default_store()
        self.sender = sender or self._default_sender(self.config)
        self._sender_injected = sender is not None

    def notify(self, event_type, event_key, title, body="", target=""):
        event_type = str(event_type or "").strip()
        event_key = str(event_key or "").strip()
        if not event_type or not event_key:
            return {"sent": 0, "failed": 0, "skipped": "missing_event"}
        if not self.config.get("enabled"):
            return {"sent": 0, "failed": 0, "skipped": "disabled"}
        if not self._sender_injected and not build_push_availability(self.config).get("push_available"):
            return {"sent": 0, "failed": 0, "skipped": "unavailable"}
        if self.store.notification_event_exists(event_type, event_key):
            return {"sent": 0, "failed": 0, "skipped": "duplicate"}

        devices = [device for device in self.store.list_enabled_devices() if matches_push_app(device, self.config)]
        if not devices:
            return {"sent": 0, "failed": 0, "skipped": "no_devices"}
        if not self.store.mark_notification_event_sent(
            event_type=event_type,
            event_key=event_key,
            title=title,
            note=body or ""
        ):
            return {"sent": 0, "failed": 0, "skipped": "duplicate"}

        payload = self._build_payload(
            title=title,
            body=body,
            target=target or event_type
        )
        sent = 0
        failed = 0
        for device in devices:
            token = device.get("device_token") or device.get("DEVICE_TOKEN")
            if not token:
                continue
            result = self.sender.send_alert(token, payload)
            if result.ok:
                sent += 1
                continue
            failed += 1
            if result.permanent_token_error:
                device_id = device.get("device_id") or device.get("DEVICE_ID")
                if device_id:
                    self.store.disable_device(device_id)

        return {
            "sent": sent,
            "failed": failed,
            "skipped": "" if sent else ("send_failed" if failed else "no_devices")
        }

    @staticmethod
    def _build_payload(title, body, target):
        return {
            "aps": {
                "alert": {
                    "title": title or "Row 9",
                    "body": body or title or "Row 9 通知"
                },
                "sound": "default"
            },
            "target": target or ""
        }

    @staticmethod
    def _default_config():
        from app.conf import SystemConfig
        return SystemConfig().get_system_config("MobilePush") or {}

    @staticmethod
    def _default_store():
        from app.mobile_push_store import MobilePushStore
        return MobilePushStore()

    @staticmethod
    def _default_sender(config):
        from app.mobile_apns import APNsClient
        return APNsClient(config)

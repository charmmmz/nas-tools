# -*- coding: utf-8 -*-

import time
from datetime import datetime


DEFAULT_MOBILE_PUSH_CONFIG = {
    "enabled": False,
    "team_id": "",
    "key_id": "",
    "bundle_id": "com.charm.nastool.mobile",
    "environment": "development",
    "private_key": "",
    "completion_notifications_enabled": True,
    "live_activity_updates_enabled": True,
    "poll_interval_seconds": 15
}


def now_text():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def normalize_apns_token(token):
    """
    Normalize APNs token strings from Swift Data descriptions or hex input.
    """
    return "".join(str(token or "").replace("<", "").replace(">", "").split()).lower()


def clamp_progress(progress):
    try:
        value = float(progress)
    except (TypeError, ValueError):
        value = 0
    return min(max(value, 0), 100)


def build_push_availability(config):
    config = config or {}
    enabled = bool(config.get("enabled"))
    required_values = [
        config.get("team_id"),
        config.get("key_id"),
        config.get("bundle_id"),
        config.get("private_key")
    ]
    push_available = enabled and all(required_values)
    return {
        "enabled": enabled,
        "push_available": bool(push_available),
        "bundle_id": config.get("bundle_id") or DEFAULT_MOBILE_PUSH_CONFIG["bundle_id"],
        "environment": config.get("environment") or DEFAULT_MOBILE_PUSH_CONFIG["environment"],
        "completion_notifications_enabled": config.get("completion_notifications_enabled", True),
        "live_activity_updates_enabled": config.get("live_activity_updates_enabled", True),
        "poll_interval_seconds": int(config.get("poll_interval_seconds") or 15)
    }


def build_device_registration_response(registered, config):
    availability = build_push_availability(config)
    return {
        "code": 0 if registered else 1,
        "success": bool(registered),
        "data": dict({
            "device_registered": bool(registered)
        }, **availability)
    }


def build_live_activity_registration_response(registered, config):
    availability = build_push_availability(config)
    return {
        "code": 0 if registered else 1,
        "success": bool(registered),
        "data": dict({
            "activity_registered": bool(registered)
        }, **availability)
    }


def build_content_state(title, speed, state, progress):
    return {
        "title": title or "NASTOOL 下载",
        "speedText": speed or "",
        "state": state or "",
        "progress": clamp_progress(progress),
        "updatedAt": time.time()
    }


def build_live_activity_payload(event, title, speed, state, progress, timestamp=None):
    if event not in ["update", "end"]:
        raise ValueError("event must be update or end")
    payload = {
        "aps": {
            "timestamp": int(timestamp or time.time()),
            "event": event,
            "content-state": build_content_state(
                title=title,
                speed=speed,
                state=state,
                progress=progress
            )
        }
    }
    if event == "end":
        payload["aps"]["dismissal-date"] = int(timestamp or time.time()) + 60
    return payload


def build_download_completion_notification(title):
    display_title = title or "下载任务"
    return {
        "aps": {
            "alert": {
                "title": "下载完成",
                "body": "%s 已完成下载" % display_title
            },
            "sound": "default"
        },
        "target": "downloads"
    }

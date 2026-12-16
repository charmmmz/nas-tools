# -*- coding: utf-8 -*-

import json

from app.mobile_push import normalize_apns_token, now_text

# A token disabled by APNs (0) can be refreshed automatically. An explicit
# device opt-out must survive both token rotation and background registration.
PUSH_PAUSED = -1


class MemoryMobilePushStore:
    """
    Lightweight store used by tests and monitor fakes.
    """
    def __init__(self):
        self.devices = {}
        self.activities = {}
        self.ended_download_ids = []
        self.notification_events = set()

    def register_device(self, device_id, user_name, device_token, bundle_id, environment, app_version):
        token = normalize_apns_token(device_token)
        self.devices[device_id] = {
            "device_id": device_id,
            "user_name": user_name,
            "device_token": token,
            "bundle_id": bundle_id,
            "environment": environment,
            "app_version": app_version,
            "enabled": True,
            "update_time": now_text()
        }
        return self.devices[device_id]

    def register_live_activity(self, device_id, activity_id, download_id, push_token,
                               environment, title, state, progress, speed):
        token = normalize_apns_token(push_token)
        key = (device_id, activity_id)
        self.activities[key] = {
            "device_id": device_id,
            "activity_id": activity_id,
            "download_id": download_id,
            "push_token": token,
            "environment": environment,
            "title": title,
            "state": state,
            "progress": progress,
            "speed": speed,
            "last_payload": "",
            "last_push_time": "",
            "ended": False,
            "end_reason": "",
            "update_time": now_text()
        }
        return self.activities[key]

    def list_active_activities(self):
        return [{**activity, "bundle_id": self.devices.get(activity["device_id"], {}).get("bundle_id")}
                for activity in self.activities.values() if not activity.get("ended")]

    def list_enabled_devices(self):
        return [device for device in self.devices.values() if device.get("enabled") and device.get("device_token")]

    def notification_event_exists(self, event_type, event_key):
        return (event_type, event_key) in self.notification_events

    def mark_notification_event_sent(self, event_type, event_key, title, note=""):
        if self.notification_event_exists(event_type, event_key):
            return False
        self.notification_events.add((event_type, event_key))
        return True

    def mark_activity_ended(self, device_id, activity_id, reason="finished"):
        activity = self.activities.get((device_id, activity_id))
        if not activity:
            return False
        activity["ended"] = True
        activity["end_reason"] = reason
        activity["update_time"] = now_text()
        self.ended_download_ids.append(activity.get("download_id"))
        return True


class MobilePushStore:
    def __init__(self, db=None):
        if db is None:
            from app.db import MainDb
            db = MainDb()
        self._db = db

    def device_push_allowed(self, device_id, user_name):
        from app.db.models import MOBILEDEVICE

        device = self._db.query(MOBILEDEVICE).filter(MOBILEDEVICE.DEVICE_ID == device_id).first()
        if device and device.USER_NAME != user_name:
            return None
        return device is None or device.ENABLED != PUSH_PAUSED

    def set_device_push_allowed(self, device_id, user_name, allowed):
        from app.db.models import MOBILEDEVICE

        device = self._db.query(MOBILEDEVICE).filter(MOBILEDEVICE.DEVICE_ID == device_id).first()
        if device and device.USER_NAME != user_name:
            return False
        if not device:
            # Live activities may exist even before a normal alert token does.
            device = MOBILEDEVICE(DEVICE_ID=device_id, USER_NAME=user_name)
            self._db.insert(device)
        if not allowed:
            device.ENABLED = PUSH_PAUSED
        elif device.ENABLED != 1:
            # Wait for a fresh registration rather than reviving an invalid token.
            device.ENABLED = 0
        device.UPDATE_TIME = now_text()
        self._db.commit()
        return True

    def register_device(self, device_id, user_name, device_token, bundle_id, environment, app_version):
        from app.db.models import MOBILEDEVICE

        token = normalize_apns_token(device_token)
        update_time = now_text()
        record = self._db.query(MOBILEDEVICE).filter(MOBILEDEVICE.DEVICE_ID == device_id).first()
        if record:
            if record.USER_NAME != user_name and (not token or token != record.DEVICE_TOKEN):
                return False
            if record.ENABLED == PUSH_PAUSED:
                return False
            record.USER_NAME = user_name
            record.DEVICE_TOKEN = token
            record.BUNDLE_ID = bundle_id
            record.ENVIRONMENT = environment
            record.APP_VERSION = app_version
            record.ENABLED = 1
            record.UPDATE_TIME = update_time
        else:
            self._db.insert(MOBILEDEVICE(
                DEVICE_ID=device_id,
                USER_NAME=user_name,
                DEVICE_TOKEN=token,
                BUNDLE_ID=bundle_id,
                ENVIRONMENT=environment,
                APP_VERSION=app_version,
                ENABLED=1,
                UPDATE_TIME=update_time
            ))
        self._db.commit()
        return True

    def register_live_activity(self, device_id, activity_id, download_id, push_token,
                               environment, title, state, progress, speed):
        from app.db.models import MOBILELIVEACTIVITY

        token = normalize_apns_token(push_token)
        update_time = now_text()
        record = self._db.query(MOBILELIVEACTIVITY).filter(
            MOBILELIVEACTIVITY.DEVICE_ID == device_id,
            MOBILELIVEACTIVITY.ACTIVITY_ID == activity_id
        ).first()
        if record:
            record.DOWNLOAD_ID = download_id
            record.PUSH_TOKEN = token
            record.ENVIRONMENT = environment
            record.TITLE = title
            record.STATE = state
            record.PROGRESS = progress
            record.SPEED = speed
            record.ENDED = 0
            record.END_REASON = ""
            record.UPDATE_TIME = update_time
        else:
            self._db.insert(MOBILELIVEACTIVITY(
                DEVICE_ID=device_id,
                ACTIVITY_ID=activity_id,
                DOWNLOAD_ID=download_id,
                PUSH_TOKEN=token,
                ENVIRONMENT=environment,
                TITLE=title,
                STATE=state,
                PROGRESS=progress,
                SPEED=speed,
                LAST_PAYLOAD="",
                LAST_PUSH_TIME="",
                ENDED=0,
                END_REASON="",
                UPDATE_TIME=update_time
            ))
        self._db.commit()
        return True

    def list_active_activities(self):
        from app.db.models import MOBILEDEVICE, MOBILELIVEACTIVITY

        rows = self._db.query(MOBILELIVEACTIVITY, MOBILEDEVICE).outerjoin(
            MOBILEDEVICE, MOBILELIVEACTIVITY.DEVICE_ID == MOBILEDEVICE.DEVICE_ID
        ).filter(MOBILELIVEACTIVITY.ENDED != 1).all()
        activities = []
        for activity, device in rows:
            if device and device.ENABLED == PUSH_PAUSED:
                continue
            activities.append({
                "device_id": activity.DEVICE_ID,
                "activity_id": activity.ACTIVITY_ID,
                "download_id": activity.DOWNLOAD_ID,
                "push_token": activity.PUSH_TOKEN,
                "device_token": device.DEVICE_TOKEN if device else "",
                "bundle_id": device.BUNDLE_ID if device else "",
                "environment": activity.ENVIRONMENT,
                "title": activity.TITLE,
                "state": activity.STATE,
                "progress": activity.PROGRESS,
                "speed": activity.SPEED,
                "last_payload": activity.LAST_PAYLOAD,
                "last_push_time": activity.LAST_PUSH_TIME,
                "ended": bool(activity.ENDED),
                "end_reason": activity.END_REASON,
                "update_time": activity.UPDATE_TIME
            })
        return activities

    def update_activity_push_state(self, device_id, activity_id, payload, pushed_at):
        from app.db.models import MOBILELIVEACTIVITY

        ret = self._db.query(MOBILELIVEACTIVITY).filter(
            MOBILELIVEACTIVITY.DEVICE_ID == device_id,
            MOBILELIVEACTIVITY.ACTIVITY_ID == activity_id
        ).update({
            "LAST_PAYLOAD": json.dumps(payload, ensure_ascii=False, sort_keys=True),
            "LAST_PUSH_TIME": pushed_at,
            "UPDATE_TIME": now_text()
        })
        self._db.commit()
        return ret

    def list_enabled_devices(self):
        from app.db.models import MOBILEDEVICE

        rows = self._db.query(MOBILEDEVICE).filter(
            MOBILEDEVICE.ENABLED == 1
        ).all()
        return [{
            "device_id": row.DEVICE_ID,
            "user_name": row.USER_NAME,
            "device_token": row.DEVICE_TOKEN,
            "bundle_id": row.BUNDLE_ID,
            "environment": row.ENVIRONMENT,
            "app_version": row.APP_VERSION,
            "enabled": bool(row.ENABLED),
            "update_time": row.UPDATE_TIME
        } for row in rows if row.DEVICE_TOKEN]

    def notification_event_exists(self, event_type, event_key):
        from app.db.models import MOBILENOTIFICATIONEVENT

        return self._db.query(MOBILENOTIFICATIONEVENT).filter(
            MOBILENOTIFICATIONEVENT.EVENT_TYPE == event_type,
            MOBILENOTIFICATIONEVENT.EVENT_KEY == event_key
        ).first() is not None

    def mark_notification_event_sent(self, event_type, event_key, title, note=""):
        from app.db.models import MOBILENOTIFICATIONEVENT
        from sqlalchemy.exc import IntegrityError

        if self.notification_event_exists(event_type, event_key):
            return False
        try:
            self._db.insert(MOBILENOTIFICATIONEVENT(
                EVENT_TYPE=event_type,
                EVENT_KEY=event_key,
                TITLE=title,
                CREATE_TIME=now_text(),
                NOTE=note
            ))
            self._db.commit()
            return True
        except IntegrityError:
            self._db.rollback()
            return False

    def mark_activity_ended(self, device_id, activity_id, reason="finished"):
        from app.db.models import MOBILELIVEACTIVITY

        ret = self._db.query(MOBILELIVEACTIVITY).filter(
            MOBILELIVEACTIVITY.DEVICE_ID == device_id,
            MOBILELIVEACTIVITY.ACTIVITY_ID == activity_id
        ).update({
            "ENDED": 1,
            "END_REASON": reason,
            "UPDATE_TIME": now_text()
        })
        self._db.commit()
        return ret

    def disable_device(self, device_id):
        from app.db.models import MOBILEDEVICE

        ret = self._db.query(MOBILEDEVICE).filter(
            MOBILEDEVICE.DEVICE_ID == device_id, MOBILEDEVICE.ENABLED == 1
        ).update({
            "ENABLED": 0,
            "UPDATE_TIME": now_text()
        })
        self._db.commit()
        return ret

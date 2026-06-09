# -*- coding: utf-8 -*-

import json

from app.mobile_push import build_download_completion_notification, build_live_activity_payload, now_text


FINISHED_STATES = {"finished", "complete", "completed", "seeding", "seed_pending"}


class MobileDownloadMonitor:
    def __init__(self, store=None, downloader=None, sender=None, config=None):
        self.store = store or self._default_store()
        self.downloader = downloader or self._default_downloader()
        self.config = config or ({} if sender else self._default_config())
        self.sender = sender or self._default_sender(self.config)

    def run_once(self):
        activities = self.store.list_active_activities()
        if not activities:
            return
        tasks = self._tasks_by_id()
        for activity in activities:
            task = tasks.get(str(activity.get("download_id")))
            if not task:
                self._end_missing(activity)
                continue
            payload = self._payload_for_task(task)
            if self._is_finished(task):
                self._end_finished(activity, payload, task)
                continue
            if self._payload_changed(activity, payload):
                result = self.sender.send_live_activity(activity.get("push_token"), payload)
                if result.ok:
                    self.store.update_activity_push_state(
                        activity.get("device_id"),
                        activity.get("activity_id"),
                        payload,
                        now_text()
                    )

    def _tasks_by_id(self):
        tasks = self.downloader.get_downloading_progress() or []
        return {str(task.get("id")): task for task in tasks if task and task.get("id") is not None}

    def _payload_for_task(self, task, event="update"):
        return build_live_activity_payload(
            event=event,
            title=task.get("title") or task.get("name") or "NASTOOL 下载",
            speed=task.get("speed") or "",
            state=task.get("state") or "",
            progress=task.get("progress") or 0
        )

    @staticmethod
    def _payload_changed(activity, payload):
        current = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        return current != (activity.get("last_payload") or "")

    @staticmethod
    def _is_finished(task):
        try:
            progress = float(task.get("progress") or 0)
        except (TypeError, ValueError):
            progress = 0
        state = str(task.get("state") or "").lower()
        return progress >= 100 or state in FINISHED_STATES

    def _end_finished(self, activity, update_payload, task):
        end_payload = build_live_activity_payload(
            event="end",
            title=task.get("title") or task.get("name") or "NASTOOL 下载",
            speed=task.get("speed") or "",
            state=task.get("state") or "Finished",
            progress=100
        )
        result = self.sender.send_live_activity(activity.get("push_token"), end_payload)
        if result.ok:
            device_token = activity.get("device_token")
            if device_token:
                self.sender.send_alert(
                    device_token,
                    build_download_completion_notification(task.get("title") or task.get("name"))
                )
            self.store.mark_activity_ended(activity.get("device_id"), activity.get("activity_id"), "finished")

    def _end_missing(self, activity):
        try:
            progress = float(activity.get("progress") or 0)
        except (TypeError, ValueError):
            progress = 0
        if progress < 95:
            self.store.mark_activity_ended(activity.get("device_id"), activity.get("activity_id"), "removed")
            return

        title = activity.get("title") or "NASTOOL 下载"
        end_payload = build_live_activity_payload(
            event="end",
            title=title,
            speed=activity.get("speed") or "",
            state="Finished",
            progress=100
        )
        result = self.sender.send_live_activity(activity.get("push_token"), end_payload)
        if result.ok:
            device_token = activity.get("device_token")
            if device_token:
                self.sender.send_alert(
                    device_token,
                    build_download_completion_notification(title)
                )
            self.store.mark_activity_ended(activity.get("device_id"), activity.get("activity_id"), "finished")

    @staticmethod
    def _default_store():
        from app.mobile_push_store import MobilePushStore
        return MobilePushStore()

    @staticmethod
    def _default_downloader():
        from app.downloader import Downloader
        return Downloader()

    @staticmethod
    def _default_config():
        from app.conf import SystemConfig
        return SystemConfig().get_system_config("MobilePush") or {}

    @staticmethod
    def _default_sender(config):
        from app.mobile_apns import APNsClient
        return APNsClient(config)

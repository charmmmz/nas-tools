# -*- coding: utf-8 -*-

import hashlib
import json

from app.mobile_download_monitor import FINISHED_STATES


class MobileDownloadCompletionMonitor:
    def __init__(self, downloader=None, notifier=None, config=None):
        self.config = config if config is not None else self._default_config()
        self.downloader = downloader or self._default_downloader()
        self.notifier = notifier or self._default_notifier(self.config)

    def run_once(self):
        if not self.config.get("enabled"):
            return
        if not self.config.get("completion_notifications_enabled", False):
            return

        for task in self.downloader.get_downloading_progress() or []:
            if not task or not self._is_finished(task):
                continue
            title = task.get("title") or task.get("name") or "下载任务"
            self.notifier.notify(
                event_type="download_completed",
                event_key=self._event_key(task),
                title="下载完成",
                body="%s 已完成下载" % title,
                target="downloads"
            )

    @staticmethod
    def _is_finished(task):
        try:
            progress = float(task.get("progress") or 0)
        except (TypeError, ValueError):
            progress = 0
        state = str(task.get("state") or "").lower()
        return progress >= 100 or state in FINISHED_STATES

    @staticmethod
    def _event_key(task):
        for key in ["id", "hash", "download_id", "gid"]:
            value = task.get(key)
            if value:
                return str(value)
        payload = {
            "name": task.get("name") or task.get("title") or "",
            "save_path": task.get("save_path") or "",
            "size": task.get("size") or ""
        }
        raw_key = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        return "task:%s" % hashlib.sha1(raw_key.encode("utf-8")).hexdigest()

    @staticmethod
    def _default_config():
        from app.conf import SystemConfig
        return SystemConfig().get_system_config("MobilePush") or {}

    @staticmethod
    def _default_downloader():
        from app.downloader import Downloader
        return Downloader()

    @staticmethod
    def _default_notifier(config):
        from app.mobile_event_notifier import MobileEventNotifier
        return MobileEventNotifier(config=config)


def run_mobile_download_completion_monitor():
    MobileDownloadCompletionMonitor().run_once()

# -*- coding: utf-8 -*-

import json

from app.download_media_identity import build_download_identity_index, download_lookup_id, find_download_identity_for_torrent, \
    merge_download_identity, tmdb_key
from app.mobile_push import build_live_activity_media_info_text, build_live_activity_payload, \
    live_activity_display_title, matches_push_app, now_text
from app.search_result_scope import normalize_media_type
from app.utils import ExceptionUtils


FINISHED_STATES = {"finished", "complete", "completed", "seeding", "seed_pending"}


class MobileDownloadMonitor:
    def __init__(
            self,
            store=None,
            downloader=None,
            sender=None,
            config=None,
            event_notifier=None,
            dbhelper=None,
            media_handler=None
    ):
        self.store = store or self._default_store()
        self.downloader = downloader or self._default_downloader()
        self.config = config if config is not None else ({} if sender else self._default_config())
        self.sender = sender or self._default_sender(self.config)
        self.event_notifier = event_notifier or self._default_event_notifier(self.store, self.sender, self.config)
        self.dbhelper = dbhelper
        self.media_handler = media_handler
        self._load_default_dbhelper = dbhelper is None and sender is None
        self._load_default_media_handler = media_handler is None and sender is None
        self._respect_config = config is not None or sender is None

    def run_once(self):
        if self._respect_config:
            if not self.config.get("enabled"):
                return
            if not self.config.get("live_activity_updates_enabled", False):
                return
        activities = [item for item in self.store.list_active_activities() if matches_push_app(item, self.config)]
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
        self._merge_saved_media_identities(tasks)
        return {str(task.get("id")): task for task in tasks if task and task.get("id") is not None}

    def _merge_saved_media_identities(self, tasks):
        if not tasks:
            return
        identity_index = self._download_identity_index(tasks)
        for task in tasks:
            identity = find_download_identity_for_torrent(task, identity_index)
            if identity:
                merge_download_identity(task, identity)
            if not tmdb_key(task.get("type"), task.get("tmdbid")) and self._needs_media_recognition(task):
                self._merge_recognized_media_info(task)

    def _download_identity_index(self, tasks):
        dbhelper = self._identity_dbhelper()
        if not dbhelper:
            return build_download_identity_index([])
        download_ids = [download_lookup_id(task) for task in tasks if task and task.get("id")]
        torrent_names = [task.get("name") for task in tasks if task and task.get("name")]
        try:
            records = dbhelper.get_download_media_identities(download_ids=download_ids, torrent_names=torrent_names)
            return build_download_identity_index(records)
        except Exception as err:
            ExceptionUtils.exception_traceback(err)
            return build_download_identity_index([])

    @staticmethod
    def _needs_media_recognition(task):
        if not task:
            return False
        has_technical_info = any(
            str(task.get(key) or "").strip()
            for key in (
                "respix", "pix", "restype", "effect", "reseffect",
                "video_codec", "video_encode", "audio_codec", "audio_encode"
            )
        )
        return not (
            str(task.get("title") or "").strip()
            and str(task.get("image") or "").strip()
            and has_technical_info
        )

    def _merge_recognized_media_info(self, task):
        name = str(task.get("name") or "").strip()
        media_handler = self._media_handler()
        if not name or not media_handler:
            return
        try:
            media_info = media_handler.get_media_info(title=name)
        except Exception as err:
            ExceptionUtils.exception_traceback(err)
            return
        if not media_info:
            return

        self._set_task_value(task, "title", self._recognized_title(media_info))
        self._set_task_value(task, "image", self._call_media_info(media_info, "get_poster_image"))
        self._set_task_value(task, "tmdbid", getattr(media_info, "tmdb_id", ""))
        media_type = normalize_media_type(getattr(media_info, "type", ""))
        self._set_task_value(task, "type", media_type)
        self._set_task_value(task, "media_type", media_type)
        self._set_task_value(task, "year", getattr(media_info, "year", ""))
        self._set_task_value(task, "respix", getattr(media_info, "resource_pix", ""))
        self._set_task_value(task, "restype", getattr(media_info, "resource_type", ""))
        self._set_task_value(task, "effect", getattr(media_info, "resource_effect", ""))
        self._set_task_value(task, "video_codec", getattr(media_info, "video_encode", ""))
        self._set_task_value(task, "audio_codec", getattr(media_info, "audio_encode", ""))

    @staticmethod
    def _recognized_title(media_info):
        season_episode = MobileDownloadMonitor._call_media_info(media_info, "get_season_episode_string")
        if getattr(media_info, "tmdb_info", None):
            return "%s %s" % (
                MobileDownloadMonitor._call_media_info(media_info, "get_title_string"),
                season_episode
            )
        year = str(getattr(media_info, "year", "") or "").strip()
        name = MobileDownloadMonitor._call_media_info(media_info, "get_name")
        if year:
            return "%s (%s) %s" % (name, year, season_episode)
        return "%s %s" % (name, season_episode)

    @staticmethod
    def _call_media_info(media_info, method_name):
        method = getattr(media_info, method_name, None)
        if not method:
            return ""
        try:
            return method()
        except Exception:
            return ""

    @staticmethod
    def _set_task_value(task, key, value):
        if str(task.get(key) or "").strip():
            return
        text = str(value or "").strip()
        if text and text not in ("None", "null"):
            task[key] = text

    def _identity_dbhelper(self):
        if self.dbhelper is not None:
            return self.dbhelper
        if not self._load_default_dbhelper:
            return None
        self.dbhelper = self._default_dbhelper()
        return self.dbhelper

    def _media_handler(self):
        if self.media_handler is not None:
            return self.media_handler
        if not self._load_default_media_handler:
            return None
        self.media_handler = self._default_media_handler()
        return self.media_handler

    def _payload_for_task(self, task, event="update"):
        return build_live_activity_payload(
            event=event,
            title=live_activity_display_title(task),
            speed=task.get("speed") or "",
            state=task.get("state") or "",
            progress=task.get("progress") or 0,
            media_info_text=build_live_activity_media_info_text(task),
            poster_url=task.get("image") or ""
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
            title=live_activity_display_title(task),
            speed=task.get("speed") or "",
            state=task.get("state") or "Finished",
            progress=100,
            media_info_text=build_live_activity_media_info_text(task),
            poster_url=task.get("image") or ""
        )
        result = self.sender.send_live_activity(activity.get("push_token"), end_payload)
        if result.ok:
            self._notify_completion(
                download_id=activity.get("download_id"),
                title=live_activity_display_title(task)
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

        title = activity.get("title") or "Row 9 下载"
        end_payload = build_live_activity_payload(
            event="end",
            title=title,
            speed=activity.get("speed") or "",
            state="Finished",
            progress=100
        )
        result = self.sender.send_live_activity(activity.get("push_token"), end_payload)
        if result.ok:
            self._notify_completion(
                download_id=activity.get("download_id"),
                title=title
            )
            self.store.mark_activity_ended(activity.get("device_id"), activity.get("activity_id"), "finished")

    def _notify_completion(self, download_id, title):
        if not self.config.get("completion_notifications_enabled", False):
            return
        self.event_notifier.notify(
            event_type="download_completed",
            event_key=str(download_id or title or ""),
            title="下载完成",
            body="%s 已完成下载" % (title or "下载任务"),
            target="downloads"
        )

    @staticmethod
    def _default_store():
        from app.mobile_push_store import MobilePushStore
        return MobilePushStore()

    @staticmethod
    def _default_downloader():
        from app.downloader import Downloader
        return Downloader()

    @staticmethod
    def _default_dbhelper():
        from app.helper import DbHelper
        return DbHelper()

    @staticmethod
    def _default_media_handler():
        from app.media import Media
        return Media()

    @staticmethod
    def _default_config():
        from app.conf import SystemConfig
        return SystemConfig().get_system_config("MobilePush") or {}

    @staticmethod
    def _default_sender(config):
        from app.mobile_apns import APNsClient
        return APNsClient(config)

    @staticmethod
    def _default_event_notifier(store, sender, config):
        from app.mobile_event_notifier import MobileEventNotifier
        return MobileEventNotifier(store=store, config=config)


def run_mobile_download_monitor():
    MobileDownloadMonitor().run_once()

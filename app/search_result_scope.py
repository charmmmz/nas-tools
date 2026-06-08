# -*- coding: utf-8 -*-

import os
import sqlite3
import uuid
from threading import RLock


_SEARCH_TASKS = {}
_TASK_LOCK = RLock()


def new_search_id():
    """
    生成一次资源搜索的结果集标识。
    """
    return uuid.uuid4().hex


def ensure_search_result_scope_schema(db_location):
    """
    兜底保证旧库具备按搜索轮次隔离结果所需的字段和索引。
    """
    if not db_location or not os.path.exists(db_location):
        return

    with sqlite3.connect(db_location) as conn:
        table = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='SEARCH_RESULT_INFO'"
        ).fetchone()
        if not table:
            return

        columns = {row[1] for row in conn.execute("PRAGMA table_info('SEARCH_RESULT_INFO')")}
        if "SEARCH_ID" not in columns:
            conn.execute('ALTER TABLE "SEARCH_RESULT_INFO" ADD COLUMN "SEARCH_ID" TEXT')

        conn.execute(
            'CREATE INDEX IF NOT EXISTS "ix_SEARCH_RESULT_INFO_SEARCH_ID" '
            'ON "SEARCH_RESULT_INFO" ("SEARCH_ID")'
        )


def search_result_matches(item, search_id=None):
    """
    判断搜索结果记录是否属于指定结果集。
    """
    if not search_id:
        return True
    return getattr(item, "SEARCH_ID", None) == search_id


def start_search_task(search_id, keyword=None):
    """
    记录一个后台 Web 搜索任务已开始。
    """
    with _TASK_LOCK:
        _SEARCH_TASKS[search_id] = {
            "search_id": search_id,
            "keyword": keyword,
            "state": "running",
            "code": None,
            "msg": "",
        }


def finish_search_task(search_id, code=0, msg=""):
    """
    记录一个后台 Web 搜索任务已结束。
    """
    with _TASK_LOCK:
        task = _SEARCH_TASKS.setdefault(search_id, {
            "search_id": search_id,
            "keyword": None,
        })
        task.update({
            "state": "finished",
            "code": code,
            "msg": msg or "",
        })


def get_search_task(search_id):
    """
    查询后台 Web 搜索任务状态。
    """
    with _TASK_LOCK:
        task = _SEARCH_TASKS.get(search_id)
        return dict(task) if task else None

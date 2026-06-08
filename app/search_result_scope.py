# -*- coding: utf-8 -*-

import uuid
from threading import RLock


_SEARCH_TASKS = {}
_TASK_LOCK = RLock()


def new_search_id():
    """
    生成一次资源搜索的结果集标识。
    """
    return uuid.uuid4().hex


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

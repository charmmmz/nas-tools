"""Small, account-scoped projections for native film rows."""
import json
import os
import re
from shutil import disk_usage

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.activity import ActivityLog, ISSUES, Task, WORKING
from web.backend.film_search import resolution


def download_locations(downloader):
    """Only measure configured local mappings. Never accept a client-supplied path."""
    result = []
    for path in sorted(set(downloader.get_download_dirs() or [])):
        mapped = downloader.get_download_visit_dir(path)
        free = None
        try:
            if mapped and os.path.isabs(mapped) and os.path.isdir(mapped):
                free = disk_usage(mapped).free
        except OSError:
            pass
        result.append({"path": path, "free": free})
    return {"locations": result}


def shelf_spec(row):
    if row.ITEM_TYPE.lower() != "movie":
        return {}
    name = re.split(r"[/\\]", row.PATH or "")[-1]
    effect = re.search(r"(?i)(?<!\w)(dolby[ ._-]?vision|dv|hdr10\+?|hdr|sdr)(?!\w)", name)
    return {"resolution": resolution(name), "effect": effect[1].upper() if effect else ""}


def enrich_results(items, owner, admin):
    """Use the latest outstanding task per exact media type and ID, in one query."""
    films = {f'{item["type"]}:{item["tmdbid"]}': item for item in items if item["tmdbid"].isdigit()}
    if not films:
        return
    store = ActivityLog()
    with Session(store.engine) as db:
        identity = func.json_extract(Task.media, "$.type") + ":" + func.json_extract(Task.media, "$.tmdbid")
        latest = (store.scope(db, owner, admin)
                  .filter(identity.in_(films), Task.state.in_(WORKING + ISSUES + ("match",)))
                  .with_entities(func.max(Task.latest)).group_by(identity))
        for task in store.scope(db, owner, admin).filter(Task.latest.in_(latest)):
            media = json.loads(task.media)
            item = films[f'{media["type"]}:{media["tmdbid"]}']
            item["task"] = {
                "state": task.state, "episode": media.get("episode"),
                "resolution": media.get("resolution"), "effect": media.get("effect"),
                "progress": json.loads(task.live or "{}").get("progress"),
            }

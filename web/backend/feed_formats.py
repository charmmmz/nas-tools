"""Restricted parser templates shared by previews and saved feed configurations."""

import json
import re
from app.db.models import CONFIGRSSPARSER, CONFIGUSERRSS
from app.subscription_filters import subscription_revision


def build(data):
    def path(key, default):
        raw = data.get(key) or default
        if not isinstance(raw, str) or not re.fullmatch(r"[\w-]+(?:\.[\w-]+){0,7}", raw):
            raise ValueError()
        return "$." + raw

    if data.get("mode") == "json":
        return {
            "list": path("listPath", "items"),
            "item": {
                "title": {"path": path("titlePath", "title")},
                "link": {"path": path("detailPath", "link")},
                "enclosure": {"path": path("filePath", "url")},
            },
        }
    from web.backend.subscriptions import mapping

    return mapping(data.get("mode"))


def describe(p):
    item = {
        "title": p.NAME,
        "id": p.ID,
        "revision": subscription_revision(p),
        "configured": bool(p.PARAMS),
        "editable": False,
    }
    if p.SYSDEF != "N":
        return item
    try:
        fmt = json.loads(p.FORMAT)
        if p.TYPE == "JSON":
            item.update(
                mode="json",
                listPath=fmt["list"][2:],
                **{
                    k: fmt["item"][name]["path"][2:]
                    for k, name in (("titlePath", "title"), ("detailPath", "link"), ("filePath", "enclosure"))
                },
            )
        elif p.TYPE == "XML":
            item["mode"] = "link" if fmt == build({"mode": "link"}) else "enclosure"
        if fmt == build(item):
            item["editable"] = True
    except (TypeError, KeyError, ValueError):
        pass
    return item


def sample(raw, fmt):
    def pick(o, path):
        for key in path[2:].split("."):
            if not isinstance(o, dict):
                return None
            o = o.get(key)
        return o

    rows = pick(json.loads(raw), fmt["list"])
    if not isinstance(rows, list):
        raise ValueError()
    return {
        "items": [
            {
                "title": str(pick(r, fmt["item"]["title"]["path"]) or "")[:240],
                "linked": bool(pick(r, fmt["item"]["enclosure"]["path"])),
            }
            for r in rows[:20]
        ]
    }


def write(db, data, delete=False):
    rid = data.get("id")
    if rid is not None:
        if type(rid) != int:
            raise ValueError()
        row = db.get(CONFIGRSSPARSER, rid)
        if not row or subscription_revision(row) != data.get("revision") or not describe(row)["editable"]:
            return {"msg": "解析器已更改或仅支持读取"}, 409
        used = db.query(CONFIGUSERRSS).filter_by(PARSER=str(rid))
        if delete:
            if used.first():
                return {"msg": "请先解除订阅源对该解析器的引用"}, 409
            db.delete(row)
            return
        if used.filter_by(STATE="Y").first():
            return {"msg": "请先暂停使用该解析器的订阅源"}, 409
    else:
        if delete:
            raise ValueError()
        row = CONFIGRSSPARSER(SYSDEF="N")
        db.add(row)
    title = data.get("title", "").strip()
    if (
        not title
        or len(title) > 60
        or db.query(CONFIGRSSPARSER)
        .filter(CONFIGRSSPARSER.NAME == title, CONFIGRSSPARSER.ID != row.ID)
        .first()
    ):
        raise ValueError()
    params = data.get("params", "")
    if params:
        if (
            not re.fullmatch(r"[\w.~%+-]+=[\w.~%+-]*(?:&[\w.~%+-]+=[\w.~%+-]*)*", params)
            or len(params) > 1024
        ):
            raise ValueError()
        row.PARAMS = params
    elif data.get("clearParams") is True:
        row.PARAMS = None
    row.NAME = title
    row.TYPE = "JSON" if data.get("mode") == "json" else "XML"
    row.FORMAT = json.dumps(build(data))

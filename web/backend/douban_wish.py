"""Admin-only shared preferences and a side-effect free version preview."""
from copy import deepcopy

from flask import request, current_app

from app.douban_wish import CHOICES, DEFAULTS, rank, valid_preferences
from config import Config
from web.backend.management import _settings_lock
from web.backend.studio import revision
from web.security import is_admin

SAMPLES = {
    "film": [
        ("2160", "Blu-ray", "Dolby Vision", ["TrueHD", "Atmos"], "48.6"),
        ("2160", "WEB-DL", "HDR10+", ["DD+", "Atmos"], "18.2"),
        ("1080", "Blu-ray", "SDR", ["DTS-HD MA"], "12.8"),
    ],
    "tv": [
        ("2160", "WEB-DL", "Dolby Vision", ["DD+", "Atmos"], "7.6"),
        ("1080", "WEB-DL", "HDR10+", ["DD+", "Atmos"], "3.2"),
        ("1080", "Blu-ray", "SDR", ["DTS-HD MA"], "5.8"),
    ],
}


def label(res):
    return "4K" if res == "2160" else res + "p"


def preview(prefs, kind, scene):
    rule = prefs[kind]
    existing = scene == "in"
    skip = existing and (rule["library"] == "skip" or rule["target"] == "1080")
    editions = []
    for res, src, hdr, audio, size in SAMPLES[kind]:
        if scene == "hd" and res != "1080":
            continue
        weight = rank(rule, res, src, [hdr], audio, 1080 if existing else 0)
        editions.append((weight, dict(title=f"{label(res)} · {src}", details=" · ".join([hdr, *audio]),
                                     size=size + " GB", chosen=False)))
    editions.sort(key=lambda item: item[0] or (-1, 0), reverse=True)
    best, winner = editions[0]
    status = "skip"
    if not prefs["enabled"]:
        title, reason = "自动追更已关闭", "保留偏好，新增想看不会自动下载或追更。"
    elif skip:
        title, reason = "跳过这部作品", "片库已有 1080p 版本，保留现有文件。"
    elif best is None:
        status, title, reason = "wait", "继续等待 4K", "当前只有 1080p，保留追更，暂不下载。"
    else:
        status = "take"
        winner["chosen"] = True
        title = ("可升级至 " if existing else "会选择 ") + winner["title"]
        if existing:
            reason = "片库已有 1080p 版本，只升级到更高分辨率。"
        elif not best[0]:
            reason = "没有找到 4K，按设置接受 1080p。"
        else:
            reason = ("不限分辨率" if rule["target"] == "0" else "符合目标分辨率")
            reason += f"，命中 {best[1]} 项版本偏好。" if best[1] else "，不强制匹配其他偏好。"
    return dict(status=status, title=title, reason=reason, items=[item for _, item in editions])


def snapshot():
    cfg = Config().get_config("douban") or {}
    users = cfg.get("users") or []
    if not isinstance(users, list):
        users = [users]
    types = cfg.get("types") or []
    if isinstance(types, str):
        types = types.split(",")
    interval, days = str(cfg.get("interval") or ""), str(cfg.get("days") or "")
    warning = ""
    if not any(str(u or "").strip() for u in users):
        warning = "未填写豆瓣用户 ID。请在 Web 端「豆瓣」中配置账号后再同步。"
    elif "wish" not in [str(v).strip() for v in types]:
        warning = "请先在 Web 端「豆瓣」的同步范围中勾选「想看」。"
    elif not all(v.isdecimal() and int(v) > 0 for v in (interval, days)):
        warning = "请先在 Web 端「豆瓣」中设置同步间隔和天数。"
    prefs = cfg.get("wish_preferences")
    configured = prefs is not None
    if not valid_preferences(prefs):
        prefs = dict(enabled=not configured and bool(cfg.get("auto_rss")), **DEFAULTS)
    return dict(revision=revision(cfg), configured=configured, preferences=prefs, choices=CHOICES,
                warning=warning, interval=interval if interval.isdecimal() else "",
                days=days if days.isdecimal() else "")


def register(ui, access):
    @ui.route("/api/web/douban-wish", methods=["GET", "POST"])
    @access(mobile="douban-wish", mobile_methods=("GET", "POST"))
    def douban_wish_settings():
        if not is_admin():
            return {"msg": "仅管理员可管理豆瓣想看偏好"}, 403
        if request.method == "GET":
            return snapshot()
        body = request.get_json()
        prefs = body.get("preferences")
        if not valid_preferences(prefs):
            return {"msg": "请检查电影和剧集的追更偏好"}, 400
        if body.get("action") == "preview":
            kind, scene = body.get("kind"), body.get("scene")
            if kind not in ("film", "tv") or scene not in ("all", "hd", "in"):
                return {"msg": "预览条件无效"}, 400
            return preview(prefs, kind, scene)
        if body.get("action") != "save" or body.get("confirm") is not True:
            return {"msg": "请先确认保存"}, 400
        with _settings_lock:
            if body.get("revision") != snapshot()["revision"]:
                return {"msg": "豆瓣设置已在其他地方更改，请重新读取后核对"}, 409
            config = Config()
            original = config.get_config()
            updated = deepcopy(original)
            updated["douban"] = dict(updated.get("douban") or {}, wish_preferences=prefs)
            try:
                config.save_config(updated)
            except Exception as error:
                current_app.logger.warning("Douban preferences save failed: %s", type(error).__name__)
                return {"msg": "未能确认保存结果，请重新读取后核对"}, 503
            return snapshot()

"""User-scoped launch preferences. Never treat a user-supplied path as a redirect."""

from flask import request
from flask_login import current_user
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db.main_db import _Engine
from app.db.models import WebHome
from web.security import account_key

DESTINATIONS = {
    "discover": {"探索"},
    "following": {"订阅管理"},
    "library": {"我的媒体库"},
    "activity": {"媒体整理", "下载管理", "订阅管理"},
    "manage": {"站点管理", "系统设置", "服务", "下载管理", "媒体整理"},
    "resources": {"资源搜索"},
    "profile": set(),
    "default": set(),
}


def valid_home(name, rights):
    return (
        isinstance(name, str)
        and name in DESTINATIONS
        and (not DESTINATIONS[name] or bool(DESTINATIONS[name] & rights))
    )


def preference(user):
    owner = getattr(user, "account_key", None)
    if not owner:
        return "default"
    try:
        with Session(_Engine) as db:
            item = db.get(WebHome, owner)
            if item and valid_home(item.DESTINATION, set((user.pris or "").split(","))):
                return item.DESTINATION
    except OperationalError:
        # Use the first permitted page until the preferences table is available.
        pass
    return "default"


def register(ui, access, permissions):
    @ui.route("/api/web/home", methods=["GET", "POST"])
    @access()
    def web_home():
        owner = account_key()
        if not owner:
            return {"msg": "请重新登录"}, 401
        if request.method == "GET":
            return {"home": preference(current_user)}
        choice = request.json.get("home")
        if not valid_home(choice, permissions(current_user)):
            return {"msg": "该账号无法打开所选页面"}, 400
        with Session(_Engine) as db, db.begin():
            db.merge(WebHome(ACCOUNT=owner, DESTINATION=choice))
        return {"home": choice}

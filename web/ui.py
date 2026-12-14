"""Session-scoped browser views for the opt-in Vue interface."""

import hashlib
import json
import re
import secrets
from functools import wraps
from pathlib import Path

from flask import Blueprint, current_app, render_template, request, session
from flask_login import current_user, login_required
from itsdangerous import BadData, URLSafeTimedSerializer

from app.db.media_db import MediaDb
from app.downloader import Downloader
from app.filetransfer import FileTransfer, MoviePreviewError
from app.helper import DbHelper
from app.mediaserver import MediaServer
from config import Config
from web.action import WebAction, download_feed
from app.viewing_profiles import ViewingProfiles
from web.security import account_key, is_admin

ui = Blueprint("ui", __name__)
DISCOVER = "探索"
LIBRARY = "我的媒体库"
FOLLOW = "订阅管理"
DOWNLOAD = "下载管理"
ORGANIZE = "媒体整理"
SEARCH = "资源搜索"
PAGE_PERMISSIONS = {DISCOVER, LIBRARY, FOLLOW, DOWNLOAD, ORGANIZE, SEARCH}
TITLE_DEFAULTS = {"desktop": "release", "mobile": "specs"}
LIBRARY_TYPES = {
    "movie": ["Movie", "movie"],
    "series": ["Series", "series", "show"],
}
PAGE_SIZE = 30


def permissions(user):
    return set((user.pris or "").split(","))


def ui_assets():
    """A source checkout without a frontend build still has a working classic UI."""
    root = Path(current_app.static_folder) / "ui"
    try:
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        entry = manifest["src/main.ts"]
        files = [chunk["file"] for chunk in manifest.values()]
        if entry["css"] and all((root / name).is_file() for name in files + entry["css"]):
            return entry
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return None


def can_preview(user):
    return bool(permissions(user) & PAGE_PERMISSIONS and ui_assets())


def browser_identity():
    if "_ui_csrf" not in session:
        session["_ui_csrf"] = secrets.token_urlsafe(32)
    revision = ViewingProfiles().revision(account_key())
    return hashlib.sha256((session["_ui_csrf"] + revision).encode()).hexdigest()


@ui.after_request
def no_store(response):
    response.headers["Cache-Control"] = "private, no-store"
    return response


@ui.get("/ui/")
@login_required
def index():
    allowed = permissions(current_user)
    if not allowed & PAGE_PERMISSIONS:
        return render_template("ui.html", bootstrap={}, error="当前账号没有新版页面权限"), 403
    entry = ui_assets()
    if not entry:
        return render_template("ui.html", bootstrap={}, error="新版界面的资源尚未构建，请先使用原版"), 503
    identity = browser_identity()
    source = "douban" if (Config().get_config("laboratory") or {}).get("use_douban_titles") else "tmdb"
    return render_template(
        "ui.html",
        entry=entry,
        AccountVersion=identity,
        bootstrap={
            "admin": is_admin(),
            "permissions": sorted(allowed),
            "csrf": session["_ui_csrf"],
            "source": source,
        },
    )


def access(*required):
    def wrap(view):
        @wraps(view)
        def check(*args, **kwargs):
            if not current_user.is_authenticated:
                return {"msg": "登录已过期，请重新登录"}, 401
            if required and not permissions(current_user).intersection(required):
                return {"msg": "没有访问权限"}, 403
            if request.method == "POST":
                token = session.get("_ui_csrf")
                supplied = request.headers.get("X-UI-CSRF", "")
                if not token or not supplied.isascii() or not secrets.compare_digest(token, supplied):
                    return {"msg": "会话已更新，请刷新页面"}, 403
                if not request.is_json or not isinstance(request.get_json(silent=True), dict):
                    return {"msg": "请求格式错误"}, 400
            return view(*args, **kwargs)

        return check

    return wrap


def result(payload, *keys):
    if payload.get("code") != 0:
        return {"msg": payload.get("msg") or "数据暂时不可用"}, 503
    return {key: payload[key] for key in keys}


@ui.get("/api/web/account-version")
@access()
def account_version():
    return {"version": browser_identity()}


@ui.route("/api/web/viewing", methods=["GET", "POST"])
@access()
def viewing():
    profiles = ViewingProfiles()
    owner = account_key()
    if request.method == "POST":
        try:
            profiles.set_enabled(owner, request.json.get("enabled"))
        except ValueError as error:
            return {"msg": str(error)}, 400
    return profiles.resolve(owner, show_name=True).public()


@ui.post("/api/web/viewing/assign")
@access()
def assign_viewing():
    if not is_admin():
        return {"msg": "仅管理员可分配观看账号"}, 403
    profiles = ViewingProfiles()
    if request.json.get("server") != profiles.server:
        return {"msg": "媒体服务器已变更，请刷新页面"}, 409
    target = request.json.get("account")
    if target != account_key() and not any(
        target == row.ACCOUNT_KEY for row in DbHelper().get_users()
    ):
        return {"msg": "用户已变更，请刷新页面"}, 409
    try:
        profiles.assign(target, request.json.get("media_user"))
    except ValueError as error:
        return {"msg": str(error)}, 409
    return {"saved": True}


@ui.get("/api/web/discover")
@access(DISCOVER)
def discover():
    # Keep the ranking, feedback scope and hidden-item filtering of the existing page.
    data = WebAction.get_for_you({"limit": 10})
    return result(data, "sections", "personalized")


@ui.post("/api/web/discover/hide")
@access(DISCOVER)
def hide():
    key, section = request.json.get("key"), request.json.get("section")
    if not isinstance(key, str) or not isinstance(section, str) or len(section) > 64:
        return {"msg": "无效的推荐条目"}, 400
    return result(WebAction.hide_for_you_item({"item_key": key, "section": section}), "undo_token")


@ui.post("/api/web/discover/undo")
@access(DISCOVER)
def undo():
    return result(WebAction.undo_for_you_feedback({"undo_token": request.json.get("token")}))


@ui.route("/api/web/resource-titles", methods=["GET", "POST"])
@access(SEARCH)
def resource_titles():
    owner = account_key()
    if not owner:
        return {"msg": "请重新登录"}, 401
    db = DbHelper()
    if request.method == "GET":
        return {**TITLE_DEFAULTS, **db.resource_titles(owner)}
    layout, mode = request.json.get("layout"), request.json.get("mode")
    if (set(request.json) != {"layout", "mode"} or not isinstance(layout, str)
            or layout not in TITLE_DEFAULTS or mode not in ("release", "specs")):
        return {"msg": "无效的标题显示设置"}, 400
    if not db.set_resource_title(owner, layout, mode):
        return {"msg": "标题设置保存失败"}, 503
    return {"layout": layout, "mode": mode}


@ui.route("/api/web/searches", methods=["GET", "POST"])
@access(SEARCH)
def searches():
    if not account_key():
        return {"msg": "请重新登录"}, 401
    if request.method == "POST":
        name, media_id, kind = (request.json.get(key) for key in ("title", "id", "type"))
        if (not isinstance(name, str) or not 0 < len(name.strip()) <= 250
                or not isinstance(media_id, str) or not re.fullmatch(r"(DB:)?[1-9]\d{0,15}", media_id)
                or kind not in ("MOV", "TV")):
            return {"msg": "影片信息不完整"}, 400
        task = WebAction().action("search", {
            "async": True, "search_word": name.strip(), "tmdbid": media_id, "media_type": kind,
        })
        if task["code"] != 0:
            return {"msg": "暂时无法开始搜索"}, 503
        return {"search_id": task["search_id"]}
    data = WebAction().get_search_history({"page": request.args.get("page", 1, type=int)})
    fields = ("search_id", "title", "search_time", "torrent_count", "site_count")
    return {"page": data["page"], "pages": data["pages"],
            "items": [{key: row[key] for key in fields} for row in data["result"]]}


@ui.get("/api/web/searches/<search_id>")
@access(SEARCH)
def search_results(search_id):
    if not account_key():
        return {"msg": "请重新登录"}, 401
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", search_id):
        return {"msg": "搜索标识无效"}, 400
    action = WebAction()
    params = {"search_id": search_id}
    state = action.action("search_state", params)
    if state.get("state") == "running":
        return {"running": True, "title": state.get("keyword"), "items": []}
    results = action.get_search_result(params, check_library=False)["result"]
    # Keep download URLs, tracker credentials and search parameters on the server.
    fields = ("id", "site", "torrent_name", "spec_title", "respix", "size", "seeders",
              "video_encode", "reseffect", "audio_tags", "downloadvalue")
    rows = []
    for title, media in results.items():
        for episode, groups in media["torrent_dict"]:
            for group in groups.values():
                for version in group["group_torrents"].values():
                    for torrent in version["torrent_list"]:
                        row = {key: torrent[key] for key in fields}
                        row["media"] = title if len(results) > 1 else ""
                        row["episode"] = episode if episode not in ("MOV", "TV") else ""
                        rows.append(row)
    first = next(iter(results.values()), {})
    single = len(results) == 1
    keyword = state.get("keyword") or first.get("search_meta", {}).get("search_word")
    return {
        "running": False, "items": rows,
        "title": first.get("title") if single else keyword,
        "year": first.get("year") if single else None,
        "backdrop": first.get("backdrop") if single else None,
        "failed": not rows and state.get("retcode") == -1,
    }


@ui.get("/api/web/suggestions")
@access(SEARCH)
def suggestions():
    source = request.args.get("source")
    if source not in ("tmdb", "douban"):
        return {"msg": "未知搜索来源"}, 400
    data = WebAction.search_media_suggestions(
        {
            "keyword": request.args.get("q", "").strip()[:120],
            "limit": 8,
            "searchtype": source,
        }
    )
    return result(data, "result")


@ui.get("/api/web/library")
@access(LIBRARY)
def library():
    page = max(1, request.args.get("page", default=1, type=int))
    kind = request.args.get("type", "all")
    if kind not in ("all", *LIBRARY_TYPES):
        return {"msg": "未知媒体类型"}, 400
    media = MediaServer()
    server_type = media.get_type()
    if not server_type:
        return {"msg": "请先配置媒体服务器"}, 503
    server = server_type.value
    types = LIBRARY_TYPES.get(kind) or LIBRARY_TYPES["movie"] + LIBRARY_TYPES["series"]
    rows, total = MediaDb().list_synced_items(
        server_type=server,
        item_type=types,
        keyword=request.args.get("q", "").strip()[:120],
        sort_by="date_created",
        page=page,
        page_size=PAGE_SIZE,
    )
    items = []
    for row in rows:
        item_id = str(row.ITEM_ID or "")
        use_proxy = server in ("Jellyfin", "Emby") and re.fullmatch(r"[a-zA-Z0-9-]+", item_id)
        items.append(
            {
                "key": f"library:{row.ID}",
                "title": row.TITLE or row.ORGIN_TITLE or "未命名",
                "original_title": row.ORGIN_TITLE,
                "year": row.YEAR,
                "tmdbid": row.TMDBID,
                "type": "MOV" if row.ITEM_TYPE in LIBRARY_TYPES["movie"] else "TV",
                "local": True,
                "item_id": item_id,
                "media_server": server.lower(),
                "image": f"/mediaserver/image?item_id={item_id}&image_type=Primary" if use_proxy else "",
                "media_server_url": media.get_web_item_url(item_id) if item_id else "",
                "reason": row.LIBRARY or server,
            }
        )
    return {
        "items": items,
        "page": page,
        "total": total,
        "pages": (total + PAGE_SIZE - 1) // PAGE_SIZE,
        "server": server,
    }


@ui.get("/api/web/following")
@access(FOLLOW)
def following():
    items = []
    for kind, read in [("TV", WebAction.get_tv_rss_list), ("MOV", WebAction.get_movie_rss_list)]:
        data = read()
        if data.get("code") != 0:
            return {"msg": "订阅暂时不可用"}, 503
        for key, record in (data.get("result") or {}).items():
            items.append(
                {
                    "key": f"{kind}:{key}",
                    "type": kind,
                    "title": record.get("name") or "未命名",
                    "image": record.get("poster") or record.get("image"),
                    "year": record.get("year"),
                    "tmdbid": record.get("tmdbid"),
                    "season": record.get("season"),
                    "state": record.get("state"),
                    "total": record.get("total"),
                    "lack": record.get("lack"),
                }
            )
    return {"items": items}


@ui.get("/api/web/unknown")
@access(ORGANIZE)
def unknown():
    return result(WebAction().get_unknown_list(), "items")


@ui.get("/api/web/unknown/count")
@access(ORGANIZE)
def unknown_count():
    return {"count": DbHelper().count_transfer_unknown_paths()}


@ui.get("/api/web/history")
@access(ORGANIZE)
def history():
    _, rows = DbHelper().get_transfer_history("", 1, 20)
    return {
        "items": [
            {
                "id": row.ID,
                "title": row.TITLE,
                "year": row.YEAR,
                "episode": row.SEASON_EPISODE,
                "filename": row.DEST_FILENAME or row.SOURCE_FILENAME,
                "mode": row.MODE,
                "date": row.DATE,
            }
            for row in rows
        ]
    }


def _preview_signer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="organize:" + session["_ui_csrf"])


def _movie_plan(record, tmdb):
    result = FileTransfer().preview_movie_destination(record["path"], record["to"], tmdb)
    # Only a fingerprint travels to the classic UI. Neither file paths nor metadata belong in URLs.
    snapshot = json.dumps([current_user.id, record, result], sort_keys=True).encode()
    result.pop("identity")
    return result, hashlib.sha256(snapshot).hexdigest()


@ui.post("/api/web/unknown/preview")
@access(ORGANIZE)
def preview():
    if SEARCH not in permissions(current_user):
        return {"msg": "没有影片搜索权限"}, 403
    record_id = request.json.get("id")
    tmdb = str(request.json.get("tmdbid", ""))
    if type(record_id) is not int or not 0 < record_id < 2**63 or not re.fullmatch("[1-9][0-9]{0,9}", tmdb):
        return {"msg": "请选择一条记录和一部电影"}, 400
    rows = DbHelper().get_unknown_path_by_id(record_id)
    if not rows or rows[0].STATE != "N" or not rows[0].PATH:
        return {"msg": "这条记录已处理或已移除，请刷新列表"}, 409
    row = rows[0]
    record = {
        "id": row.ID,
        "path": row.PATH.replace("\\", "/"),
        "to": (row.DEST or "").replace("\\", "/"),
        "sync_mode": row.MODE or "",
    }
    if any(record[key] != request.json.get(key) for key in ("path", "to", "sync_mode")):
        return {"msg": "记录已经变更，请刷新列表"}, 409
    try:
        data, digest = _movie_plan(record, tmdb)
    except MoviePreviewError as exc:
        return {"msg": str(exc)}, 422
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError):
        return {"msg": "暂时无法预览，请检查文件和 TMDB 连接"}, 503
    if not data["conflict"]:
        data["ticket"] = _preview_signer().dumps([record_id, tmdb, digest])
    return data


def verify_movie_preview(item, ticket):
    """Recheck the selection before prefilling the existing manual form. Never submit it."""
    if not item or not session.get("_ui_csrf") or SEARCH not in permissions(current_user):
        return None
    try:
        record_id, tmdb, previous = _preview_signer().loads(ticket, max_age=300)
        if record_id != item["id"]:
            return None
        data, current = _movie_plan({key: item[key] for key in ("id", "path", "to", "sync_mode")}, tmdb)
        if not data["conflict"] and secrets.compare_digest(previous, current):
            return tmdb
    except (BadData, OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError):
        current_app.logger.warning("无法再次核对电影预览")
    return None


@ui.get("/api/web/downloads")
@access(DOWNLOAD)
def downloads():
    data = WebAction.get_download_progress({"cursor": request.args.get("cursor")})
    if data.get("code") == 0:
        fields = (
            "id",
            "name",
            "progress",
            "state",
            "download_speed",
            "upload_speed",
            "eta_text",
            "noprogress",
            "nomenu",
        )
        data["changed"] = [{k: row[k] for k in fields if k in row} for row in data["changed"]]
    return result(data, "cursor", "reset", "changed", "removed")


@ui.post("/api/web/downloads/display")
@access(DOWNLOAD)
def download_display():
    ids = request.json.get("ids")
    if not isinstance(ids, list) or len(ids) > 12 or not all(isinstance(i, str) for i in ids):
        return {"msg": "一次最多可读取 12 个任务"}, 400
    return result(WebAction().get_download_display({"ids": ids}), "result")


@ui.post("/api/web/downloads/control")
@access(DOWNLOAD)
def control():
    task_id, operation = request.json.get("id"), request.json.get("operation")
    if (
        not isinstance(task_id, str)
        or not re.fullmatch(r"[\w-]{1,128}", task_id)
        or task_id.lower() == "all"
        or operation not in ("pause", "resume")
    ):
        return {"msg": "请选择一个有效任务"}, 400
    tasks = download_feed.tasks([task_id])
    if (
        not tasks
        or tasks[0].get("nomenu")
        or tasks[0].get("name") != request.json.get("name")
        or (tasks[0].get("state") == "Stoped") != (operation == "resume")
    ):
        return {"msg": "任务已变更，请刷新队列"}, 409
    downloader = Downloader()
    send = downloader.start_torrents if operation == "resume" else downloader.stop_torrents
    if send(ids=task_id) is False:
        return {"msg": "下载器未能执行操作"}, 503
    return {"submitted": True}, 202

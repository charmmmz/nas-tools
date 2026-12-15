"""Explicit result actions. URLs and credentials stay out of result lists."""

import re
from urllib.parse import parse_qsl, urlsplit

import requests
from bencode import bdecode
from flask import Response, request
from flask_login import current_user

from app.helper import DbHelper
from app.search_result_scope import is_search_history_marker
from config import Config
from web.security import account_key

LIMIT = 8 * 1024 * 1024


def origin(value):
    if not isinstance(value, str) or re.search(r"[\s\\\x00-\x1f\x7f]", value):
        return None
    try:
        u = urlsplit(value)
        if u.scheme in ("https", "http") and u.hostname and u.username is None:
            return u.scheme, u.hostname.lower(), u.port or (443 if u.scheme == "https" else 80)
    except ValueError:
        return None


def public_page(url):
    if not origin(url):
        return False
    u = urlsplit(url)
    sensitive = re.compile(r"passkey|token|key|auth|cookie|secret|password|signature", re.I)
    return (
        not u.fragment
        and not re.search(r"[a-zA-Z0-9_-]{32,}", u.path)
        and not any(sensitive.search(k) or len(v) >= 32 for k, v in parse_qsl(u.query))
    )


def sources():
    cfg = Config().get_config()
    roots = [origin((cfg.get(name) or {}).get("host")) for name in ("jackett", "prowlarr")]
    for site in DbHelper().get_config_site() or []:
        roots.extend((origin(site.SIGNURL), origin(site.RSSURL)))
    return set(roots) - {None}


def download(row):
    # Only fetch the stored URL from the configured service, with no ambient
    # browser cookies, credentials, redirects or arbitrary client-supplied URL.
    if not origin(row.ENCLOSURE) or origin(row.ENCLOSURE) not in sources():
        return {"msg": "来源未配置直接下载，请在原站核对"}, 422
    try:
        with requests.Session() as client:
            client.trust_env = False
            with client.get(row.ENCLOSURE, timeout=(4, 12), stream=True, allow_redirects=False) as response:
                if response.status_code != 200:
                    return {"msg": "来源未返回种子文件，请到原站核对"}, 422
                buf = bytearray()
                for part in response.iter_content(65536):
                    buf.extend(part)
                    if len(buf) > LIMIT:
                        return {"msg": "种子文件超过 8 MB"}, 413
        payload = bytes(buf)
        info = bdecode(payload)
        if not isinstance(info, dict) or not isinstance(info.get("info", info.get(b"info")), dict):
            raise ValueError()
    except Exception:
        return {"msg": "未取得有效的种子文件，请稍后重试"}, 502
    return Response(
        payload,
        mimetype="application/x-bittorrent",
        headers={
            "Content-Disposition": f'attachment; filename="row9-{row.ID}.torrent"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


def register(ui, access, permissions):
    @ui.post("/api/web/searches/<search_id>/item/<int:rid>")
    @access("资源搜索")
    def resource_action(search_id, rid):
        owner = account_key()
        if not owner or not 0 < rid < 2**63 or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", search_id):
            return {"msg": "搜索标识无效"}, 400
        rows = DbHelper().get_search_result_by_id(rid, search_id=search_id, owner=owner)
        if len(rows) != 1 or is_search_history_marker(rows[0]):
            return {"msg": "资源已失效或已删除"}, 404
        row = rows[0]
        if request.json.get("action") == "details":
            return {
                "url": row.PAGEURL if public_page(row.PAGEURL) else "",
                "file": bool(
                    "下载管理" in permissions(current_user)
                    and origin(row.ENCLOSURE)
                    and origin(row.ENCLOSURE) in sources()
                ),
            }
        if request.json.get("action") != "file":
            return {"msg": "未知操作"}, 400
        if "下载管理" not in permissions(current_user):
            return {"msg": "没有下载权限"}, 403
        return download(row)

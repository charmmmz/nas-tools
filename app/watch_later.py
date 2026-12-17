"""Row 9 ↔ Jellyfin Watch Later. Only a server-side, bound viewer can address the plugin."""
import hashlib
import json
import re
import time
from uuid import UUID, uuid4

import requests
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

import log
from app.db.models import DiscoveryOption, ViewingProfile
from app.mediaserver.client.jellyfin import Jellyfin
from app.viewing_profiles import ViewingProfiles
from config import Config

REVOKE_PENDING = "原 Jellyfin 账号暂时仍可能看到待播影片，恢复连接后会重试撤销。"
EPOCH = "watch-later:epoch"


class WatchError(Exception):
    def __init__(self, message, status=503):
        super().__init__(message)
        self.status = status


def guid(value):
    if not isinstance(value, str) or not re.fullmatch(
            r"[a-fA-F0-9]{32}|[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}", value):
        raise WatchError("无效的 Jellyfin 编号", 400)
    return UUID(value).hex


def binding_id(revision, epoch):
    # Never forward the session revision, account name or Row 9 login token.
    return hashlib.sha256(("watch-later/" + revision + epoch).encode()).hexdigest()


def current_binding(db, owner, revision):
    row = db.get(DiscoveryOption, (owner, "account", EPOCH))
    return binding_id(revision, row.VALUE if row else "")


def retire_binding(db, owner):
    # Changing permissions must not discard favorites, the local queue or other viewing settings.
    value = {"UPDATED": time.time_ns(), "VALUE": uuid4().hex}
    db.execute(insert(DiscoveryOption).values(ACCOUNT=owner, SCOPE="account", ITEM=EPOCH, **value)
               .on_conflict_do_update(index_elements=["ACCOUNT", "SCOPE", "ITEM"], set_=value))


def _item(data):
    if not isinstance(data, dict) or data.get("Type") not in ("Movie", "Episode"):
        raise WatchError("插件的待播记录格式不正确")
    title = data.get("Title")
    if not isinstance(title, str) or not title.strip():
        raise WatchError("待播记录缺少片名")
    result = {"mode": "plugin", "entry_id": guid(data.get("Id")), "item_id": guid(data.get("Item")),
              "title": title[:350], "type": "MOV"}
    if data["Type"] == "Episode":
        result.update(type="TV", series_id=guid(data.get("SeriesId")),
                      season=data.get("Season"), episode=data.get("Episode"))
        if any(type(result[k]) is not int or result[k] < 0 for k in ("season", "episode")):
            raise WatchError("待播记录缺少季集信息")
    art = result.get("series_id", result["item_id"])
    result["image"] = f"/mediaserver/image?item_id={art}&image_type=Primary"
    return result


class Bridge:
    def __init__(self, profiles, viewer, binding):
        self.viewer = guid(viewer)
        self.binding = binding
        cfg = Config().get_config("jellyfin") or {}
        host = str(cfg.get("host") or "").strip().rstrip("/")
        key = str(cfg.get("api_key") or "")
        if (not host or not key or profiles.kind != "jellyfin"
                or profiles.server != profiles.server_key("jellyfin", {"host": host, "api_key": key})):
            raise WatchError("请检查 Jellyfin 连接或重新绑定观看账号")
        self.host = host if host.startswith(("http://", "https://")) else "http://" + host
        self.headers = {**Jellyfin.auth_headers(key), "Accept": 'application/json; profile="PascalCase"'}
        self.prefix = f"/Row9/WatchLater/v1/users/{self.viewer}"

    def _call(self, method, path, params=None):
        headers = self.headers.copy()
        if path.startswith(self.prefix + "/"):
            headers["X-Row9-Binding"] = self.binding
        try:
            response = requests.request(method, self.host + path, headers=headers, params=params,
                                        allow_redirects=False, timeout=(2, 5))
            if response.status_code == 204 and method == "DELETE":
                return None
            if response.status_code in (401, 403):
                raise WatchError("请检查待播插件的配对密钥和用户授权", 403)
            if response.status_code == 404:
                if path == self.prefix + "/items":
                    raise WatchError("请安装并启用 Row 9 Watch Later 插件")
                raise WatchError("未找到可用的影片或待播记录，请刷新后重试", 404)
            if response.status_code == 409:
                messages = {"played": "这部影片已看完", "inProgress": "已有播放进度，可在继续观看中找到",
                            "bindingChanged": "观看账号已变更，请刷新后重试", "queueFull": "待播已满，请先移出部分影片"}
                raise WatchError(messages.get(response.json().get("Status"), "待播状态已变更，请刷新后重试"), 409)
            if response.status_code != 200:
                raise WatchError("暂时无法连接待播服务，请稍后重试")
            data = response.json()
            if not isinstance(data, dict):
                raise WatchError("待播服务返回的内容无效")
            return data
        except (requests.RequestException, ValueError, AttributeError, TypeError) as exc:
            raise WatchError("暂时无法确认待播状态，请刷新后重试") from exc

    def items(self):
        items = self._call("GET", self.prefix + "/items").get("Items")
        if not isinstance(items, list):
            raise WatchError("请更新待播插件后重试")
        return [_item(v) for v in items]

    def add(self, item):
        data = self._call("PUT", self.prefix + "/items/" + guid(item))
        return _item(data), data.get("Added") is True

    def remove(self, entry):
        self._call("DELETE", self.prefix + "/items/" + guid(entry))

    def revoke(self):
        self._call("DELETE", self.prefix + "/binding")

    def episodes(self, series):
        series = guid(series)
        result = []
        offset = 0
        while True:
            data = self._call("GET", f"/Shows/{series}/Episodes", {
                "UserId": self.viewer, "IsMissing": False, "EnableImages": False, "EnableUserData": True,
                "StartIndex": offset, "Limit": 200,
            })
            items, total = data.get("Items"), data.get("TotalRecordCount")
            if not isinstance(items, list) or type(total) is not int or total > 10000 or (not items and offset < total):
                raise WatchError("未能完整读取剧集，请稍后重试")
            for row in items:
                if (not isinstance(row, dict) or row.get("Type") != "Episode" or row.get("IsMissing")
                        or row.get("LocationType") == "Virtual" or guid(row.get("SeriesId")) != series):
                    continue
                season, episode = row.get("ParentIndexNumber"), row.get("IndexNumber")
                state = row.get("UserData")
                if (type(season) is not int or season < 0 or type(episode) is not int or episode < 0
                        or not isinstance(state, dict) or type(state.get("Played")) is not bool):
                    continue
                result.append({"item_id": guid(row.get("Id")), "season": season, "episode": episode,
                               "title": str(row.get("Name") or "")[:350], "played": state["Played"],
                               "in_progress": bool(state.get("PlaybackPositionTicks"))})
            offset += len(items)
            if offset >= total:
                return sorted(result, key=lambda row: (row["season"], row["episode"]))


def remember_link(profiles, owner, viewer, revision, binding):
    """Persist before sending. Even a timed-out PUT can have been accepted remotely."""
    with Session(profiles.engine) as db, db.begin():
        # Reserved empty account keeps revocation work across removal of a Row 9 user.
        db.execute(insert(DiscoveryOption).values(
            ACCOUNT="", SCOPE=profiles.server, ITEM="watch-later:" + binding,
            VALUE=json.dumps([owner, viewer]), UPDATED=time.time_ns()).on_conflict_do_nothing())
        row = db.get(ViewingProfile, (owner, profiles.server))
        if (not row or not row.ENABLED or row.MEDIA_USER != viewer
                or profiles.row_revision(owner, row) != revision or current_binding(db, owner, revision) != binding):
            raise WatchError("观看账号已变更，请刷新后重试", 409)


def revoke_stale(profiles=None, *, target=None):
    """Retry stale bindings after an account change or a failed disconnect, without replaying adds."""
    profiles = profiles or ViewingProfiles()
    if profiles.kind != "jellyfin":
        return True
    try:
        with Session(profiles.engine) as db:
            links = db.query(DiscoveryOption).filter_by(ACCOUNT="", SCOPE=profiles.server).filter(
                DiscoveryOption.ITEM.like("watch-later:%")).order_by(DiscoveryOption.UPDATED).all()
            if not links:
                return True
            accounts = {r.ACCOUNT: r for r in db.query(ViewingProfile).filter_by(SERVER=profiles.server)}
            epochs = dict(db.query(DiscoveryOption.ACCOUNT, DiscoveryOption.VALUE)
                          .filter_by(SCOPE="account", ITEM=EPOCH).all())
            pending = []
            for link in links:
                owner, viewer = json.loads(link.VALUE)
                if target is not None and target != owner:
                    continue
                binding = link.ITEM.split(":", 1)[1]
                row = accounts.get(owner)
                if (not row or not row.ENABLED or row.MEDIA_USER != viewer
                        or binding_id(profiles.row_revision(owner, row), epochs.get(owner, "")) != binding):
                    pending.append((viewer, binding))
        complete = True
        for viewer, binding in pending:
            try:
                Bridge(profiles, viewer, binding).revoke()
            except WatchError as exc:
                complete = False
                log.warn(f"【待播】旧绑定仍待撤销，将在重连时重试 ({exc.status})")
                continue
            with Session(profiles.engine) as db, db.begin():
                db.query(DiscoveryOption).filter_by(ACCOUNT="", SCOPE=profiles.server,
                                                     ITEM="watch-later:" + binding).delete()
        return complete
    except Exception as exc:
        log.warn(f"【待播】旧绑定仍待撤销，将在重连时重试 ({type(exc).__name__})")
        return False

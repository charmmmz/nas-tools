"""One personal watch-later contract for Row 9 Web and Companion."""
import hashlib
import json
import re

from flask import request
from sqlalchemy.orm import Session

import log
from app.film_favorites import favorite_lock
from app.viewing_profiles import ViewingProfiles
from app.watch_later import Bridge, WatchError, current_binding, guid, remember_link, revoke_stale
from app.db.models import DiscoveryOption
from web.backend.discover_pages import _put, _queue_card
from web.security import account_key, request_user


def _local(row):
    card = json.loads(row.VALUE)
    # Existing rows have no independent entry id. A replacement must not be deleted by a delayed undo.
    entry = hashlib.sha256(f"{row.ITEM}/{row.UPDATED}".encode()).hexdigest()[:32]
    return {k: card[k] for k in ("item_id", "title", "type", "year", "image", "tmdbid") if k in card} | {
        "entry_id": entry, "mode": "local"}


def _local_items(db, owner, revision):
    rows = db.query(DiscoveryOption).filter_by(ACCOUNT=owner, SCOPE=revision).filter(
        DiscoveryOption.ITEM.like("queue:local:%")).order_by(DiscoveryOption.UPDATED.desc())
    return [_local(row) for row in rows]


def _find(items, entry):
    item = next((item for item in items if item["entry_id"] == entry), None)
    if not item:
        raise WatchError("待播记录已变化，请刷新后重试", 409)
    return item


def _check(profiles, owner, revision):
    if profiles.revision(owner) != revision or profiles.server != ViewingProfiles(profiles.engine).server:
        raise WatchError("观看账号已变更，请刷新后重试", 409)


def _validate(body):
    action, mode = body.get("action"), body.get("mode")
    fields = {"revision", "action", "mode"}
    if mode not in ("plugin", "local") or action not in ("add", "remove", "preference"):
        raise WatchError("无效的待播操作", 400)
    if action != "preference":
        fields.add("item_id")
        item = body.get("item_id")
        if not isinstance(item, str) or not re.fullmatch("[a-zA-Z0-9-]{1,100}", item):
            raise WatchError("请选择已入库的影片", 400)
    if action == "remove":
        fields.add("entry_id")
    if action == "add" and mode == "plugin" and "move_entry_id" in body:
        fields.add("move_entry_id")
    if set(body) != fields or any(not isinstance(v, str) or not v for v in body.values()):
        raise WatchError("待播请求格式不正确", 400)


def _drop_local(db, owner, revision, item):
    key = (owner, revision, "queue:local:" + item["item_id"])
    row = db.get(DiscoveryOption, key)
    if not row or _local(row)["entry_id"] != item["entry_id"]:
        raise WatchError("个人清单已变化，请刷新后重试", 409)
    removed = db.query(DiscoveryOption).filter_by(
        ACCOUNT=owner, SCOPE=revision, ITEM=row.ITEM, UPDATED=row.UPDATED
    ).delete(synchronize_session=False)
    if not removed:
        raise WatchError("个人清单已变化，请刷新后重试", 409)


def _write(profiles, owner, viewer, result, bridge, body, local, remote):
    revision, mode, action = result["revision"], body["mode"], body["action"]
    key = body.get("item_id")
    _check(profiles, owner, revision)
    if mode == "plugin" and bridge is None:
        raise WatchError(result["reason"])
    if action == "preference":
        with Session(profiles.engine) as db, db.begin():
            _put(db, owner, revision, "watch-later:mode", mode)
        result["mode"] = mode
    elif action == "remove":
        mark = _find(local if mode == "local" else remote, body["entry_id"])
        if mark["item_id"] != key:
            raise WatchError("待播记录与影片不符", 409)
        if mode == "plugin":
            bridge.remove(mark["entry_id"])
            remote.remove(mark)
        else:
            with Session(profiles.engine) as db, db.begin():
                _drop_local(db, owner, revision, mark)
            local.remove(mark)
    elif mode == "local":
        card = _queue_card(profiles, owner, key)
        if not card:
            raise WatchError("请核对 Jellyfin 观看账号和已入库的影片", 422)
        result["added"] = not any(row["item_id"] == key for row in local)
        if result["added"]:
            with Session(profiles.engine) as db, db.begin():
                _put(db, owner, revision, "queue:local:" + key, card)
                local[:] = _local_items(db, owner, revision)
    else:
        source = None
        if "move_entry_id" in body:
            source = _find(local, body["move_entry_id"])
            previous = guid(source["item_id"])
            if source["type"] == "TV":
                matches = any(ep["item_id"] == guid(key) for ep in bridge.episodes(previous))
            else:
                matches = previous == guid(key)
            if not matches:
                raise WatchError("转入的影片和原清单条目不符", 409)
        key = guid(key)
        remember_link(profiles, owner, viewer.media_user, revision, bridge.binding)
        saved, result["added"] = bridge.add(key)
        _check(profiles, owner, revision)
        if source:
            if guid(source["item_id"]) != saved.get("series_id", saved["item_id"]):
                raise WatchError("已保留原条目，请核对插件返回的影片版本", 409)
            with Session(profiles.engine) as db, db.begin():
                _drop_local(db, owner, revision, source)
            local.remove(source)
        if not any(row["entry_id"] == saved["entry_id"] for row in remote):
            remote.insert(0, saved)


def _handle(owner, episodes):
    profiles = ViewingProfiles()
    revision = profiles.revision(owner)
    body = request.json if request.method == "POST" else None
    if body is not None:
        _validate(body)
        _check(profiles, owner, body["revision"])
    if episodes:
        _check(profiles, owner, request.args.get("revision"))
    if profiles.kind == "jellyfin":
        revoke_stale(profiles)
    result = {"enabled": False, "name": "", "mode": "local", "revision": revision,
              "available": False, "reason": "请先绑定并启用 Jellyfin 观看账号", "items": []}
    viewer = profiles.resolve(owner) if profiles.kind == "jellyfin" else None
    if not viewer or not viewer.media_user:
        if body is not None or episodes:
            raise WatchError(result["reason"], 409)
        return result
    _check(profiles, owner, revision)
    result.update(enabled=True, name=viewer.name)
    with Session(profiles.engine) as db:
        pref = db.get(DiscoveryOption, (owner, revision, "watch-later:mode"))
        if pref and json.loads(pref.VALUE) == "plugin":
            result["mode"] = "plugin"
        local = _local_items(db, owner, revision)
        binding = current_binding(db, owner, revision)
    bridge, remote = None, []
    try:
        connection = Bridge(profiles, viewer.media_user, binding)
        remote = connection.items()
        bridge = connection
        result.update(available=True, reason="")
    except WatchError as error:
        result["reason"] = str(error)
    if episodes:
        if not bridge:
            raise WatchError(result["reason"])
        items = bridge.episodes(request.args.get("item_id"))
        _check(profiles, owner, revision)
        return {"items": items}
    if body is not None:
        _write(profiles, owner, viewer, result, bridge, body, local, remote)
    _check(profiles, owner, revision)
    with Session(profiles.engine) as db:
        if binding != current_binding(db, owner, revision):
            raise WatchError("观看权限已变更，请刷新后重试", 409)
    result["items"] = remote + local
    return result


def register(ui, access):
    def respond(episodes=False):
        if not {"探索", "我的媒体库"}.issubset((request_user().pris or "").split(",")):
            return {"msg": "待播需要探索和片库权限"}, 403
        owner = account_key()
        if not owner:
            return {"msg": "请使用个人账号登录"}, 401
        try:
            with favorite_lock(owner):
                return _handle(owner, episodes)
        except WatchError as error:
            return {"msg": str(error)}, error.status
        except Exception as error:
            log.warn(f"【待播】读取或更新失败 ({type(error).__name__})")
            return {"msg": "无法确认待播状态，请刷新后重试"}, 503

    @ui.route("/api/web/watch-later", methods=["GET", "POST"])
    @access("探索", mobile="watch-later", mobile_methods=("GET", "POST"))
    def watch_later():
        return respond()

    @ui.get("/api/web/watch-later/episodes")
    @access("探索", mobile="watch-later/episodes")
    def watch_later_episodes():
        return respond(episodes=True)

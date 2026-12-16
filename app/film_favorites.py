"""Personal Jellyfin favorites and Row 9 bookmarks awaiting a library match."""
import hashlib
import json
import re
from threading import RLock

from sqlalchemy.orm import Session

import log
from app.db.media_db import MediaDb
from app.db.models import CONFIGUSERS, DiscoveryOption, ViewingProfile
from app.mediaserver import MediaServer
from app.viewing_profiles import ViewingProfiles
from config import Config


_locks = [RLock() for _ in range(32)]
_kinds = {"Movie": "MOV", "Series": "TV"}


def favorite_lock(owner):
    return _locks[hash(owner) % len(_locks)]


def _key(kind, mid, item_id):
    if kind not in _kinds or not re.fullmatch(r"[a-zA-Z0-9-]{1,100}", item_id or ""):
        return None
    if re.fullmatch(r"[1-9][0-9]{0,15}", str(mid or "")):
        return f"{_kinds[kind]}:{mid}"
    return "local:" + item_id


def _remote_key(item):
    return _key(item.get("Type"), (item.get("ProviderIds") or {}).get("Tmdb"), item.get("Id"))


def _card(row):
    item_id = row["Id"]
    key = _remote_key(row)
    return {"key": key, "type": _kinds[row["Type"]], "title": row.get("Name") or "未命名",
            "year": str(row.get("ProductionYear") or ""), "item_id": item_id,
            "tmdbid": "" if key.startswith("local:") else key.split(":")[1],
            "local": True, "media_server": "jellyfin",
            "image": f"/mediaserver/image?item_id={item_id}&image_type=Primary"}


class BindingChanged(Exception):
    pass


class FavoriteShelf:
    """Jellyfin owns matched favorites. Do not replay a mirrored positive after an external removal."""

    def __init__(self, profiles, owner, revision, library):
        self.profiles = profiles
        self.owner = owner
        self.revision = revision
        self.user = None
        self.server = None
        self.rows = []
        if not library or profiles.kind != "jellyfin":
            return
        viewer = profiles.resolve(owner)
        if not viewer.enabled:
            return
        self.check()
        self.server = MediaServer().server
        if not viewer.media_user or not self.server or self.server.server_type != "Jellyfin":
            raise RuntimeError("无法核对 Jellyfin 账号")
        self.user = viewer.media_user
        self.rows = [row for row in self.server.favorite_items(self.user)
                     if _remote_key(row) and row["UserData"]["IsFavorite"]]

    def check(self):
        if self.profiles.revision(self.owner) != self.revision:
            raise BindingChanged()

    def merge(self, db, local):
        result = {item["key"]: item for item in local}
        confirmed = []
        for row in self.rows:
            key = _remote_key(row)
            # The user can favorite an imported film in Jellyfin before our next sync.
            # Retire the pending request so it cannot undo a later removal there.
            if result.get(key, {}).get("pending"):
                confirmed.append("save:" + key)
            result[key] = _card(row)
        if confirmed:
            db.query(DiscoveryOption).filter_by(ACCOUNT=self.owner, SCOPE=self.revision).filter(
                DiscoveryOption.ITEM.in_(confirmed)).delete(synchronize_session=False)
        return list(result.values())

    def _matches(self, key):
        if key.startswith("local:"):
            ids = [key[6:]]
        elif re.fullmatch(r"(MOV|TV):[1-9][0-9]{0,15}", key):
            kind, mid = key.split(":")
            types = ["Movie", "movie"] if kind == "MOV" else ["Series", "series", "show"]
            rows = MediaDb().film_rows("Jellyfin", types, tmdbid=mid)
            ids = list(dict.fromkeys(row.ITEM_ID for row in rows if row.ITEM_ID))
        else:
            return []
        # A shared snapshot is only a hint. Verify item visibility and identity against this user.
        return [row for row in self.server.favorite_items(self.user, ids) if row.get("Id") in ids
                and _remote_key(row) and (key.startswith("local:") or _remote_key(row) == key)]

    def change(self, key, selected):
        """Return False only if the selection needs to stay local."""
        if not self.user:
            return False
        matches = [r for r in self.rows if _remote_key(r) == key or "local:" + r["Id"] == key]
        if selected:
            if matches:
                return True
            candidates = self._matches(key)
            if not candidates:
                if key.startswith("local:"):
                    raise ValueError("无法核对馆藏条目")
                return False
            row = candidates[0]
            self.check()
            if not row["UserData"]["IsFavorite"]:
                self.server.set_favorite(self.user, row["Id"], True)
            self.rows.insert(0, row)
        else:
            for row in matches:
                self.check()
                self.server.set_favorite(self.user, row["Id"], False)
                self.rows.remove(row)
        return True


def _eligible(db, owner):
    admin = (Config().get_config("app") or {}).get("login_user")
    if admin and owner == "admin-" + hashlib.sha256(admin.encode()).hexdigest():
        return True
    rights = db.query(CONFIGUSERS.PRIS).filter_by(ACCOUNT_KEY=owner).scalar() or ""
    return {"探索", "我的媒体库"}.issubset(rights.split(","))


def sync_pending_favorites(snapshot):
    """Called after a successful library snapshot, without requesting a scan or refreshing playback."""
    profiles = ViewingProfiles()
    if profiles.kind != "jellyfin":
        return
    with Session(profiles.engine) as db:
        owners = [r[0] for r in db.query(ViewingProfile.ACCOUNT).filter_by(
            SERVER=profiles.server, ENABLED=1).join(
                DiscoveryOption, DiscoveryOption.ACCOUNT == ViewingProfile.ACCOUNT
            ).filter(DiscoveryOption.ITEM.like("save:%")).distinct()]
    if not owners:
        return
    keys = {_key(r.get("type"), r.get("tmdbid"), r.get("id")) for r in snapshot}
    for owner in owners:
        try:
            with favorite_lock(owner):
                scope = profiles.revision(owner)
                with Session(profiles.engine) as db:
                    if not _eligible(db, owner):
                        continue
                    rows = db.query(DiscoveryOption).filter_by(ACCOUNT=owner, SCOPE=scope).filter(
                        DiscoveryOption.ITEM.like("save:%"))
                    pending = [(r.ITEM, r.UPDATED) for r in rows
                               if r.ITEM[5:] in keys and json.loads(r.VALUE).get("pending")]
                if not pending:
                    continue
                shelf = FavoriteShelf(profiles, owner, scope, True)
                for item, updated in pending:
                    if shelf.change(item[5:], True):
                        with Session(profiles.engine) as db, db.begin():
                            db.query(DiscoveryOption).filter_by(
                                ACCOUNT=owner, SCOPE=scope, ITEM=item, UPDATED=updated).delete()
        except Exception as exc:
            log.warn(f"【收藏】同步未完成，下次片库同步时重试：{type(exc).__name__}")

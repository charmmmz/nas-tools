"""Device logins. Only a short-lived access token authorizes application requests."""
import hmac
import json
import re
import secrets
import time

from sqlalchemy import select

from app.db.main_db import MainDb
from app.db.models import MobileSession
from config import Config
from web.backend.user import User


ACCESS_TTL = 2 * 3600
REFRESH_TTL = 90 * 86400
DEVICE_LIMIT = 256
sessions = MobileSession.__table__


def _digest(user, value):
    # Bind both credentials to the account, password and server key. A recreated
    # account must not inherit credentials even if the username is reused.
    data = json.dumps([user.account_key, Config().get_config("security").get("api_key"), value])
    return hmac.digest(user.password_hash.encode(), data.encode(), "sha256").hex()


def _tokens(access, refresh, lifetime):
    result = {"token": access, "expires_in": lifetime}
    if refresh:
        result["refresh_token"] = refresh
    return result


def issue(user, remember):
    now = int(time.time())
    sid = secrets.token_hex(16)
    access = f"r9a.{sid}.{secrets.token_hex(32)}"
    refresh = f"r9r.{sid}.{secrets.token_hex(32)}" if remember else None
    with MainDb().session.get_bind().begin() as conn:
        conn.execute(sessions.delete().where(sessions.c.EXPIRES_AT <= now))
        oldest = (select(sessions.c.ID).where(sessions.c.USERNAME == user.username)
                  .order_by(sessions.c.EXPIRES_AT.desc()).offset(DEVICE_LIMIT - 1))
        conn.execute(sessions.delete().where(sessions.c.ID.in_(oldest)))
        conn.execute(sessions.insert().values(
            ID=sid, USERNAME=user.username, ACCESS_DIGEST=_digest(user, access),
            ACCESS_EXPIRES_AT=now + ACCESS_TTL,
            REFRESH_DIGEST=_digest(user, refresh) if remember else None,
            EXPIRES_AT=now + (REFRESH_TTL if remember else ACCESS_TTL)))
    return _tokens(access, refresh, ACCESS_TTL)


def _lookup(token, kind):
    match = re.fullmatch(r"(r9[ar])\.([0-9a-f]{32})\.[0-9a-f]{64}", token)
    if not match or match[1] != kind:
        return None, None
    with MainDb().session.get_bind().connect() as conn:
        row = conn.execute(select(sessions).where(sessions.c.ID == match[2])).first()
    if not row:
        return None, None
    user = User().get_user(row.USERNAME)
    if not user or not user.password_hash or not user.account_key:
        return None, None
    return row, user


def access_user(token):
    row, user = _lookup(token, "r9a")
    if (row and row.ACCESS_EXPIRES_AT > int(time.time())
            and hmac.compare_digest(row.ACCESS_DIGEST, _digest(user, token))):
        user.mobile_session_id = row.ID
        return user
    return None


def revoke_access(user, token):
    with MainDb().session.get_bind().begin() as conn:
        conn.execute(sessions.delete().where(sessions.c.ID == user.mobile_session_id,
                                             sessions.c.ACCESS_DIGEST == _digest(user, token)))


def exchange(token, request_id, *, revoke=False):
    """Rotate once. A lost reply can be recovered with the same Keychain request ID."""
    if not re.fullmatch(r"[0-9a-f]{32}", request_id):
        return None
    row, user = _lookup(token, "r9r")
    now = int(time.time())
    if not row or not row.REFRESH_DIGEST or row.EXPIRES_AT <= now:
        return None

    # The request ID is randomly chosen before dispatch and replaced only when
    # both new secrets are durable. Derive the same pair on a transport retry,
    # without storing bearer tokens or accepting the old token with a new ID.
    def successor(kind):
        secret = _digest(user, f"{kind}:{token}:{request_id}")
        return f"{kind}.{row.ID}.{secret}"

    access, refresh = successor("r9a"), successor("r9r")
    current = _digest(user, token)
    rotated = _digest(user, refresh)
    active = (sessions.c.ID == row.ID, sessions.c.EXPIRES_AT > now)
    with MainDb().session.get_bind().begin() as conn:
        if revoke:
            # Logout can race the rotation or follow a lost refresh response.
            conn.execute(sessions.delete().where(*active, sessions.c.REFRESH_DIGEST.in_([current, rotated])))
            return None
        changed = conn.execute(sessions.update().where(*active, sessions.c.REFRESH_DIGEST == current).values(
            ACCESS_DIGEST=_digest(user, access), ACCESS_EXPIRES_AT=now + ACCESS_TTL,
            REFRESH_DIGEST=rotated, EXPIRES_AT=now + REFRESH_TTL))
        if changed.rowcount:
            return _tokens(access, refresh, ACCESS_TTL)
        # A retry must neither extend the lifetime nor resurrect a revoked login.
        expires = conn.scalar(select(sessions.c.ACCESS_EXPIRES_AT).where(*active, sessions.c.REFRESH_DIGEST == rotated))
        if expires is not None:
            return _tokens(access, refresh, max(0, expires - now))
    return None

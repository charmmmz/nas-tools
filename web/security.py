import datetime
import hmac
import secrets
import time
from functools import wraps

import jwt
from flask import g, has_request_context, request
from flask_login import current_user
from sqlalchemy import select

from app.db.main_db import MainDb
from app.db.models import ApiSession
from config import Config
from web import mobile_sessions


SESSION_TTL = 4 * 3600
RENEW_AFTER = 2 * 3600
SESSION_LIMIT = 256


def extract_authorization_value(auth_header):
    """
    Return the actual credential from Authorization.
    Supports both raw values and "Bearer <value>".
    """
    if not auth_header:
        return ""
    return str(auth_header).split()[-1].strip()


def is_api_key_authorized(auth_header):
    """
    Check whether an Authorization value matches the configured API key.
    """
    auth = extract_authorization_value(auth_header)
    api_key = Config().get_config("security").get("api_key")
    return bool(auth and api_key and auth == api_key)


def require_auth(func):
    """
    API安全认证
    """

    @wraps(func)
    def wrapper(*args, **kwargs):
        auth = request.headers.get("Authorization")
        if is_api_key_authorized(auth):
            return func(*args, **kwargs)
        return {
            "code": 401,
            "success": False,
            "message": "安全认证未通过，请检查ApiKey"
        }

    return wrapper


def request_user():
    """Use the credential authenticated by this route, never a caller-supplied user ID."""
    if not has_request_context():
        return None
    if request.blueprint == 'apiv1' or hasattr(g, 'api_user'):
        return getattr(g, 'api_user', None)
    return current_user if current_user.is_authenticated else None


def is_admin():
    user = request_user()
    return user is not None and user.id == 0


def account_key():
    return getattr(request_user(), 'account_key', None)


def generate_access_token(username: str, algorithm: str = 'HS256', exp: float = 2, *, account=None):
    """
    生成access_token
    :param username: 用户名(自定义部分)
    :param algorithm: 加密算法
    :param exp: 过期时间，默认2小时
    :return:token
    """

    now = datetime.datetime.utcnow()
    exp_datetime = now + datetime.timedelta(hours=exp)
    access_payload = {
        'exp': exp_datetime,
        'iat': now,
        'jti': secrets.token_hex(16),
        'username': username,
        'account': account
    }
    access_token = jwt.encode(access_payload,
                              Config().get_config("security").get("api_key"),
                              algorithm=algorithm)
    return access_token


def __decode_auth_token(token: str, algorithms='HS256'):
    """
    解密token
    :param token:token字符串
    :return: 是否有效，playload
    """
    key = Config().get_config("security").get("api_key")
    try:
        payload = jwt.decode(token,
                             key=key,
                             algorithms=algorithms)
    except jwt.ExpiredSignatureError:
        return False, jwt.decode(token,
                                 key=key,
                                 algorithms=algorithms,
                                 options={'verify_exp': False})
    except (jwt.DecodeError, jwt.InvalidTokenError, jwt.ImmatureSignatureError):
        return False, {}
    else:
        return True, payload


def identify(auth_header: str):
    """
    用户鉴权，返回是否有效、用户名
    """
    flag = False
    if auth_header:
        flag, payload = __decode_auth_token(auth_header)
        if payload:
            return flag, payload.get("username") or ""
    return flag, ""


def _session_digest(user, token):
    # A password change invalidates the handle. Never persist the bearer token.
    return hmac.digest(user.password_hash.encode(), token.encode(), 'sha256').hex()


def start_session(user):
    token = generate_access_token(user.username, account=user.account_key)
    now = int(time.time())
    sessions = ApiSession.__table__
    with MainDb().session.get_bind().begin() as conn:
        conn.execute(sessions.delete().where(ApiSession.EXPIRES_AT <= now))
        oldest = select(ApiSession.DIGEST).order_by(ApiSession.EXPIRES_AT.desc()).offset(SESSION_LIMIT - 1)
        conn.execute(sessions.delete().where(ApiSession.DIGEST.in_(oldest)))
        conn.execute(sessions.insert().values(DIGEST=_session_digest(user, token), EXPIRES_AT=now + SESSION_TTL))
    return token


def end_session(user, token):
    if token.startswith("r9a."):
        return mobile_sessions.revoke_access(user, token)
    with MainDb().session.get_bind().begin() as conn:
        conn.execute(ApiSession.__table__.delete().where(ApiSession.DIGEST == _session_digest(user, token)))


def token_user(token):
    """The original signed token remains the handle for a registered, renewable session."""
    from web.backend.user import User

    if not token:
        return None
    if token.startswith("r9a."):
        return mobile_sessions.access_user(token)
    if token.startswith("r9r."):
        return None
    _, payload = __decode_auth_token(token)
    if not payload.get('account') or not payload.get('username'):
        return None
    user = User().get_user(payload['username'])
    if not user or not user.password_hash or user.account_key != payload['account']:
        return None
    now = int(time.time())
    match = ApiSession.DIGEST == _session_digest(user, token)
    with MainDb().session.get_bind().begin() as conn:
        expires = conn.scalar(select(ApiSession.EXPIRES_AT).where(match))
        if not expires or expires <= now:
            return None
        if now >= expires - SESSION_TTL + RENEW_AFTER:
            # Never reinsert a session revoked by a concurrent logout.
            renewed = conn.execute(ApiSession.__table__.update().where(
                match, ApiSession.EXPIRES_AT > now
            ).values(EXPIRES_AT=now + SESSION_TTL))
            if not renewed.rowcount:
                return None
    return user


def login_required(func):
    """
    登录保护，验证用户是否登录
    :param func:
    :return:
    """

    @wraps(func)
    def wrapper(*args, **kwargs):

        def auth_failed():
            return {
                "code": 403,
                "success": False,
                "error": "invalid_session",
                "message": "安全认证未通过，请检查Token"
            }

        token = request.headers.get("Authorization", default=None)
        g.api_user = None
        if is_api_key_authorized(token):
            return func(*args, **kwargs)
        g.api_user = token_user(extract_authorization_value(token))
        if g.api_user is None:
            return auth_failed()
        return func(*args, **kwargs)

    return wrapper

import datetime
from functools import wraps

import jwt
from flask import g, has_request_context, request
from flask_login import current_user

from app.utils import TokenCache
from config import Config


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


def token_user(token):
    """Only a registered session for the same account generation can be renewed."""
    from web.backend.user import User

    latest = TokenCache.get(token) if token else None
    if not latest:
        return None
    valid, payload = __decode_auth_token(latest)
    if not payload.get('account') or not payload.get('username'):
        return None
    user = User().get_user(payload['username'])
    if not user or user.account_key != payload['account']:
        TokenCache.delete(token)
        return None
    if not valid:
        TokenCache.set(token, generate_access_token(user.username, account=user.account_key))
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

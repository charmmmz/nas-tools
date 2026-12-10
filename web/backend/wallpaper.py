import base64
import datetime
from dataclasses import dataclass
from functools import lru_cache

from app.media import Media
from app.utils import RequestUtils, ExceptionUtils
from config import Config


@dataclass(frozen=True)
class LoginWallpaper:
    image: str
    movie: dict | None = None


def get_login_wallpaper(today=None) -> LoginWallpaper | None:
    """
    获取Base64编码的壁纸图片和对应电影信息
    """
    today = today or datetime.datetime.now().strftime('%Y%m%d')
    return _get_login_wallpaper(today)


def refresh_login_wallpaper():
    """
    清除缓存并刷新登录壁纸
    """
    _get_login_wallpaper.cache_clear()
    return get_login_wallpaper()


@lru_cache(maxsize=2)
def _get_login_wallpaper(today) -> LoginWallpaper | None:
    """
    按日期缓存登录壁纸，并在首选来源不可用时尝试备用来源
    """
    wallpaper = Config().get_config('app').get('wallpaper')
    tmdbkey = Config().get_config('app').get('rmt_tmdbkey')
    if (not wallpaper or wallpaper == "themoviedb") and tmdbkey:
        wallpaper_sources = (
            __get_themoviedb_wallpaper,
            __get_bing_wallpaper,
        )
    else:
        wallpaper_sources = (__get_bing_wallpaper,)

    for wallpaper_source in wallpaper_sources:
        try:
            img_url, movie = wallpaper_source(today)
            if not img_url:
                continue
            res = RequestUtils(timeout=10).get_res(img_url)
            if res and res.status_code == 200 and res.content:
                return LoginWallpaper(image=base64.b64encode(res.content).decode(), movie=movie)
        except Exception as err:
            ExceptionUtils.exception_traceback(err)
    return None


def __get_themoviedb_wallpaper(_today):
    """
    获取TMDB随机电影的背景图和电影信息
    """
    movie = Media().get_random_discover_movie()
    return (movie["backdrop"], movie) if movie else ("", None)


def __get_bing_wallpaper(today):
    """
    获取Bing每日壁纸
    """
    url = "https://cn.bing.com/HPImageArchive.aspx?format=js&idx=0&n=1&today=%s" % today
    try:
        resp = RequestUtils(timeout=5).get_res(url)
        if resp and resp.status_code == 200:
            payload = resp.json() or {}
            for image in payload.get('images') or []:
                image_url = image.get('url')
                if image_url:
                    return f"https://cn.bing.com{image_url}", None
    except Exception as err:
        ExceptionUtils.exception_traceback(err)
    return "", None

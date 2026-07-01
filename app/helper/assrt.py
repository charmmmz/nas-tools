import os
from urllib.parse import unquote, urlparse

from app.utils import RequestUtils
from config import Config, RMT_MEDIAEXT, RMT_SUBEXT


class Assrt:
    _default_base_url = "https://api.assrt.net"
    _search_count = 5

    def __init__(self, token=None, base_url=None, request=None):
        self._token = token
        self._base_url = (base_url or self._default_base_url).rstrip("/")
        self._request = request

    def is_configured(self):
        return bool(self._token)

    def search_subtitles(self, item):
        if not self.is_configured():
            return []
        query, is_file = self.__search_query(item)
        if not query or len(query) < 3:
            return []
        params = {
            "token": self._token,
            "q": query,
            "cnt": self._search_count,
            "pos": 0
        }
        if is_file:
            params.update({
                "is_file": 1,
                "no_muxer": 1
            })
        payload = self.__get_json("/v1/sub/search", params=params)
        if not payload:
            return []
        return (payload.get("sub") or {}).get("subs") or []

    def get_downloads(self, subtitle_id):
        if not self.is_configured() or not subtitle_id:
            return []
        payload = self.__get_json("/v1/sub/detail", params={
            "token": self._token,
            "id": subtitle_id
        })
        if not payload:
            return []
        subs = (payload.get("sub") or {}).get("subs") or []
        downloads = []
        for subtitle in subs:
            for file_item in subtitle.get("filelist") or []:
                filename = file_item.get("f") or ""
                url = file_item.get("url") or ""
                if url and self.__is_supported_subtitle(filename):
                    downloads.append({
                        "url": url,
                        "filename": filename
                    })
        if downloads:
            return downloads
        for subtitle in subs:
            url = subtitle.get("url") or ""
            filename = subtitle.get("filename") or self.__filename_from_url(url)
            if url and (self.__is_supported_subtitle(filename) or self.__is_supported_archive(filename)):
                downloads.append({
                    "url": url,
                    "filename": filename
                })
        return downloads

    def __get_json(self, path, params):
        response = self.__request().get_res(url="%s%s" % (self._base_url, path), params=params)
        if not response or response.status_code != 200:
            return None
        try:
            payload = response.json()
        except Exception:
            return None
        if not payload or payload.get("status") != 0:
            return None
        return payload

    def __request(self):
        if self._request:
            return self._request
        return RequestUtils(proxies=Config().get_proxies())

    @staticmethod
    def __search_query(item):
        file_path = item.get("file") if item else None
        if file_path:
            filename = os.path.basename(str(file_path).replace("\\", "/"))
            filename_ext = os.path.splitext(filename)[-1].lower()
            if filename_ext in RMT_MEDIAEXT:
                filename = os.path.splitext(filename)[0]
            if filename:
                return filename, True
        name = (item or {}).get("name") or (item or {}).get("title") or ""
        year = (item or {}).get("year") or ""
        query = "%s %s" % (name, year) if year else name
        return query.strip(), False

    @staticmethod
    def __is_supported_subtitle(filename):
        return os.path.splitext(filename or "")[-1].lower() in RMT_SUBEXT

    @staticmethod
    def __is_supported_archive(filename):
        return os.path.splitext(filename or "")[-1].lower() == ".zip"

    @staticmethod
    def __filename_from_url(url):
        if not url:
            return ""
        return unquote(os.path.basename(urlparse(url).path))

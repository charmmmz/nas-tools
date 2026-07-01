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
        for query, is_file in self.__search_queries(item):
            if not query or len(query) < 3:
                continue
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
            if payload is None:
                return []
            subtitles = self.__normalize_search_results((payload.get("sub") or {}).get("subs") or [])
            if subtitles:
                return subtitles
        return []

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
            return self.__sort_downloads(downloads)
        for subtitle in subs:
            url = subtitle.get("url") or ""
            filename = subtitle.get("filename") or self.__filename_from_url(url)
            if url and (self.__is_supported_subtitle(filename) or self.__is_supported_archive(filename)):
                downloads.append({
                    "url": url,
                    "filename": filename
                })
        return self.__sort_downloads(downloads)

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
    def __search_queries(item):
        item = item or {}
        queries = []
        file_path = item.get("file") if item else None
        if file_path:
            filename = os.path.basename(str(file_path).replace("\\", "/"))
            filename_ext = os.path.splitext(filename)[-1].lower()
            if filename_ext in RMT_MEDIAEXT:
                filename = os.path.splitext(filename)[0]
            if filename:
                queries.append((filename, True))
        name = item.get("name") or ""
        title = item.get("title") or ""
        year = (item or {}).get("year") or ""
        for title_item in [name, title]:
            if not title_item:
                continue
            if year:
                queries.append(("%s %s" % (title_item, year), False))
            queries.append((title_item, False))
        deduped = []
        seen = set()
        for query, is_file in queries:
            query = str(query or "").strip()
            key = (query.lower(), bool(is_file))
            if not query or key in seen:
                continue
            seen.add(key)
            deduped.append((query, is_file))
        return deduped

    @classmethod
    def __normalize_search_results(cls, subtitles):
        results = []
        for subtitle in subtitles:
            if not isinstance(subtitle, dict):
                continue
            normalized = dict(subtitle)
            if not normalized.get("id") and normalized.get("fileid"):
                normalized["id"] = normalized.get("fileid")
            results.append(normalized)
        return sorted(results, key=cls.__subtitle_rank)

    @classmethod
    def __sort_downloads(cls, downloads):
        return sorted(downloads, key=lambda download: cls.__text_rank(download.get("filename")))

    @classmethod
    def __subtitle_rank(cls, subtitle):
        text = " ".join([
            str(subtitle.get("m_langn") or ""),
            str(subtitle.get("m_lang") or ""),
            str((subtitle.get("lang") or {}).get("desc") or ""),
            str(subtitle.get("sub_name") or ""),
            str(subtitle.get("filename") or ""),
            str(subtitle.get("videoname") or ""),
            str(subtitle.get("m_videoname") or ""),
        ])
        return cls.__text_rank(text)

    @staticmethod
    def __text_rank(text):
        text = str(text or "").lower()
        if any(keyword in text for keyword in ["langchs", "简", "简中", "chs", "zh-cn"]):
            return 0
        if any(keyword in text for keyword in ["langcht", "繁", "繁中", "cht", "zh-tw"]):
            return 1
        if any(keyword in text for keyword in ["中文", "中字", "chinese", "zh", "中"]):
            return 2
        if any(keyword in text for keyword in ["langeng", "eng", "english", "英"]):
            return 3
        return 4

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

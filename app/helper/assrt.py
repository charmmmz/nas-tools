import os
import re
import unicodedata
from urllib.parse import unquote, urlparse

from app.utils import RequestUtils
from config import Config, RMT_MEDIAEXT, RMT_SUBEXT


class AssrtError(Exception):
    """The provider was unavailable or did not accept the request."""


class Assrt:
    _default_base_url = "https://api.assrt.net"
    _search_count = 5

    def __init__(self, token=None, base_url=None, request=None, *, strict=False):
        self._token = token
        self._base_url = (base_url or self._default_base_url).rstrip("/")
        self._request = request
        self._strict = strict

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
            subtitles = [
                subtitle for subtitle in subtitles
                if self.__is_relevant_subtitle(subtitle, item)
            ]
            if subtitles:
                return subtitles
        return []

    def search_candidates(self, item, *, downloadable_only=False):
        subtitles = self.search_subtitles(item)
        candidates = []
        for subtitle in subtitles[:self._search_count]:
            subtitle_id = subtitle.get("id")
            if not subtitle_id:
                continue
            details = self.get_subtitle_detail(subtitle_id)
            if downloadable_only and not self.__downloads(details):
                continue
            # A selected episode can occur after the first eight filenames in a season pack.
            limit = 512 if item.get("episode_code") else 8
            candidates.append(self.__candidate_from_subtitle(subtitle, details[0] if details else None, limit))
        return candidates

    def get_subtitle_detail(self, subtitle_id):
        if not self.is_configured() or not subtitle_id:
            return []
        payload = self.__get_json("/v1/sub/detail", params={
            "token": self._token,
            "id": subtitle_id
        })
        if not payload:
            return []
        return (payload.get("sub") or {}).get("subs") or []

    def get_downloads(self, subtitle_id):
        if not self.is_configured() or not subtitle_id:
            return []
        return self.__downloads(self.get_subtitle_detail(subtitle_id))

    def __downloads(self, subs):
        downloads = []
        for subtitle in subs:
            language = self.__language_metadata(subtitle)
            for file_item in subtitle.get("filelist") or []:
                filename = file_item.get("f") or ""
                url = file_item.get("url") or ""
                if url and self.__is_supported_subtitle(filename):
                    download = {
                        "url": url,
                        "filename": filename
                    }
                    if language:
                        download["language"] = language
                    downloads.append(download)
        if downloads:
            return self.__sort_downloads(downloads)
        for subtitle in subs:
            language = self.__language_metadata(subtitle)
            url = subtitle.get("url") or ""
            filename = subtitle.get("filename") or self.__filename_from_url(url)
            if url and (self.__is_supported_subtitle(filename) or self.__is_supported_archive(filename)):
                download = {
                    "url": url,
                    "filename": filename
                }
                if language:
                    download["language"] = language
                downloads.append(download)
        return self.__sort_downloads(downloads)

    def __get_json(self, path, params):
        response = self.__request().get_res(url="%s%s" % (self._base_url, path), params=params)
        try:
            payload = response.json() if response and response.status_code == 200 else None
        except ValueError:
            payload = None
        if not isinstance(payload, dict) or payload.get("status") != 0:
            if self._strict:
                raise AssrtError()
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
        if item.get("episode_code"):
            queries.extend((f"{t} {item['episode_code']}", False) for t in (name, title) if t)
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
    def __is_relevant_subtitle(cls, subtitle, item):
        """
        Assrt search is fuzzy and may return unrelated titles that merely share
        common words. Only accept results whose identity fields match the media
        title (localized or original), and reject clearly different release years.
        """
        titles = cls.__media_titles(item)
        if not titles:
            return False
        identity_texts = [
            subtitle.get("sub_name"),
            subtitle.get("native_name"),
            subtitle.get("title"),
            subtitle.get("filename"),
            subtitle.get("videoname"),
            subtitle.get("m_videoname"),
        ]
        matched_texts = []
        for identity_text in identity_texts:
            normalized_identity = cls.__normalize_match_text(identity_text)
            if normalized_identity and any(
                    cls.__title_matches(title, normalized_identity) for title in titles):
                matched_texts.append(normalized_identity)
        if not matched_texts:
            return False

        target_year = cls.__year_value((item or {}).get("year"))
        if not target_year:
            return True
        candidate_years = {
            int(year)
            for text in matched_texts
            for year in re.findall(r"\b(?:19|20)\d{2}\b", text)
        }
        return not candidate_years or any(abs(year - target_year) <= 1 for year in candidate_years)

    @classmethod
    def __media_titles(cls, item):
        item = item or {}
        year = cls.__year_value(item.get("year"))
        titles = []
        for value in [item.get("name"), item.get("title")]:
            title = cls.__normalize_match_text(value)
            if year:
                title = re.sub(r"\b%s\b" % year, " ", title)
                title = " ".join(title.split())
            if title and title not in titles:
                titles.append(title)
        return titles

    @staticmethod
    def __normalize_match_text(value):
        value = unicodedata.normalize("NFKC", str(value or "")).casefold()
        return " ".join(re.sub(r"[^\w]+", " ", value, flags=re.UNICODE).split())

    @staticmethod
    def __title_matches(title, identity):
        if not title or not identity:
            return False
        title_tokens = title.split()
        identity_tokens = identity.split()
        if len(title_tokens) == 1:
            token = title_tokens[0]
            if re.search(r"[\u3400-\u9fff]", token):
                return token in identity
            return token in identity_tokens
        if " %s " % title in " %s " % identity:
            return True
        stopwords = {"a", "an", "and", "of", "the", "to"}
        meaningful_tokens = [token for token in title_tokens if token not in stopwords and len(token) > 1]
        if len(meaningful_tokens) < 3:
            return False
        matched = sum(1 for token in meaningful_tokens if token in identity_tokens)
        return matched >= max(3, (len(meaningful_tokens) * 3 + 3) // 4)

    @staticmethod
    def __year_value(value):
        try:
            year = int(value)
        except (TypeError, ValueError):
            return None
        return year if 1900 <= year <= 2100 else None

    @classmethod
    def __sort_downloads(cls, downloads):
        return sorted(downloads, key=lambda download: cls.__text_rank(download.get("filename")))

    @classmethod
    def __candidate_from_subtitle(cls, subtitle, detail, file_limit=8):
        subtitle = subtitle or {}
        detail = detail or {}
        combined = dict(subtitle)
        combined.update(detail)
        subtitle_id = subtitle.get("id") or subtitle.get("fileid") or detail.get("id")
        filename = combined.get("filename") or combined.get("sub_name") or ""
        files = []
        for file_item in combined.get("filelist") or []:
            if not isinstance(file_item, dict):
                continue
            file_name = file_item.get("f")
            if file_name:
                files.append(file_name)
        return {
            "id": subtitle_id,
            "name": subtitle.get("sub_name")
            or combined.get("native_name")
            or combined.get("title")
            or filename
            or str(subtitle_id),
            "native_name": combined.get("native_name") or "",
            "video_name": combined.get("videoname") or combined.get("m_videoname") or "",
            "language": cls.__language_text(combined),
            "format": combined.get("subtype") or os.path.splitext(filename)[-1].lstrip("."),
            "upload_time": combined.get("upload_time") or "",
            "download_count": combined.get("down_count") or combined.get("download_count") or 0,
            "view_count": combined.get("view_count") or 0,
            "vote_score": combined.get("vote_score") or 0,
            "release_site": combined.get("release_site") or "",
            "files": files[:file_limit],
        }

    @staticmethod
    def __language_text(subtitle):
        lang = subtitle.get("lang") or {}
        if isinstance(lang, dict) and lang.get("desc"):
            return lang.get("desc")
        for key in ["m_lang", "m_langn"]:
            value = subtitle.get(key)
            if isinstance(value, list):
                return ", ".join([str(item) for item in value if item])
            if value:
                return str(value)
        return ""

    @classmethod
    def __language_metadata(cls, subtitle):
        subtitle = subtitle or {}
        flags = set()
        lang = subtitle.get("lang") or {}
        if isinstance(lang, dict):
            langlist = lang.get("langlist") or {}
            if isinstance(langlist, dict):
                flags.update(str(key).lower() for key, enabled in langlist.items() if enabled)
            elif isinstance(langlist, list):
                flags.update(str(item).lower() for item in langlist if item)
        for key in ["m_lang", "m_langn"]:
            value = subtitle.get(key)
            if isinstance(value, list):
                flags.update(str(item).lower() for item in value if item)
            elif value:
                flags.add(str(value).lower())
        description = cls.__language_text(subtitle)
        if not description and not flags:
            return None
        return {
            "desc": description,
            "flags": sorted(flags),
        }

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

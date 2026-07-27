# -*- coding: utf-8 -*-

import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.library_subtitle import LibrarySubtitleService

os.environ.setdefault("NASTOOL_CONFIG", os.path.join(tempfile.gettempdir(), "nastool-test-config.yaml"))

from web.action import WebAction


class FakeMediaDb:
    def __init__(self, items):
        self.items = items
        self.calls = []

    def list_synced_items(self, server_type=None, item_type=None, keyword=None,
                          page=1, page_size=30, sort_by="title"):
        self.calls.append({
            "server_type": server_type,
            "item_type": item_type,
            "keyword": keyword,
            "page": page,
            "page_size": page_size,
            "sort_by": sort_by,
        })
        return self.items, len(self.items)


class LibrarySubtitleServiceTest(unittest.TestCase):
    def test_list_items_returns_movie_files_with_existing_subtitles(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            movie_path = os.path.join(temp_dir, "Obsession (2026) - 2160p WEB-DL.mkv")
            with open(movie_path, "w", encoding="utf-8") as file:
                file.write("video")
            with open(os.path.join(temp_dir, "Obsession (2026) - 2160p WEB-DL.zh-CN.assrt.srt"),
                      "w", encoding="utf-8") as file:
                file.write("subtitle")
            with open(os.path.join(temp_dir, "Obsession (2026) - 2160p WEB-DL.zh.assrt.ass"),
                      "w", encoding="utf-8") as file:
                file.write("subtitle")
            with open(os.path.join(temp_dir, "Obsession (2026) - 2160p WEB-DL.eng.srt"),
                      "w", encoding="utf-8") as file:
                file.write("subtitle")
            with open(os.path.join(temp_dir, "Other Movie.zh-CN.srt"), "w", encoding="utf-8") as file:
                file.write("subtitle")

            service = LibrarySubtitleService(media_db=FakeMediaDb([
                SimpleNamespace(
                    ID=1,
                    SERVER="emby",
                    LIBRARY="movies",
                    ITEM_ID="133653",
                    ITEM_TYPE="Movie",
                    TITLE="Obsession",
                    ORGIN_TITLE="Obsession",
                    YEAR="2026",
                    TMDBID="1339713",
                    IMDBID="tt37287335",
                    PATH=movie_path,
                ),
                SimpleNamespace(
                    ID=2,
                    SERVER="emby",
                    LIBRARY="shows",
                    ITEM_ID="tv-1",
                    ITEM_TYPE="Series",
                    TITLE="A Show",
                    ORGIN_TITLE="A Show",
                    YEAR="2026",
                    TMDBID="1",
                    IMDBID="tt1",
                    PATH=temp_dir,
                ),
            ]))

            result = service.list_items(page=2, page_size=10, keyword="obsession",
                                        sort_by="date_created")

        self.assertEqual(result["code"], 0)
        self.assertEqual(result["page"], 2)
        self.assertEqual(result["page_size"], 10)
        self.assertEqual(result["total"], 2)
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["title"], "Obsession")
        self.assertEqual(result["items"][0]["name"], "Obsession (2026) - 2160p WEB-DL.mkv")
        self.assertEqual([subtitle["filename"] for subtitle in result["items"][0]["subtitles"]], [
            "Obsession (2026) - 2160p WEB-DL.eng.srt",
            "Obsession (2026) - 2160p WEB-DL.zh-CN.assrt.srt",
            "Obsession (2026) - 2160p WEB-DL.zh.assrt.ass",
        ])
        self.assertEqual(result["items"][0]["subtitles"][1]["language"], "zh-CN")
        self.assertEqual(result["items"][0]["subtitles"][1]["source"], "assrt")
        self.assertEqual(result["items"][0]["subtitles"][2]["language"], "zh-CN")
        self.assertEqual(result["items"][0]["subtitles"][2]["source"], "assrt")
        self.assertEqual(service.media_db.calls[0]["item_type"], ["Movie", "movie"])
        self.assertEqual(service.media_db.calls[0]["keyword"], "obsession")
        self.assertEqual(service.media_db.calls[0]["sort_by"], "date_created")

    def test_list_items_falls_back_to_title_sort_for_unknown_option(self):
        service = LibrarySubtitleService(media_db=FakeMediaDb([]))

        service.list_items(sort_by="unsupported")

        self.assertEqual(service.media_db.calls[0]["sort_by"], "title")

    def test_list_items_keeps_missing_path_visible_without_subtitle_scan_failure(self):
        service = LibrarySubtitleService(media_db=FakeMediaDb([
            SimpleNamespace(
                ID=3,
                SERVER="emby",
                LIBRARY="movies",
                ITEM_ID="missing",
                ITEM_TYPE="Movie",
                TITLE="Missing",
                ORGIN_TITLE="Missing",
                YEAR="2024",
                TMDBID="9",
                IMDBID="tt9",
                PATH="/path/does/not/exist/Missing.mkv",
            ),
        ]))

        result = service.list_items()

        self.assertEqual(result["code"], 0)
        self.assertEqual(result["items"][0]["exists"], False)
        self.assertEqual(result["items"][0]["subtitles"], [])
        self.assertEqual(result["items"][0]["downloadable"], False)

    def test_subtitle_request_payload_uses_synced_movie_path_and_file_name(self):
        movie_path = "/video/Obsession (2026)/Obsession (2026) - 2160p WEB-DL.mkv"
        service = LibrarySubtitleService(media_db=FakeMediaDb([
            SimpleNamespace(
                ID=1,
                SERVER="emby",
                LIBRARY="movies",
                ITEM_ID="133653",
                ITEM_TYPE="Movie",
                TITLE="Obsession",
                ORGIN_TITLE="Obsession",
                YEAR="2026",
                TMDBID="1339713",
                IMDBID="tt37287335",
                PATH=movie_path,
            ),
        ]))

        payload = service.build_download_payload(item_id="1")

        self.assertEqual(payload, {
            "path": movie_path,
            "name": "Obsession (2026) - 2160p WEB-DL.mkv",
        })

    def test_list_items_resolves_media_server_path_to_local_movie_path(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            local_root = os.path.join(temp_dir, "video4", "link", "Movie")
            local_dir = os.path.join(local_root, "外语电影", "Obsession (2026)")
            os.makedirs(local_dir)
            local_movie = os.path.join(local_dir, "Obsession (2026) - 2160p WEB-DL HDR10 DV.mp4")
            server_movie = "/data4/link/Movie/外语电影/Obsession (2026)/Obsession (2026) - 2160p WEB-DL HDR10 DV.mp4"
            with open(local_movie, "w", encoding="utf-8") as file:
                file.write("video")
            with open(os.path.join(local_dir, "Obsession (2026) - 2160p WEB-DL HDR10 DV.zh-CN.assrt.srt"),
                      "w", encoding="utf-8") as file:
                file.write("subtitle")

            service = LibrarySubtitleService(
                media_db=FakeMediaDb([
                    SimpleNamespace(
                        ID=1,
                        SERVER="emby",
                        LIBRARY="movies",
                        ITEM_ID="133653",
                        ITEM_TYPE="Movie",
                        TITLE="Obsession",
                        ORGIN_TITLE="Obsession",
                        YEAR="2026",
                        TMDBID="1339713",
                        IMDBID="tt37287335",
                        PATH=server_movie,
                    ),
                ]),
                media_paths=[local_root],
            )

            result = service.list_items()
            payload = service.build_download_payload(item_id="1")

        item = result["items"][0]
        self.assertEqual(item["path"], local_movie)
        self.assertEqual(item["server_path"], server_movie)
        self.assertEqual(item["exists"], True)
        self.assertEqual(item["downloadable"], True)
        self.assertEqual(item["subtitles"][0]["filename"],
                         "Obsession (2026) - 2160p WEB-DL HDR10 DV.zh-CN.assrt.srt")
        self.assertEqual(payload, {
            "path": local_movie,
            "name": "Obsession (2026) - 2160p WEB-DL HDR10 DV.mp4",
        })


class FakeLibrarySubtitleService:
    calls = []

    def list_items(self, page=1, page_size=30, keyword=None, sort_by="title"):
        self.__class__.calls.append({
            "page": page,
            "page_size": page_size,
            "keyword": keyword,
            "sort_by": sort_by,
        })
        return {
            "code": 0,
            "items": [{"id": "1", "title": "Obsession"}],
            "total": 1,
            "page": page,
            "page_size": page_size,
        }


class LibrarySubtitleWebActionTest(unittest.TestCase):
    def test_web_action_lists_library_subtitle_items(self):
        FakeLibrarySubtitleService.calls = []
        action = object.__new__(WebAction)

        with patch("web.action.LibrarySubtitleService", return_value=FakeLibrarySubtitleService()):
            WebAction.__init__(action)
            result = action.action("list_library_subtitles", {
                "page": "2",
                "page_size": "12",
                "keyword": "obsession",
                "sort_by": "date_created",
            })

        self.assertEqual(result["code"], 0)
        self.assertEqual(result["items"][0]["title"], "Obsession")
        self.assertEqual(FakeLibrarySubtitleService.calls, [{
            "page": "2",
            "page_size": "12",
            "keyword": "obsession",
            "sort_by": "date_created",
        }])


if __name__ == "__main__":
    unittest.main()

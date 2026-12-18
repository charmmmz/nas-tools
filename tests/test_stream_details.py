import json
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.stream_details import probe_fields, stream_fields, stream_key
from web.backend.film_detail import _versions, inspect_streams


def fields(rows):
    return {row["label"]: (row["value"], row.get("unit")) for row in rows}


class StreamDetailTest(TestCase):
    def setUp(self):
        self.video = {"Type": "Video", "Index": 0, "Codec": "hevc", "Width": 3840, "Height": 2160,
                      "BitDepth": 10, "RealFrameRate": 23.976023, "ColorPrimaries": "bt2020",
                      "ColorTransfer": "smpte2084", "PixelFormat": "yuv420p10le", "Profile": "Main 10"}
        self.streams = [self.video,
                        {"Type": "Audio", "Index": 1, "Codec": "flac", "Language": "eng", "Channels": 1,
                         "SampleRate": 48000, "IsDefault": True, "Title": "Original Mono Mix", "BitRate": 480000},
                        {"Type": "Audio", "Index": 4, "Codec": "truehd", "Channels": 8, "Language": "eng",
                         "AudioSpatialFormat": "DolbyAtmos"}]
        self.tracks = [{"@type": "General", "CompleteName": "/private/secret.mkv"},
                       {"@type": "Audio", "Format": "MLP FBA", "StreamOrder": "4", "BitRate_Mode": "VBR",
                        "BitRate": "5000000", "BitRate_Maximum": "6580000", "StreamSize": "3739263876",
                        "SamplingRate": "48000", "extra": {"NumberOfDynamicObjects": "13", "BedChannelCount": "1"}},
                       {"@type": "Video", "StreamOrder": "0", "Format": "HEVC", "BitRate": "51160000",
                        "DisplayAspectRatio": "1.778"},
                       {"@type": "Audio", "StreamOrder": "1", "Format": "FLAC", "BitDepth": "16"}]

    def test_table_is_per_stream_and_contains_no_header_or_explanatory_data(self):
        result = stream_fields(self.streams, 43177188061, self.tracks)
        self.assertEqual(fields(result["video"]), {
            "分辨率": ("3840 × 2160", None), "帧率": ("23.976", "fps"), "平均码率": ("51.16", "Mbps"),
            "画幅": ("16:9", None), "色深": ("10", "bit"), "色度采样": ("4:2:0", None),
            "色域": ("BT.2020", None), "编码档次": ("Main 10", None), "传递函数": ("PQ", None)})
        self.assertEqual(fields(result["audio"]["1"]), {
            "平均码率": ("5.00", "Mbps"), "采样率": ("48", "kHz"), "动态对象": ("13", "个"),
            "峰值码率": ("6.58", "Mbps"), "码率模式": ("VBR", None), "音轨大小": ("3.48", "GiB")})
        self.assertEqual(fields(result["audio"]["0"]), {
            "码率": ("480", "kbps"), "采样率": ("48", "kHz"), "位深": ("16", "bit")})
        for token in ("secret", "LFE", "TrueHD", "7.1", "FLAC"):
            self.assertNotIn(token, json.dumps(result))

    def test_dtsx_height_requires_explicit_layout_not_base_channel_count(self):
        dts = {"Type": "Audio", "Index": 2, "Codec": "dts", "Channels": 8, "AudioSpatialFormat": "DTSX"}
        track = {"@type": "Audio", "StreamOrder": "2", "Format": "DTS", "Format_AdditionalFeatures": "XLL X",
                 "Channels": "12", "ChannelLayout": "C L R Ls Rs LFE Lsr Rsr Lh Rh Lhr Rhr",
                 "BitDepth": "18", "Compression_Mode": "Lossless"}
        rows = fields(stream_fields([dts], None, [track])["audio"]["0"])
        self.assertEqual(rows["高度声道"], ("4", "个"))
        self.assertEqual(rows["总声道数"], ("12", "个"))
        self.assertEqual(rows["基础编码"], ("DTS-HD MA", None))
        self.assertNotIn("动态对象", rows)
        track["ChannelLayout"] = "Object Based"
        self.assertNotIn("高度声道", fields(stream_fields([dts], None, [track])["audio"]["0"]))

    def test_unverified_and_external_tracks_never_borrow_objects(self):
        internal = self.streams[-1]
        for track in (dict(internal, IsExternal=True), dict(internal, Index=6), dict(internal, Codec="flac"),
                      dict(internal, Index=None)):
            self.assertEqual(stream_fields([track], None, self.tracks)["audio"]["0"], [])
        self.assertEqual(stream_fields([internal], None, self.tracks * 2)["audio"]["0"], [])
        self.assertEqual(stream_fields([internal, internal], None, self.tracks)["audio"], {"0": [], "1": []})
        self.assertNotEqual(stream_key("a", [internal]), stream_key("a", [dict(internal, SampleRate=48000)]))
        version = next(_versions({"MediaStreams": [{"Type": "Video", "Profile": "/private/movie"}]},
                                 "/x/Test.4K.10bit.DV.mkv", "", False))
        self.assertEqual(version["stream_details"]["video"], [])
        self.assertNotIn("stream_probe", version)

    def test_same_language_tracks_and_joc_use_their_own_stream_order(self):
        stream = {"Type": "Audio", "Language": "eng", "Index": 3, "Codec": "eac3"}
        track = {"@type": "Audio", "StreamOrder": "3", "Format": "E-AC-3", "Format_AdditionalFeatures": "JOC",
                 "BitRate": "768000", "BitRate_Mode": "CBR", "NumberOfDynamicObjects": "15"}
        result = stream_fields([dict(stream, Index=1), stream], None, [track])
        self.assertEqual(result["audio"]["0"], [])
        self.assertEqual(fields(result["audio"]["1"])["动态对象"], ("15", "个"))
        self.assertEqual(fields(result["audio"]["1"])["扩展编码"], ("JOC", None))

    def test_small_tracks_keep_their_real_size_and_missing_aspects_stay_unknown(self):
        stream = {"Type": "Audio", "Index": 1, "Codec": "ac3"}
        track = {"@type": "Audio", "StreamOrder": "1", "Format": "AC-3", "StreamSize": "12000"}
        result = stream_fields([self.video, stream], 15000, [track])
        self.assertEqual(fields(result["audio"]["0"])["音轨大小"], ("11.7", "KiB"))
        self.assertNotIn("画幅", fields(result["video"]))

    @patch("web.backend.film_detail.probe_fields")
    @patch("web.backend.film_detail.MediaDb")
    @patch("web.backend.film_detail.MediaServer")
    def test_only_exact_episode_and_selected_file_are_probed(self, server, db, probe):
        media = server.return_value
        media.get_type.return_value.value = "Jellyfin"
        db.return_value.film_rows.return_value = [SimpleNamespace(ITEM_ID="series")]
        episode = {"Id": "ep", "IndexNumber": 7, "ParentIndexNumber": 2, "MediaSources": [
            {"Id": name, "Path": "/tv/" + name + ".mkv", "MediaStreams": self.streams}
            for name in ("small", "large")]}
        media.server.film_episodes.return_value = {"Items": [episode]}
        key = list(_versions(episode, "", "", False, probe={"item": "series"}))[1]["stream_probe"]["key"]
        probe.assert_not_called()
        inspect_streams("TV", "series", 2, key, ["Series"])
        probe.assert_called_once_with("TV", "/tv/large.mkv", self.streams, None, key)
        probe.reset_mock()
        self.streams.reverse()
        self.assertIsNone(inspect_streams("TV", "series", 2, key, ["Series"]))
        probe.assert_not_called()

    def test_cache_is_invalidated_by_replacement_and_errors_do_not_escape(self):
        key = stream_key("movie", self.streams)
        with (tempfile.TemporaryDirectory() as root, patch("app.stream_details.Config") as config,
              patch("app.stream_details.shutil.which", return_value="/bin/sh"),
              patch("app.subtitle_files.Config") as paths, patch("app.stream_details.subprocess.run") as run):
            config.return_value.get_config_path.return_value = root
            root = Path(root).resolve()
            paths.return_value.get_config.return_value = {"movie_path": [str(root)]}
            file = root / "test.mkv"
            file.write_bytes(b"file")
            run.return_value.stdout = json.dumps({"media": {"track": self.tracks}})
            self.assertIsNone(probe_fields("MOV", str(file), self.streams, 9, key))
            self.assertIsNone(probe_fields("MOV", "/another/private.mkv", self.streams, None, key))
            run.assert_not_called()
            result = probe_fields("MOV", str(file), self.streams, 4, key)
            self.assertEqual(fields(result["audio"]["1"])["动态对象"], ("13", "个"))
            self.assertEqual(probe_fields("MOV", str(file), self.streams, 4, key), result)
            run.assert_called_once()
            self.assertNotIn(b"secret", (root / "cache" / "streams.sqlite3").read_bytes())
            file.unlink()
            file.write_bytes(b"other")
            run.side_effect = subprocess.TimeoutExpired("mediainfo", 6)
            self.assertIsNone(probe_fields("MOV", str(file), self.streams, 5, key))
            self.assertEqual(run.call_count, 2)

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from app.library_specs import index_tracks, source_specs, video_specs
from web.backend.companion import shelf_spec
from web.backend.film_detail import _versions
from web.backend.film_search import add_library
from web.backend.library import shelf


class MediaStreamQualityTest(TestCase):
    def test_cropped_film_and_its_other_version_use_their_own_video_labels(self):
        movie = {"Id": "film", "Type": "Movie", "MediaSources": [
            {"Path": "/films/Film.720p.mp4", "MediaStreams": [
                {"Type": "Video", "Width": 1918, "Height": 796, "Codec": "hevc",
                 "DisplayTitle": "1080p HEVC SDR", "VideoRangeType": "SDR"},
                {"Type": "Audio", "Codec": "aac", "DisplayTitle": "English - AAC - 5.1 - Default"}]},
            {"Path": "/films/Film.1080p.mkv", "MediaStreams": [
                {"Type": "Video", "Width": 3836, "Height": 1600, "Codec": "hevc",
                 "DisplayTitle": "Movie.1080p - 4K - HEVC - HDR", "VideoRangeType": "HDR10"}]},
        ]}
        self.assertEqual(video_specs(movie)["resolution"], "1080p")
        versions = list(_versions(movie, "", "", False))
        self.assertEqual([v["resolution"] for v in versions], ["1080p", "4K"])
        self.assertEqual((versions[0]["codec"], versions[0]["range"], versions[0]["audio"]),
                         ("HEVC", "SDR", ["English - AAC - 5.1 - Default"]))
        rows = {"film": {"type": "Movie"}}
        index_tracks(rows, Mock(return_value={"Items": [movie], "TotalRecordCount": 1}), Mock())
        record = SimpleNamespace(ID=1, ITEM_ID="film", ITEM_TYPE="Movie", TITLE="A", ORGIN_TITLE="",
                                 YEAR="2004", PATH="/films/Film.720p.HDR.mkv", TMDBID="673",
                                 SHELF_SPECS=rows["film"]["shelf_specs"])
        choices = shelf([record], "Jellyfin", ["Movie"])["items"][0]["choices"]
        self.assertEqual([s["resolution"] for s in choices], ["1080p", "4K"])
        self.assertEqual(shelf_spec(record), {"resolution": "1080p", "effect": "SDR"})
        with patch("web.backend.film_search.MediaServer") as media, patch("web.backend.film_search.MediaDb") as db:
            media.return_value.get_type.return_value.value = "Jellyfin"
            db.return_value.search_candidates.return_value = [record]
            result = {"title": "A", "original_title": "", "year": "2004", "tmdbid": "673", "type": "MOV"}
            add_library([result])
        self.assertEqual(result["resolution"], "1080p")

    def test_server_classification_beats_dimensions_and_track_titles(self):
        for label, expected in [
            ("1080p - HEVC - SDR", "1080p"), ("1080i H264", "1080i"),
            ("Source.2160p - 720p - SDR", "720p"), ("2160p HEVC", "4K"),
            ("4320p HEVC", "8K"), ("8K - AV1", "8K"), ("480p H264", "480p"), ("404p MPEG4 SDR", "404p"),
        ]:
            with self.subTest(label=label):
                video = {"Type": "Video", "DisplayTitle": label, "Width": 1792, "Height": 1072}
                self.assertEqual(video_specs({"MediaStreams": [video]})["resolution"], expected)
        video = {"Type": "Video", "Width": 1280, "Height": 536, "Title": "Source.4K",
                 "DisplayTitle": "Source.4K - HEVC - SDR"}
        self.assertEqual(source_specs({}, [video], "Film.1080p.mkv")["resolution"], "720p")

    def test_dimension_and_filename_fallbacks_only_when_no_server_label(self):
        for w, h, label in [(1918, 796, "1080p"), (3832, 1600, "4K"), (1280, 536, "720p"),
                            (None, 1080, "1080p"), (None, None, "480p")]:
            with self.subTest(w=w, h=h):
                streams = [{"Type": "Video", "IsExternal": True, "DisplayTitle": "8K HEVC"},
                           {"Type": "Video", "Width": w, "Height": h, "DisplayTitle": "HEVC SDR"}]
                self.assertEqual(source_specs({}, streams, "/4K/film.480p.mkv")["resolution"], label)

    def test_server_audio_flags_and_codec_win_over_release_name(self):
        video = {"Type": "Video", "VideoRangeType": "SDR", "Title": "HDR10+ Dolby Vision"}
        for spatial, codec, tag, carrier in [
            ("DolbyAtmos", "eac3", "atmos", "ddp"), ("DolbyAtmos", "truehd", "atmos", "thd"),
            ("None", "ac3", "dd", "dd"),
            ("DTSX", "dts", "dtsx", ""), ("None", "aac", "", ""),
        ]:
            with self.subTest(spatial=spatial, codec=codec):
                audio = {"Type": "Audio", "Codec": codec, "AudioSpatialFormat": spatial,
                         "Title": "Release.TrueHD.Atmos", "DisplayTitle": "Release.TrueHD.Atmos - English - Default"}
                spec = source_specs({}, [video, audio], "Movie.4K.DV.TrueHD.Atmos.mkv")
                self.assertEqual((spec["effect"], spec["sound"], spec["carrier"]), ("sdr", tag, carrier))

    def test_encoded_audio_does_not_inherit_the_original_track_format(self):
        audio = {"Type": "Audio", "Codec": "opus", "Title": "DTS-HD Master Audio 5.1",
                 "DisplayTitle": "DTS-HD Master Audio 5.1 - English - OPUS - Default"}
        video = {"Type": "Video", "VideoRangeType": "DOVIInvalid", "VideoRange": "SDR"}
        spec = source_specs({}, [video, audio], "Movie.TrueHD.DV.mkv")
        self.assertEqual((spec["effect"], spec["sound"], spec["carrier"]), ("sdr", "", ""))
        version = next(_versions({"MediaStreams": [video, audio]}, "", "", False))
        self.assertEqual((version["range"], version["audio"]), ("SDR", [audio["DisplayTitle"]]))

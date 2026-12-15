"""Movie filenames as received by directory sync, before any library renaming."""
from typing import NamedTuple


class MovieFile(NamedTuple):
    filename: str
    name: str
    year: str | None
    tmdb_id: int
    part: str | None = None
    folder: str = ""


EARTHLINGS = "Earthlings.2005.iNTERNAL.DVDRip.XviD-EXViDiNT[rarbg]"
MOVIE_FILES = [
    MovieFile("[BBF] Hachiko Monogatari.mkv", "Hachiko Monogatari", None, 31743),
    MovieFile("exvid-earthlings-cd1.avi", "Earthlings", None, 30238, "cd1", EARTHLINGS + "/CD1"),
    MovieFile("exvid-earthlings-cd2.avi", "Earthlings", None, 30238, "cd2", EARTHLINGS + "/CD2"),
    MovieFile("The.Trial.of.the.Chicago.7.2020.2160p.NF.WEB-DL.DDP5.1.DV.HDR10.H.265-SMURF.mkv",
              "The Trial Of The Chicago 7", "2020", 556984),
    MovieFile("The Wolverine (2013) Extended  [2160p x265 10bit FS99 Joy].mkv",
              "The Wolverine", "2013", 76170),
    MovieFile("X-Men Origins- Wolverine (2009)  [2160p x265 10bit FS98 Joy].mkv",
              "X Men Origins Wolverine", "2009", 2080),
    MovieFile("La Migliore Offerta - The Best Offer (2013) 1080p ITA-ENG x264 bluray -Wind166.mkv",
              "La Migliore Offerta", "2013", 152742),
    MovieFile("fulcrum-sly.202.1080p.web.mkv", "Sly", None, 1146302,
              folder="Sly.2023.1080p.NF.WEB-DL.DDP5.1.H.264.HUN-FULCRUM"),
    MovieFile("Star Wars Episode V The Empire Strikes Back 1980 DV.mkv",
              "Star Wars Episode V The Empire Strikes Back", "1980", 1891),
    MovieFile("Star Wars Episode IV A New Hope 1977 DV.mkv",
              "Star Wars Episode IV A New Hope", "1977", 11),
    MovieFile("Leon The Professional 1994 International Cut.mkv", "Leon The Professional", "1994", 101),
]

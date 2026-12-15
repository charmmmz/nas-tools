"""Translate former page names into local, read-only Row 9 navigation."""

import re
from urllib.parse import parse_qsl, urlencode

from flask import redirect, request, url_for
from flask_login import login_required

from web.security import is_admin
from web.ui import unavailable

_SETTINGS = (
    "site", "sitelist", "statistics", "brushtask", "userdownloader", "torrent_remove",
    "tmdbcache", "basic", "customwords", "directorysync", "douban", "trakt", "mdblist",
    "downloader", "download_setting", "indexer", "library", "mediaserver", "notification",
    "subtitle", "users", "filterrule",
)
PAGES = {
    **{item: "/manage?item=" + item for item in _SETTINGS},
    "index": "",
    "for_you": "/discover",
    "search": "/resources",
    "movie_rss": "/subscriptions",
    "tv_rss": "/subscriptions",
    "rss_history": "/subscriptions?tab=history",
    "rss_calendar": "/following?calendar=1",
    "user_rss": "/subscriptions?tab=feeds",
    "rss_parser": "/subscriptions?tab=feeds",
    "resources": "/manage?item=sitelist",
    "recommend": "/discover",
    "ranking": "/discover?tab=ranking",
    "douban_movie": "/discover?tab=sources&source=douban&kind=MOV",
    "douban_tv": "/discover?tab=sources&source=douban&kind=TV",
    "tmdb_movie": "/discover?tab=sources&source=tmdb&kind=MOV",
    "tmdb_tv": "/discover?tab=sources&source=tmdb&kind=TV",
    "bangumi": "/discover?tab=sources&source=bangumi",
    "media_detail": "",
    "discovery_person": "/discover",
    "downloading": "/activity?tools=1&view=queue",
    "downloaded": "/activity?tools=1&view=history&history=submitted",
    "service": "/operations?tab=schedule",
    "history": "/files?tab=history",
    # An old transfer ID is not an activity ID. Never replay a file operation or ticket.
    "unidentification": "/activity?tab=issues",
    "mediafile": "/files",
    "library_subtitles": "/library",
    "viewing": "/profile",
}


def _destination(page, args):
    route = PAGES.get(page, "")
    if page == "search":
        key = args.get("search_id") or args.get("sid")
        if key and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", key):
            route += "/" + key
            pick = args.get("pick", "")
            if re.fullmatch(r"[1-9][0-9]{0,15}", pick):
                route += "?view=download&pick=" + pick
        elif re.fullmatch(r"[1-9][0-9]{0,5}", args.get("page", "")):
            route += "?page=" + args["page"]
    elif page == "media_detail":
        mid = args.get("id", "")
        if re.fullmatch(r"(DB:)?[1-9][0-9]{0,15}", mid):
            kind = "TV" if args.get("type") == "TV" else "MOV"
            # The client selects the first authorized page behind the detail panel.
            route = "/?" + urlencode({"film": mid, "kind": kind})
    elif page == "recommend":
        if args.get("type") == "SEARCH":
            keyword = args.get("keyword", "").strip()[:120]
            source = "douban" if args.get("source", "").lower() == "douban" else "tmdb"
            route = "/search?" + urlencode({"source": source, "q": keyword})
        elif args.get("type") == "TRAKT":
            route = "/discover?tab=sources&source=trakt&kind=" + (
                "TV" if args.get("subtype") == "show" else "MOV")
    elif page == "ranking" and args.get("tab") == "upnext":
        route = "/discover?tab=upcoming"
    return route


def login_target(args):
    """Support both encoded next values and old links like ?next=media_detail?type=TV&id=42."""
    raw = args.get("next", "").removeprefix("/")
    page, _, query = raw.partition("?")
    if page not in PAGES:
        return "ui/" if page in ("ui", "ui/") else ""
    params = dict(parse_qsl(query))
    fields = {
        "media_detail": ("id", "type"),
        "search": ("search_id", "sid", "pick", "page"),
        "recommend": ("type", "source", "keyword", "subtype"),
        "ranking": ("tab",),
    }.get(page, ())
    keep = {key: params.get(key, args.get(key)) for key in fields if key in params or key in args}
    return page + ("?" + urlencode(keep) if keep else "")


def _redirect(page, args, code=302):
    if page in {"users", "mediaserver", "basic", "trakt"} and not is_admin():
        return unavailable("仅管理员可访问此设置。", 403)
    route = _destination(page, args)
    return redirect(url_for("ui.index") + ("#" + route if route else ""), code=code)


def after_login(target):
    # Never pass a user-provided URL or arbitrary query string to redirect().
    page, _, query = target.removeprefix("/").partition("?")
    return _redirect(page, dict(parse_qsl(query))) if page in PAGES else redirect(url_for("ui.index"))


@login_required
def _bookmark(page):
    return _redirect(page, request.args, 303 if request.method == "POST" else 302)


def register(app):
    for name in PAGES:
        app.add_url_rule("/" + name, "bookmark", _bookmark, defaults={"page": name}, methods=["GET", "POST"])

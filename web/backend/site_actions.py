"""Resolve selected rows on the server. Never accept a download URL from the form."""

from datetime import date, timedelta
from sqlalchemy.orm import Session
from app.db.models import SITESTATISTICSHISTORY
from app.db.main_db import _Engine
from web.backend.management import ManagementError, Sites, Indexer, WebAction, _row, _clean
from web.backend.resource_actions import public_page
from web.backend.studio import revision
from web.security import account_key


def listing(site, page, q, selection=None):
    sites = {str(s.id): s.name for s in Indexer().get_builtin_indexers(check=False, public=False)}
    result = {"sites": [{"id": k, "name": name} for k, name in sites.items()], "rows": []}
    if not site and selection is None:
        return result
    if (
        site not in sites
        or type(page) != int
        or not 0 <= page <= 500
        or not isinstance(q, str)
        or len(q) > 120
    ):
        raise ManagementError("站点或查询无效")
    raw = Indexer().list_builtin_resources(index_id=site, page=page, keyword=q)
    if raw is None:
        raise ManagementError("站点未响应", 503)
    available = {}
    for item in raw:
        if not isinstance(item, dict) or not item.get("title"):
            continue
        link = item.get("page_url") or item.get("link")
        token = revision(
            [account_key(), site, page, q, item["title"], item.get("size"), item.get("enclosure")]
        )
        if token in available:
            continue
        available[token] = item
        result["rows"].append(
            _row(
                _clean(item["title"]),
                item.get("date_elapsed"),
                id=token,
                size=item.get("size"),
                seeds=item.get("seeders"),
                pageUrl=link if public_page(link) else "",
                downloadable=bool(item.get("enclosure")),
            )
        )
    if selection is None:
        return result
    if (
        not isinstance(selection, list)
        or not 1 <= len(selection) <= 20
        or any(
            not isinstance(k, str) or k not in available or not available[k].get("enclosure")
            for k in selection
        )
    ):
        raise ManagementError("所选资源已变更或不可下载，请刷新列表", 409)
    selected = list(dict.fromkeys(selection))
    failures = []
    for key in selected:
        item = available[key]
        payload = {
            k: item.get(k) for k in ("title", "description", "enclosure", "page_url", "size", "seeders")
        }
        payload.update(
            site=sites[site],
            uploadvolumefactor=item.get("uploadvolumefactor", 1),
            downloadvolumefactor=item.get("downloadvolumefactor", 1),
        )
        try:
            if WebAction().action("download_link", payload).get("code") == 0:
                continue
        except Exception:
            pass
        failures.append(_clean(item["title"])[:100])
    return {
        "message": f"已提交 {len(selected) - len(failures)} / {len(selected)} 项"
        + ("。未确认，请核对下载队列后再试 · " + "、".join(failures) if failures else "")
    }


def _delta(latest, previous, field):
    if not latest or not previous:
        return None
    try:
        diff = int(getattr(latest, field)) - int(getattr(previous, field))
        return diff if diff >= 0 else None
    except (ValueError, TypeError):
        return None


def _series(points, today):
    by_day = {point.DATE: point for point in points}
    result = []
    for n in range(30):
        day = today - timedelta(days=n)
        current = by_day.get(day.isoformat())
        before = by_day.get((day - timedelta(days=1)).isoformat())
        result.append({"date": day.isoformat(), "up": _delta(current, before, "UPLOAD"),
                       "down": _delta(current, before, "DOWNLOAD")})
    return result


def history():
    today = date.today()
    with Session(_Engine) as db:
        result = []
        for stats in Sites().get_site_user_statistics(encoding="DICT"):
            name = stats.get("site")
            points = (
                db.query(SITESTATISTICSHISTORY)
                .filter_by(SITE=name)
                .filter(SITESTATISTICSHISTORY.DATE <= today.isoformat())
                .order_by(SITESTATISTICSHISTORY.DATE.desc())
                .limit(31)
                .all()
            )
            series = _series(points, today)
            result.append(
                _row(
                    name,
                    stats.get("update_at"),
                    stats.get("ratio"),
                    up=stats.get("upload"),
                    down=stats.get("download"),
                    seeds=stats.get("seeding"),
                    series=series,
                    today=series[0] if series[0]["up"] is not None or series[0]["down"] is not None else None,
                )
            )
    return {"rows": result}

"""Correct a single identification cache entry. Only a verified TMDB result may replace a match."""

import re

from app.helper.meta_helper import lock
from app.media import Media
from app.utils.types import MediaType
from web.backend.management import ManagementError, _row, _text
from web.backend.studio import revision


def _results(helper, q):
    # Match the file keyword, exact TMDB ID or translated title.
    _, all_rows = helper.dump_meta_data("", 1, 2**31)
    word = q.strip().casefold()
    return [(key, row, name) for key, row, name in all_rows
            if word in str(key).casefold() or word in str(row.get("title") or "").casefold()
            or str(row.get("id")) == word]


def listing(helper, q, admin):
    rows = _results(helper, q)
    return {"count": len(rows), "rows": [
        _row(r.get("title") or name, r.get("media_type"), r.get("year"), tmdb=r.get("id"),
             original=name if admin else "", id=revision([key, r]) if admin else None)
        for key, r, name in rows[:100]
    ]}


def _resolve(helper, data):
    rows = _results(helper, str(data.get("q", ""))[:100])
    for key, row, _ in rows[:100]:
        if revision([key, row]) == data.get("id"):
            return key, row
    raise ManagementError("该记录已变更，请重新查询", 409)


def update(helper, data):
    action = data["action"]
    if action in ("match-preview", "match-apply"):
        _, current = _resolve(helper, data)
        number = _text(data, "tmdb", 10)
        if not re.fullmatch("[1-9][0-9]{0,9}", number):
            raise ManagementError("请填写有效的 TMDB 编号")
        media_type = next((t for t in (MediaType.MOVIE, MediaType.TV, MediaType.ANIME)
                           if t.value == current.get("media_type")), None)
        if not media_type:
            raise ManagementError("无法确认媒体类型，请删除此条后重新识别")
        kind = MediaType.TV if media_type == MediaType.ANIME else media_type
        info = Media().get_tmdb_info(mtype=kind, tmdbid=int(number))
        if not info or str(info.get("id")) != number or info.get("media_type") != kind:
            raise ManagementError("没有找到对应类型的 TMDB 条目，原缓存未改动", 404)
        title = info.get("title" if kind == MediaType.MOVIE else "name")
        if not title:
            raise ManagementError("返回的作品缺少标题，未更改匹配")
        date = info.get("release_date" if kind == MediaType.MOVIE else "first_air_date")
        candidate = {"id": int(number), "type": media_type, "title": title, "year": (date or "")[:4],
                     "poster_path": info.get("poster_path"), "backdrop_path": info.get("backdrop_path")}
        token = revision([data["id"], candidate])
        if action == "match-preview":
            return {"preview": token, "title": title, "year": candidate["year"], "tmdb": number,
                    "type": current["media_type"]}
        if token != data.get("preview"):
            raise ManagementError("识别信息已变化，请重新核对匹配", 409)
    with lock:
        # Recheck after the external lookup. Never overwrite a concurrently
        # changed result, or allow a client-supplied title to become a new match.
        key, _ = _resolve(helper, data)
        if action == "modify":
            helper.modify_meta_data(key, _text(data, "title", 200))
        elif action == "forget":
            helper.delete_meta_data(key)
        elif action == "match-apply":
            previous = helper.delete_meta_data(key)
            try:
                helper.update_meta_data({key: candidate})
                helper.save_meta_data(force=True)
            except Exception:
                helper.delete_meta_data(key)
                helper.update_meta_data({key: previous})
                raise ManagementError("缓存未能写入，已还原原匹配", 503)
            return {"message": "已修正这条匹配。已入库文件保持不变。"}
        else:
            raise ManagementError()
        helper.save_meta_data(force=True)
    return {"message": "已更新缓存记录"}

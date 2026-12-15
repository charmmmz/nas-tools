"""Scoped editors for records that are shared across accounts."""

import ast
import json
import os
import re
from pathlib import Path

from app.conf import ModuleConf
from app.db.models import (
    CONFIGSITE,
    CONFIGSYNCPATHS,
    CONFIGFILTERGROUP,
    CONFIGFILTERRULES,
    CUSTOMWORDS,
    DOWNLOADSETTING,
    MESSAGECLIENT,
    TORRENTREMOVETASK,
    SITEBRUSHDOWNLOADERS,
    SITEBRUSHTASK,
)
from app.downloader import Downloader
from app.utils.types import DownloaderType
from web.backend.management import ManagementError
from web.backend.studio import changes, field, payload

MODELS = {
    "directorysync": CONFIGSYNCPATHS,
    "customwords": CUSTOMWORDS,
    "site": CONFIGSITE,
    "filterrule": CONFIGFILTERRULES,
    "groups": CONFIGFILTERGROUP,
    "download_setting": DOWNLOADSETTING,
    "notification": MESSAGECLIENT,
    "torrent_remove": TORRENTREMOVETASK,
    "userdownloader": SITEBRUSHDOWNLOADERS,
    "brushtask": SITEBRUSHTASK,
}
NAMES = {
    "groups": "GROUP_NAME",
    "filterrule": "ROLE_NAME",
    "customwords": "REPLACED",
    "directorysync": "SOURCE",
}
RECORDS = {
    "directorysync": "监控目录",
    "customwords": "识别词",
    "site": "站点",
    "filterrule": "过滤规则",
    "groups": "规则组",
    "download_setting": "下载方案",
    "notification": "通知渠道",
    "torrent_remove": "删种任务",
    "userdownloader": "自定义下载器",
    "brushtask": "刷流任务",
}
JSON_FIELDS = {"CONFIG", "RSS_RULE", "REMOVE_RULE"}
CLIENTS = ModuleConf.MESSAGE_CONF["client"]


def number(k, label, default=0):
    return field(k, label, "int", default=default)


def toggle(k, label, default=False):
    return field(k, label, "switch", default=default)


def choice(k, label, options, default):
    return field(k, label, options=options, default=default)


def schema(db, section, kind):
    name = NAMES.get(section, "NAME")
    fields = [
        field(
            name,
            "来源目录" if section == "directorysync" else "查找" if section == "customwords" else "名称",
            "path" if section == "directorysync" else "text",
            required=True,
        )
    ]
    if section == "directorysync":
        fields.extend(
            [
                field("DEST", "目标目录 · 留空按片库配置", "path"),
                field("UNKNOWN", "未识别目录", "path"),
                choice("MODE", "整理方式", {k: v.value for k, v in ModuleConf.RMT_MODES.items()}, "link"),
                toggle("RENAME", "重命名", True),
                toggle("ENABLED", "启用监控"),
            ]
        )
    elif section == "site":
        fields.extend(
            [
                field("SIGNURL", "站点地址", "url", required=True),
                field("RSSURL", "RSS 地址", "secret"),
                field("COOKIE", "Cookie", "secret"),
                number("PRI", "优先级", 1),
                field(
                    "INCLUDE",
                    "站点用途",
                    "multi",
                    {"Q": "签到", "D": "订阅", "S": "刷流", "T": "统计"},
                    default=[],
                ),
            ]
        )
    elif section == "filterrule":
        groups = {str(g.ID): g.GROUP_NAME for g in db.query(CONFIGFILTERGROUP)}
        fields.extend(
            [
                choice("GROUP_ID", "规则组", groups, next(iter(groups), "")),
                number("PRIORITY", "优先级", 1),
                field("INCLUDE", "包含", "area"),
                field("EXCLUDE", "排除", "area"),
                field("SIZE_LIMIT", "体积条件 · GB"),
            ]
        )
    elif section == "customwords":
        fields.extend(
            [
                choice("TYPE", "处理方式", {"1": "忽略", "2": "替换"}, "2"),
                field("REPLACE", "替换为"),
                toggle("REGEX", "正则表达式"),
                toggle("ENABLED", "启用识别词", True),
            ]
        )
    elif section == "download_setting":
        fields.extend(
            [
                choice(
                    "DOWNLOADER", "下载器", {"": "默认", **{k.value: k.value for k in DownloaderType}}, ""
                ),
                field("CATEGORY", "分类"),
                field("TAGS", "标签"),
                choice(
                    "CONTENT_LAYOUT",
                    "内容布局",
                    {"0": "全局", "1": "原始", "2": "创建子目录", "3": "不建子目录"},
                    "0",
                ),
                number("DOWNLOAD_LIMIT", "下载限速 · KB/s"),
                number("UPLOAD_LIMIT", "上传限速 · KB/s"),
                field("RATIO_LIMIT", "分享率上限", "float", default=0),
                number("SEEDING_TIME_LIMIT", "做种时长上限 · 分钟"),
                toggle("IS_PAUSED", "添加后暂停"),
            ]
        )
    elif section == "userdownloader":
        fields.extend(
            [
                choice(
                    "TYPE",
                    "客户端",
                    {"qbittorrent": "qBittorrent", "transmission": "Transmission"},
                    "qbittorrent",
                ),
                field("HOST", "地址", "host", required=True),
                field("PORT", "端口", "port", default=8080),
                field("USERNAME", "用户名"),
                field("PASSWORD", "密码", "secret"),
                field("SAVE_DIR", "保存目录", "path", required=True),
            ]
        )
    elif section == "notification":
        config = CLIENTS[kind]["config"]
        for k, v in config.items():
            fields.append(
                field(
                    "CONFIG." + k,
                    v["title"],
                    "switch"
                    if v.get("type") == "switch"
                    else "secret"
                    if re.search("key|token|secret|url|server|proxy|hook|params|password", k, re.I)
                    else "text",
                    required=bool(v.get("required") and v.get("type") != "switch"),
                )
            )
        fields.extend(
            [
                field(
                    "SWITCHS",
                    "通知时机 · 留空为全部",
                    "multi",
                    {k: v["name"] for k, v in ModuleConf.MESSAGE_CONF["switch"].items()},
                    default=[],
                ),
                toggle("INTERACTIVE", "允许交互"),
                toggle("ENABLED", "启用通知"),
            ]
        )
    elif section == "torrent_remove":
        fields.extend(
            [
                choice("DOWNLOADER", "下载器", {"Qb": "qBittorrent", "Tr": "Transmission"}, "Qb"),
                number("INTERVAL", "运行间隔 · 分钟", 60),
                field("CONFIG.ratio", "最低分享率", "float", default=2),
                number("CONFIG.seeding_time", "最短做种时长 · 小时", 72),
                choice("ACTION", "命中后", {"1": "暂停任务", "2": "仅移除任务，保留文件"}, "1"),
                toggle("ONLYNASTOOL", "只处理 Row 9 添加的任务", True),
                toggle("ENABLED", "自动执行"),
            ]
        )
    elif section == "brushtask":
        sites = {str(x.ID): x.NAME for x in db.query(CONFIGSITE) if x.RSSURL}
        clients = {str(x.ID): x.NAME for x in db.query(SITEBRUSHDOWNLOADERS)}
        fields.extend(
            [
                field("SITE", "RSS 站点", options=sites, required=True),
                field("DOWNLOADER", "刷流下载器", options=clients, required=True),
                number("INTEVAL", "间隔 · 分钟", 60),
                choice("FREELEECH", "促销", {"FREE": "免费", "": "不限"}, "FREE"),
                field("RSS_RULE.window_start", "开始时间 · HH:MM"),
                field("RSS_RULE.window_end", "结束时间 · HH:MM"),
                field("RSS_RULE.include", "包含"),
                field("RSS_RULE.exclude", "排除"),
                number("RSS_RULE.dlcount", "同时下载上限", 2),
                number("SEED_SIZE", "做种体积上限 · GB", 20),
                field("REMOVE_RULE.ratio", "移除分享率", "float", default=2),
                number("REMOVE_RULE.time", "做种时长 · 小时", 72),
                toggle("STATE", "启用刷流"),
            ]
        )
    return fields


def unpack(row):
    if row is None:
        return {}
    values = {col.name: getattr(row, col.name) for col in row.__table__.columns}
    for k in JSON_FIELDS.intersection(values):
        raw = values[k] or "{}"
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = ast.literal_eval(raw)
        if not isinstance(raw, dict):
            raise ValueError()
        values[k] = raw
        for name, value in raw.items():
            values[k + "." + name] = value
    if isinstance(row, DOWNLOADSETTING):
        values["RATIO_LIMIT"] = (row.RATIO_LIMIT or 0) / 100
    if isinstance(row, SITEBRUSHTASK):
        for name in ("REMOVE_RULE.time", "REMOVE_RULE.ratio"):
            if values.get(name):
                values[name] = str(values[name]).split("#")[-1]
    if isinstance(row, MESSAGECLIENT):
        values["SWITCHS"] = json.loads(row.SWITCHS or "[]")
    if isinstance(row, CONFIGSITE):
        values["INCLUDE"] = list(row.INCLUDE or "")
    return values


def records(db, section):
    if section not in MODELS:
        return []
    cards = []
    kinds = list(CLIENTS) if section == "notification" else [""]
    for kind in kinds:
        fields = schema(db, section, kind)
        cards.append(
            dict(
                id="new:" + kind,
                title="新增" + (CLIENTS[kind]["name"] if kind else RECORDS[section]),
                create=True,
                **payload(fields, {}, [section, kind]),
            )
        )
    for row in db.query(MODELS[section]).order_by(MODELS[section].ID):
        kind = row.TYPE if section == "notification" else ""
        if kind not in kinds:
            continue
        try:
            values = unpack(row)
        except (TypeError, ValueError, SyntaxError):
            continue
        fields = schema(db, section, kind)
        if section == "customwords" and row.TYPE not in (1, 2):
            continue
        key = str(row.ID)
        cards.append(
            dict(
                id=key,
                title=str(values.get(NAMES.get(section, "NAME")) or key),
                remove=True,
                **payload(fields, values, [section, key]),
            )
        )
    return cards


def paths(db, values, row):
    src = Path(values["SOURCE"]).resolve()
    if not src.is_dir() or not os.access(src, os.R_OK | os.X_OK):
        raise ManagementError("来源目录无法访问")
    for key in ("DEST", "UNKNOWN"):
        if not values.get(key):
            continue
        target = Path(values[key]).resolve()
        if not target.is_dir() or not os.access(target, os.W_OK | os.X_OK):
            raise ManagementError("目标目录不存在或不可写")
        if target == src or src in target.parents:
            raise ManagementError("目标目录不可包含在来源目录中")
        if key == "DEST" and values.get("MODE") == "link" and src.stat().st_dev != target.stat().st_dev:
            raise ManagementError("跨盘无法硬链接，请改用复制")
    if values.get("ENABLED") and any(
        x is not row and Path(x.SOURCE).resolve() == src
        for x in db.query(CONFIGSYNCPATHS).filter_by(ENABLED=1)
    ):
        raise ManagementError("相同来源已启用监控")


def remove_record(db, section, row):
    if section == "groups" and (
        row.IS_DEFAULT == "Y" or db.query(CONFIGFILTERRULES).filter_by(GROUP_ID=row.ID).count()
    ):
        raise ManagementError("不能移除默认或仍有规则的组")
    if section in ("site", "userdownloader"):
        attr = SITEBRUSHTASK.SITE if section == "site" else SITEBRUSHTASK.DOWNLOADER
        if db.query(SITEBRUSHTASK).filter(attr == str(row.ID)).count():
            raise ManagementError("仍有刷流任务使用该设置")
    if section == "brushtask" and row.STATE == "Y":
        raise ManagementError("请先停用刷流任务")
    if section == "download_setting":
        from app.db.models import CONFIGUSERRSS, RSSMOVIES, RSSTVS

        for model in (CONFIGUSERRSS, RSSMOVIES, RSSTVS):
            if (
                hasattr(model, "DOWNLOAD_SETTING")
                and db.query(model).filter_by(DOWNLOAD_SETTING=row.ID).first()
            ):
                raise ManagementError("仍有订阅使用此下载方案")
    if section == "download_setting" and str(Downloader().get_default_download_setting()) == str(row.ID):
        raise ManagementError("请先改用其他默认方案")
    db.delete(row)
    return "已移除设置，文件保留"


def edit(db, section, card, body):
    model = MODELS[section]
    new = card.get("create", False)
    row = None if new else db.get(model, int(card["id"]))
    if body["action"] == "remove":
        return remove_record(db, section, row)
    current = unpack(row)
    patch = changes(card["fields"], body, new)
    if not patch and not (body["action"] == "preview" and section == "directorysync"):
        raise ManagementError("未选择修改项")
    vals = {**current, **patch}
    if section == "directorysync":
        paths(db, vals, row)
        src = Path(vals["SOURCE"])
        dest = Path(vals["DEST"]) if vals.get("DEST") else None
        token = payload(
            [], {}, [card["version"], patch, [(p.stat().st_dev, p.stat().st_ino) for p in (src, dest) if p]]
        )["version"]
        if body["action"] == "preview":
            from config import Config
            from web.backend.studio_samples import layout

            return {
                **layout(Config().get_config(), body, {}, vals),
                "preview": token,
                "message": "来源可读 · "
                + (
                    "按片库配置选择目标，整理前核对磁盘"
                    if not dest
                    else "目标可写 · "
                    + (
                        "同盘，可使用硬链接"
                        if src.stat().st_dev == dest.stat().st_dev
                        else "不同磁盘，需复制"
                    )
                ),
            }
        if body.get("preview") != token:
            raise ManagementError("请先核对路径", 409)
    if section == "site":
        if "SIGNURL" in patch and current.get("COOKIE") and "COOKIE" not in patch:
            raise ManagementError("更新站点地址时需重新填写 Cookie")
        if any(k in vals.get("INCLUDE", []) for k in ("D", "S")) and not vals.get("RSSURL"):
            raise ManagementError("请配置 RSS 地址")
        if patch.get("RSSURL") and not re.match(r"^https?://", patch["RSSURL"]):
            raise ManagementError("RSS 地址无效")
        if "INCLUDE" in patch:
            patch["INCLUDE"] = "".join(patch["INCLUDE"])
        if new:
            patch["NOTE"] = "{}"
    if (
        section == "userdownloader"
        and ("HOST" in patch or "PORT" in patch)
        and current.get("PASSWORD")
        and "PASSWORD" not in patch
    ):
        raise ManagementError("更换地址时请重新填写密码")
    if section in ("filterrule", "customwords", "brushtask"):
        for key in ("INCLUDE", "EXCLUDE", "RSS_RULE.include", "RSS_RULE.exclude", "REPLACED"):
            if key == "REPLACED" and not vals.get("REGEX"):
                continue
            if patch.get(key):
                try:
                    re.compile(patch[key])
                except (re.error, OverflowError):
                    raise ManagementError("请检查正则表达式")
        if section == "filterrule" and not vals.get("GROUP_ID"):
            raise ManagementError("请先新增规则组")
    if section == "download_setting" and "RATIO_LIMIT" in patch:
        patch["RATIO_LIMIT"] = round(patch["RATIO_LIMIT"] * 100)
    if section == "groups" and new:
        patch["IS_DEFAULT"] = "N"
    if section == "customwords" and new:
        patch.update(GROUP_ID=0, SEASON=0)
    if section == "notification":
        if not new and any(re.search(r"server|url|host|proxy", k, re.I) for k in patch):
            if any(f.get("configured") and f["key"] not in patch for f in card["fields"]):
                raise ManagementError("更换通知服务地址需重新填写凭据")
        if "SWITCHS" in patch:
            patch["SWITCHS"] = json.dumps(patch["SWITCHS"])
        if new:
            patch["TYPE"] = card["id"].split(":")[1]
    if section == "brushtask":
        if not vals.get("INTEVAL") or not vals.get("RSS_RULE.dlcount") or not vals.get("SEED_SIZE"):
            raise ManagementError("运行间隔、体积与下载上限必须大于零")
        if new:
            patch.update(
                TRANSFER="N",
                SENDMESSAGE="N",
                FORCEUPLOAD="N",
                DOWNLOAD_COUNT=0,
                REMOVE_COUNT=0,
                DOWNLOAD_SIZE=0,
                UPLOAD_SIZE=0,
            )
        if "STATE" in patch:
            patch["STATE"] = "Y" if patch["STATE"] else "N"
        if "FREELEECH" in patch:
            patch["RSS_RULE.free"] = patch["FREELEECH"]
        start, end = vals.get("RSS_RULE.window_start"), vals.get("RSS_RULE.window_end")
        if (start or end) and (
            start == end or not all(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", v or "") for v in (start, end))
        ):
            raise ManagementError("请同时填写不同的开始与结束时间，如 23:00 至 07:00")
        for k in ("REMOVE_RULE.time", "REMOVE_RULE.ratio"):
            if k in patch:
                patch[k] = "gt#" + str(patch[k]) if patch[k] else ""
    if section == "torrent_remove":
        if not new and patch == {"ENABLED": False}:
            row.ENABLED = 0
            return "已停用自动删种"
        if int(vals["ACTION"]) not in (1, 2):
            raise ManagementError("原任务包含文件删除，请先明确改为保留文件")
        if not vals["INTERVAL"] or not (vals.get("CONFIG.ratio") or vals.get("CONFIG.seeding_time")):
            raise ManagementError("运行间隔和至少一个筛选条件必须大于零")
        if new:
            patch["SAMEDATA"] = 0
            current["CONFIG"] = dict(tags=[], qb_state=[], qb_category=[], tr_state=[], size=[], upload_avs=0)
    for k in JSON_FIELDS:
        nested = {x.split(".", 1)[1]: patch.pop(x) for x in list(patch) if x.startswith(k + ".")}
        if nested:
            value = {**(current.get(k) or {}), **nested}
            patch[k] = (
                json.dumps(value)
                if k == "CONFIG"
                else repr({x: str(v) if isinstance(v, (int, float)) else v for x, v in value.items()})
            )
    if section == "brushtask" and (vals.get("STATE") in ("Y", True) or body["action"] == "preview"):
        from app.brushtask import BrushTask
        from app.sites import Sites

        site = Sites().get_sites(siteid=vals["SITE"])
        if not site or not site.get("rssurl") or not site.get("brush_enable"):
            raise ManagementError("请先配置站点 RSS、Cookie 并启用刷流")
        rule = ast.literal_eval(patch["RSS_RULE"]) if "RSS_RULE" in patch else current["RSS_RULE"]
        try:
            hits = BrushTask().preview_candidates(rule, site)
        except Exception:
            raise ManagementError("无法核对 RSS 候选，请检查订阅源")
        token = payload([], {}, [card["version"], patch, sorted(hits)])["version"]
        if body["action"] == "preview":
            return {"preview": token, "hits": [str(h)[:180] for h in hits[:40]], "count": len(hits)}
        if body.get("preview") != token:
            raise ManagementError("候选已变化，请重新预览", 409)
    if section == "torrent_remove" and (vals.get("ENABLED") or body["action"] == "preview"):
        config = json.loads(patch.get("CONFIG") or row.CONFIG)
        config.update(onlynastool=vals.get("ONLYNASTOOL"), samedata=vals.get("SAMEDATA", 0))
        client = ModuleConf.TORRENTREMOVER_DICT[vals["DOWNLOADER"]]["downloader_type"]
        try:
            matches = Downloader().get_remove_torrents(downloader=client, config=config, preview=True)
        except Exception:
            raise ManagementError("无法核对下载器，请检查连接", 503)
        token = payload([], {}, [card["version"], patch, sorted(str(x["id"]) for x in matches)])["version"]
        if body["action"] == "preview":
            return {
                "preview": token,
                "hits": [str(x.get("name") or "")[:180] for x in matches[:40]],
                "count": len(matches),
            }
        if body.get("preview") != token:
            raise ManagementError("命中范围发生变化，请重新预览", 409)
    if new:
        row = model()
        db.add(row)
    for k, v in patch.items():
        setattr(row, k, v)
    return "设置已保存"


def reload_service(section):
    from app.brushtask import BrushTask
    from app.filter import Filter
    from app.helper import WordsHelper
    from app.message import Message
    from app.sites import Sites
    from app.sync import Sync, restart_monitor
    from app.torrentremover import TorrentRemover

    if section == "directorysync":
        Sync().init_config()
        restart_monitor()
    if section in ("download_setting", "torrent_remove", "userdownloader"):
        Downloader().init_config()
    if section in ("site", "brushtask", "userdownloader"):
        Sites().init_config()
        BrushTask().init_config()
    if section in ("filterrule", "groups"):
        Filter().init_config()
    if section == "customwords":
        WordsHelper().init_config()
    if section == "notification":
        Message().init_config()
    if section == "torrent_remove":
        TorrentRemover().init_config()


def import_rules(db, body):
    import base64
    from web.backend.studio import revision

    raw = body.get("raw")
    if not isinstance(raw, str) or len(raw) > 128000:
        raise ManagementError("请粘贴规则组导出码或 JSON")
    try:
        group = json.loads(
            raw if raw.lstrip().startswith("{") else base64.b64decode(raw.strip(), validate=True).decode()
        )
        name = group["name"].strip()
        rows = group["rules"]
        if not name or len(name) > 120 or not isinstance(rows, list) or not 1 <= len(rows) <= 100:
            raise ValueError()
        parsed = []
        for item in rows:
            if not isinstance(item, dict) or set(item) - {
                "name",
                "include",
                "exclude",
                "size",
                "pri",
                "free",
            }:
                raise ValueError()
            pri = int(item.get("pri") or 1)
            values = [str(item.get(k) or "") for k in ("name", "include", "exclude", "size", "free")]
            if not values[0] or not 0 <= pri <= 99999 or any(len(v) > 4096 for v in values):
                raise ValueError()
            for pattern in values[1:3]:
                re.compile(pattern)
            parsed.append([pri, *values])
    except (TypeError, AttributeError, KeyError, ValueError, OverflowError, re.error):
        raise ManagementError("请检查规则组名称、格式与正则表达式")
    if db.query(CONFIGFILTERGROUP).filter_by(GROUP_NAME=name).first():
        raise ManagementError("已有同名组，请修改名称")
    token = revision([name, parsed])
    if body["action"] == "import-preview":
        return dict(message=name, count=len(parsed), hits=[r[1] for r in parsed], preview=token)
    if body.get("preview") != token:
        raise ManagementError("规则已变化，请重新预览")
    row = CONFIGFILTERGROUP(GROUP_NAME=name, IS_DEFAULT="N")
    db.add(row)
    db.flush()
    for pri, title, inc, exc, size, free in parsed:
        db.add(
            CONFIGFILTERRULES(
                GROUP_ID=str(row.ID),
                ROLE_NAME=title,
                PRIORITY=str(pri),
                INCLUDE=inc,
                EXCLUDE=exc,
                SIZE_LIMIT=size,
                NOTE=free,
            )
        )
    return {"message": "已导入规则组 · " + name}

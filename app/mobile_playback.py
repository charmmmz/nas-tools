# -*- coding: utf-8 -*-

from app.mobile_push import now_text


TICKS_PER_SECOND = 10000000


def ticks_to_seconds(value):
    try:
        return int((int(value or 0)) / TICKS_PER_SECOND)
    except (TypeError, ValueError):
        return 0


def normalize_emby_session(session, image_resolver=None):
    session = session or {}
    item = session.get("NowPlayingItem") or {}
    play_state = session.get("PlayState") or {}
    position_seconds = ticks_to_seconds(play_state.get("PositionTicks"))
    duration_seconds = ticks_to_seconds(item.get("RunTimeTicks"))
    progress = 0
    if duration_seconds:
        progress = round(position_seconds * 100 / duration_seconds, 1)
    item_id = item.get("Id") or ""
    subtitle = item.get("SeriesName") or item.get("Album") or ""
    if item.get("SeasonName") or item.get("IndexNumber"):
        episode = item.get("IndexNumber")
        subtitle = "%s%s" % (item.get("SeasonName") or "", "E%s" % episode if episode else "")
    return {
        "server": "emby",
        "session_id": session.get("Id") or "",
        "user": session.get("UserName") or "",
        "device": session.get("DeviceName") or "",
        "client": session.get("Client") or "",
        "title": item.get("Name") or "",
        "subtitle": subtitle,
        "state": "paused" if play_state.get("IsPaused") else "playing",
        "position_seconds": position_seconds,
        "duration_seconds": duration_seconds,
        "progress": progress,
        "image": image_resolver(item_id) if image_resolver and item_id else "",
        "updated_at": now_text()
    }


def build_mobile_playback(media_server=None, *, user_id=None):
    if not user_id:
        return {"code": 0, "result": []}
    if media_server is None:
        from app.mediaserver import MediaServer
        media_server = MediaServer()
    try:
        server_type = media_server.get_type()
        if hasattr(server_type, "value"):
            server_type = server_type.value
        if str(server_type).lower() != "emby":
            return {"code": 0, "result": []}
        sessions = media_server.get_playing_sessions() or []
        return {
            "code": 0,
            "result": [
                normalize_emby_session(
                    session,
                    image_resolver=lambda item_id: media_server.get_image_by_id(item_id, "Primary") or ""
                )
                for session in sessions
                if session and session.get("UserId") == user_id and session.get("NowPlayingItem")
            ]
        }
    except Exception:
        return {"code": 0, "result": []}

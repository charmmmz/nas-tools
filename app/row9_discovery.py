"""Opt-in, link-local Row 9 announcements. Discovery never grants access."""
import atexit
import ipaddress
import logging
import re
import secrets
import threading
from pathlib import Path
from urllib.parse import urlsplit

SERVICE = "_row9._tcp.local."
DEFAULT_NAME = "Row 9"
log = logging.getLogger(__name__)


def server_name(value):
    if not isinstance(value, str):
        raise ValueError("服务器名称格式无效")
    value = value.strip() or DEFAULT_NAME
    if len(value.encode()) > 63 or any(ord(c) < 32 or c in ".\\/" for c in value):
        raise ValueError("服务器名称不能包含点、斜杠或换行，最多 63 字节")
    return value


def advertised_url(value):
    """Only explicit, credential-free HTTPS base URLs fit in one DNS-SD TXT field."""
    if not isinstance(value, str):
        return ""
    value = value.strip().rstrip("/")
    if (not value or len(value.encode()) > 240 or any(c.isspace() or ord(c) < 32 for c in value)
            or any(c in value for c in "\\?#") or not value.isascii()):
        return ""
    try:
        parts = urlsplit(value)
        if (parts.scheme != "https" or not parts.hostname or parts.username is not None
                or parts.port == 0 or parts.netloc.endswith(":") or "%" in parts.netloc):
            return ""
        if ":" in parts.hostname:
            ipaddress.IPv6Address(parts.hostname)
        elif not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                     for label in parts.hostname.rstrip(".").split(".")):
            return ""
        if (any(s in (".", "..") for s in parts.path.split("/"))
                or not re.fullmatch(r"[/a-zA-Z0-9_.~+-]*", parts.path)):
            return ""
        return parts.geturl()
    except ValueError:
        return ""


def settings(app):
    return {"name": app.get("server_name") or DEFAULT_NAME, "domain": app.get("domain") or "",
            "enabled": app.get("lan_discovery") is True}


def validate_settings(data, app):
    if not isinstance(data.get("enabled"), bool) or not isinstance(data.get("domain"), str):
        raise ValueError("请检查服务器设置")
    value = data["domain"].strip()
    # Older installations may have an HTTP address used by notifications. Do not
    # rewrite it or advertise it as a preferred remote login address.
    if value and value != app.get("domain"):
        value = advertised_url(value)
        if not value:
            raise ValueError("请填写有效的 HTTPS 外网地址，不含账号、密码、查询参数或片段")
    return {"server_name": server_name(data.get("name")), "domain": value, "lan_discovery": data["enabled"]}


def local_addresses(bind):
    from ifaddr import get_adapters
    addresses = set()
    for adapter in get_adapters():
        for address in adapter.ips:
            if not address.is_IPv4:
                continue
            ip = ipaddress.IPv4Address(address.ip)
            if not ip.is_private or ip.is_loopback or ip.is_unspecified or ip.is_link_local:
                continue
            if bind in ("::", "0.0.0.0", "") or str(ip) == bind:
                addresses.add(str(ip))
    return sorted(addresses)


def instance_id():
    # Keep the .local hostname usable after DHCP renewals and container rebuilds.
    # This identifier is public. Never derive it from credentials or machine IDs.
    from config import Config
    path = Path(Config().get_config_path()) / "row9-discovery.id"
    try:
        with path.open("x", encoding="ascii") as file:
            identity = secrets.token_hex(8)
            file.write(identity)
    except FileExistsError:
        identity = path.read_text(encoding="ascii").strip()
        if not re.fullmatch("[0-9a-f]{16}", identity):
            raise ValueError("Invalid Row 9 discovery identifier")
    return identity


def service_info(name, addresses, port, tls, domain):
    from zeroconf import ServiceInfo
    identity = instance_id()
    host = f"row9-{identity}.local"
    properties = {"id": identity, "host": host, "port": str(port), "scheme": "https" if tls else "http"}
    preferred = advertised_url(domain)
    if preferred:
        properties["url"] = preferred
    return ServiceInfo(SERVICE, f"{server_name(name)}.{SERVICE}", parsed_addresses=addresses,
                       port=port, properties=properties, server=host + ".")


class Publisher:
    def __init__(self):
        self._lock = threading.Lock()
        self._zeroconf = None
        self._info = None
        self._listener = None
        self._published = None

    @property
    def identity(self):
        info = self._info
        return info.properties[b"id"].decode() if info else None

    def start(self, listener, app):
        self._listener = (listener["host"], listener["port"], bool(listener.get("ssl_context")))
        self.refresh(app)

    def refresh(self, app):
        with self._lock:
            if not self._listener:
                return
            if app.get("lan_discovery") is not True:
                self._close()
                return
            try:
                from zeroconf import IPVersion, Zeroconf
                bind, port, tls = self._listener
                addresses = local_addresses(bind)
                if not addresses:
                    self._close()
                    log.warning("Row 9 未找到可发布的局域网 IPv4 地址")
                    return
                options = (app.get("server_name") or DEFAULT_NAME, addresses, port, tls, app.get("domain"))
                if self._published == options:
                    return
                self._close()
                info = service_info(*options)
                self._zeroconf = Zeroconf(interfaces=addresses, ip_version=IPVersion.V4Only)
                self._zeroconf.register_service(info, allow_name_change=True)
                self._info = info
                self._published = options
            except Exception as error:
                self._close()
                log.warning("Row 9 局域网发现启动失败 (%s)，仍可手动连接", type(error).__name__)

    def _close(self):
        zc, info = self._zeroconf, self._info
        self._info = self._zeroconf = self._published = None
        if zc:
            try:
                if info:
                    zc.unregister_service(info)
            except Exception as error:
                log.warning("Row 9 广播注销失败 (%s)", type(error).__name__)
            try:
                zc.close()
            except Exception as error:
                log.warning("Row 9 广播关闭失败 (%s)", type(error).__name__)

    def stop(self):
        with self._lock:
            self._close()
            self._listener = None


publisher = Publisher()
atexit.register(publisher.stop)

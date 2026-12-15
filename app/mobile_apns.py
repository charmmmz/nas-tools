# -*- coding: utf-8 -*-

import time
from dataclasses import dataclass

from app.mobile_push import DEFAULT_MOBILE_PUSH_CONFIG


SANDBOX_URL = "https://api.sandbox.push.apple.com"
PRODUCTION_URL = "https://api.push.apple.com"
PERMANENT_TOKEN_ERRORS = {"BadDeviceToken", "DeviceTokenNotForTopic", "Unregistered"}


@dataclass
class APNsResponse:
    status_code: int
    reason: str = ""

    @property
    def ok(self):
        return 200 <= int(self.status_code) < 300

    @property
    def permanent_token_error(self):
        return int(self.status_code) in [400, 410] and self.reason in PERMANENT_TOKEN_ERRORS


class APNsClient:
    def __init__(self, config, http_client=None, jwt_factory=None):
        self.config = config or {}
        self.http_client = http_client
        self.jwt_factory = jwt_factory
        self.bundle_id = self.config.get("bundle_id") or DEFAULT_MOBILE_PUSH_CONFIG["bundle_id"]
        self.environment = self.config.get("environment") or "development"
        self.base_url = PRODUCTION_URL if self.environment == "production" else SANDBOX_URL

    def build_headers(self, push_type):
        topic = self.bundle_id
        if push_type == "liveactivity":
            topic = "%s.push-type.liveactivity" % self.bundle_id
        return {
            "authorization": "bearer %s" % self._jwt(),
            "apns-push-type": push_type,
            "apns-topic": topic,
            "content-type": "application/json"
        }

    def send_alert(self, device_token, payload):
        return self._send(token=device_token, payload=payload, push_type="alert")

    def send_live_activity(self, activity_token, payload):
        return self._send(token=activity_token, payload=payload, push_type="liveactivity")

    def _send(self, token, payload, push_type):
        if not token:
            return APNsResponse(status_code=400, reason="BadDeviceToken")
        client = self.http_client or self._build_http_client()
        response = client.post(
            "%s/3/device/%s" % (self.base_url, token),
            headers=self.build_headers(push_type),
            json=payload
        )
        reason = ""
        try:
            body = response.json()
            reason = body.get("reason") or ""
        except Exception:
            reason = ""
        return APNsResponse(status_code=response.status_code, reason=reason)

    def _jwt(self):
        if self.jwt_factory:
            return self.jwt_factory()
        return self._build_jwt()

    def _build_jwt(self):
        import jwt

        team_id = self.config.get("team_id")
        key_id = self.config.get("key_id")
        private_key = self.config.get("private_key")
        if not team_id or not key_id or not private_key:
            return ""
        return jwt.encode(
            {
                "iss": team_id,
                "iat": int(time.time())
            },
            private_key,
            algorithm="ES256",
            headers={"kid": key_id}
        )

    @staticmethod
    def _build_http_client():
        import httpx

        return httpx.Client(http2=True, timeout=10)

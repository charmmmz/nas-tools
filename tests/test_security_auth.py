# -*- coding: utf-8 -*-

from unittest import TestCase
from unittest.mock import patch

from flask import Flask

from web.security import login_required


class FakeConfig:
    def __init__(self, api_key="api-key"):
        self.api_key = api_key

    def get_config(self, section):
        if section == "security":
            return {"api_key": self.api_key}
        return {}


class SecurityAuthTest(TestCase):
    def setUp(self):
        self.app = Flask(__name__)

    def test_login_required_accepts_configured_api_key(self):
        protected = login_required(lambda: {"code": 0})

        with patch("web.security.Config", return_value=FakeConfig()):
            with self.app.test_request_context(headers={"Authorization": "api-key"}):
                response = protected()

        self.assertEqual(response, {"code": 0})

    def test_login_required_accepts_bearer_api_key(self):
        protected = login_required(lambda: {"code": 0})

        with patch("web.security.Config", return_value=FakeConfig()):
            with self.app.test_request_context(headers={"Authorization": "Bearer api-key"}):
                response = protected()

        self.assertEqual(response, {"code": 0})

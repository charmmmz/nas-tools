import unittest
from unittest.mock import patch

from web.action import WebAction


class FakeConfig:
    def __init__(self):
        self.config = {}
        self.saved_config = None

    def get_config(self, key=None):
        if key is None:
            return self.config
        return self.config.get(key)

    def save_config(self, config):
        self.saved_config = config
        self.config = config


class FakeSubtitle:
    init_calls = 0

    def init_config(self):
        self.__class__.init_calls += 1


class WebActionConfigTest(unittest.TestCase):

    def test_update_subtitle_config_reloads_subtitle_singleton(self):
        fake_config = FakeConfig()
        FakeSubtitle.init_calls = 0
        action = object.__new__(WebAction)

        with patch("web.action.Config", return_value=fake_config), \
                patch("web.action.Subtitle", return_value=FakeSubtitle()):
            result = action._WebAction__update_config({
                "subtitle.server": "assrt",
                "subtitle.assrt.token": "token-123",
            })

        self.assertEqual(result["code"], 0)
        self.assertEqual(fake_config.saved_config["subtitle"]["server"], "assrt")
        self.assertEqual(fake_config.saved_config["subtitle"]["assrt"]["token"], "token-123")
        self.assertEqual(FakeSubtitle.init_calls, 1)


if __name__ == "__main__":
    unittest.main()

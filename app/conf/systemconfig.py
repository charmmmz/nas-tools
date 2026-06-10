import json

from app.helper import DictHelper
from app.mobile_push import DEFAULT_MOBILE_PUSH_CONFIG, resolve_mobile_push_config
from app.utils.commons import singleton


@singleton
class SystemConfig:

    # 系统设置
    systemconfig = {
        # 默认下载设置
        "DefaultDownloadSetting": None,
        # CookieCloud的设置
        "CookieCloud": {},
        # 自动获取Cookie的用户信息
        "CookieUserInfo": {},
        # 用户自定义CSS/JavsScript
        "CustomScript": {},
        # 播放限速设置
        "SpeedLimit": {},
        # iOS推送与Live Activity设置
        "MobilePush": DEFAULT_MOBILE_PUSH_CONFIG
    }

    def __init__(self):
        self.init_config()

    def init_config(self, key=None):
        """
        缓存系统设置
        """
        def __set_value(_key, _value):
            if isinstance(_value, dict) \
                    or isinstance(_value, list):
                dict_value = DictHelper().get("SystemConfig", _key)
                if dict_value:
                    self.systemconfig[_key] = json.loads(dict_value)
                else:
                    self.systemconfig[_key] = {}
            else:
                self.systemconfig[_key] = DictHelper().get("SystemConfig", _key)

        if key:
            __set_value(key, self.systemconfig.get(key))
        else:
            for key, value in self.systemconfig.items():
                __set_value(key, value)

    def set_system_config(self, key, value):
        """
        设置系统设置
        """
        if isinstance(value, dict) \
                or isinstance(value, list):
            if value:
                value = json.dumps(value)
            else:
                value = None
        DictHelper().set("SystemConfig", key, value)
        self.init_config(key)

    def get_system_config(self, key=None):
        """
        获取系统设置
        """
        if not key:
            config = dict(self.systemconfig)
            config["MobilePush"] = resolve_mobile_push_config(config.get("MobilePush"))
            return config
        if key == "MobilePush":
            return resolve_mobile_push_config(self.systemconfig.get(key))
        return self.systemconfig.get(key)

    def get_raw_system_config(self, key):
        """
        获取未应用环境变量覆盖的系统设置。
        """
        return self.systemconfig.get(key)

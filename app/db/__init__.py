import os
import log
from config import Config
from .main_db import MainDb
from .main_db import DbPersist
from .media_db import MediaDb
from alembic.config import Config as AlembicConfig
from alembic.command import upgrade as alembic_upgrade
from app.download_media_identity import ensure_download_media_identity_schema
from app.mobile_notification_schema import ensure_mobile_notification_schema
from app.search_result_scope import ensure_search_result_scope_schema
from app.subscription_filter_schema import ensure_subscription_filter_schema


def init_db():
    """
    初始化数据库
    """
    log.console('开始初始化数据库...')
    MediaDb().init_db()
    MainDb().init_db()
    log.console('数据库初始化完成')


def init_data():
    """
    初始化数据
    """
    log.console('开始初始化数据...')
    MainDb().init_data()
    log.console('数据初始化完成')


def update_db():
    """
    更新数据库
    """
    db_location = os.path.join(Config().get_config_path(), 'user.db')
    script_location = os.path.join(Config().get_root_path(), 'db_scripts')
    log.console('开始更新数据库...')
    try:
        alembic_cfg = AlembicConfig()
        alembic_cfg.set_main_option('script_location', script_location)
        alembic_cfg.set_main_option('sqlalchemy.url', f"sqlite:///{db_location}")
        alembic_upgrade(alembic_cfg, 'head')
    except Exception as e:
        print(str(e))
    try:
        ensure_search_result_scope_schema(db_location)
    except Exception as e:
        print(str(e))
    try:
        ensure_download_media_identity_schema(db_location)
    except Exception as e:
        print(str(e))
    try:
        ensure_mobile_notification_schema(db_location)
    except Exception as e:
        print(str(e))
    try:
        ensure_subscription_filter_schema(db_location)
    except Exception as e:
        print(str(e))
    log.console('数据库更新完成')

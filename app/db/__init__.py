import os
import sqlite3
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


def ensure_account_schema(db_location):
    """Keep legacy searches unowned. Give each existing login a stable identity once."""
    with sqlite3.connect(db_location) as conn:
        conn.execute('BEGIN IMMEDIATE')
        columns = {row[1] for row in conn.execute('PRAGMA table_info(CONFIG_USERS)')}
        if 'ACCOUNT_KEY' not in columns:
            conn.execute('ALTER TABLE CONFIG_USERS ADD COLUMN ACCOUNT_KEY TEXT')
        conn.execute("UPDATE CONFIG_USERS SET ACCOUNT_KEY=lower(hex(randomblob(16))) "
                     "WHERE ACCOUNT_KEY IS NULL OR ACCOUNT_KEY=''")
        conn.execute('CREATE UNIQUE INDEX IF NOT EXISTS ix_account_key ON CONFIG_USERS(ACCOUNT_KEY)')
        for table in ("RSS_MOVIES", "RSS_TVS"):
            columns = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
            if columns and "ACTIVITY_OWNER" not in columns:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN ACTIVITY_OWNER TEXT")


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
    # A missing ownership column must not silently downgrade to unscoped reads.
    ensure_account_schema(db_location)
    ensure_search_result_scope_schema(db_location)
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

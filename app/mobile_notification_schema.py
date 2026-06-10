# -*- coding: utf-8 -*-

import sqlite3


def ensure_mobile_notification_schema(db_location):
    """
    Create mobile notification de-dup tables for existing SQLite databases.
    """
    if not db_location:
        return
    conn = sqlite3.connect(db_location)
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS MOBILE_NOTIFICATION_EVENT (
                ID INTEGER NOT NULL,
                EVENT_TYPE TEXT,
                EVENT_KEY TEXT,
                TITLE TEXT,
                CREATE_TIME TEXT,
                NOTE TEXT,
                PRIMARY KEY (ID)
            )
        """)
        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS UN_INDX_MOBILE_NOTIFICATION_EVENT_KEY
            ON MOBILE_NOTIFICATION_EVENT (EVENT_TYPE, EVENT_KEY)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS INDX_MOBILE_NOTIFICATION_EVENT_TIME
            ON MOBILE_NOTIFICATION_EVENT (CREATE_TIME)
        """)
        conn.commit()
    finally:
        conn.close()

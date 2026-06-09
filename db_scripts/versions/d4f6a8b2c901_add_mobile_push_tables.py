"""add mobile push tables

Revision ID: d4f6a8b2c901
Revises: c8d4e6f7a901
Create Date: 2026-06-10 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'd4f6a8b2c901'
down_revision = 'c8d4e6f7a901'
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "MOBILE_DEVICE" not in tables:
        op.create_table(
            "MOBILE_DEVICE",
            sa.Column("ID", sa.Integer, primary_key=True),
            sa.Column("DEVICE_ID", sa.Text, nullable=True),
            sa.Column("USER_NAME", sa.Text, nullable=True),
            sa.Column("DEVICE_TOKEN", sa.Text, nullable=True),
            sa.Column("BUNDLE_ID", sa.Text, nullable=True),
            sa.Column("ENVIRONMENT", sa.Text, nullable=True),
            sa.Column("APP_VERSION", sa.Text, nullable=True),
            sa.Column("ENABLED", sa.Integer, nullable=True),
            sa.Column("UPDATE_TIME", sa.Text, nullable=True),
            sa.Column("NOTE", sa.Text, nullable=True),
        )
        op.create_index("UN_INDX_MOBILE_DEVICE_ID", "MOBILE_DEVICE", ["DEVICE_ID"], unique=True)

    if "MOBILE_LIVE_ACTIVITY" not in tables:
        op.create_table(
            "MOBILE_LIVE_ACTIVITY",
            sa.Column("ID", sa.Integer, primary_key=True),
            sa.Column("DEVICE_ID", sa.Text, nullable=True),
            sa.Column("ACTIVITY_ID", sa.Text, nullable=True),
            sa.Column("DOWNLOAD_ID", sa.Text, nullable=True),
            sa.Column("PUSH_TOKEN", sa.Text, nullable=True),
            sa.Column("ENVIRONMENT", sa.Text, nullable=True),
            sa.Column("TITLE", sa.Text, nullable=True),
            sa.Column("STATE", sa.Text, nullable=True),
            sa.Column("PROGRESS", sa.Float, nullable=True),
            sa.Column("SPEED", sa.Text, nullable=True),
            sa.Column("LAST_PAYLOAD", sa.Text, nullable=True),
            sa.Column("LAST_PUSH_TIME", sa.Text, nullable=True),
            sa.Column("ENDED", sa.Integer, nullable=True),
            sa.Column("END_REASON", sa.Text, nullable=True),
            sa.Column("UPDATE_TIME", sa.Text, nullable=True),
            sa.Column("NOTE", sa.Text, nullable=True),
        )
        op.create_index("UN_INDX_MOBILE_LIVE_ACTIVITY_DA", "MOBILE_LIVE_ACTIVITY",
                        ["DEVICE_ID", "ACTIVITY_ID"], unique=True)
        op.create_index("INDX_MOBILE_LIVE_ACTIVITY_DOWNLOAD", "MOBILE_LIVE_ACTIVITY", ["DOWNLOAD_ID"])
        op.create_index("INDX_MOBILE_LIVE_ACTIVITY_ENDED", "MOBILE_LIVE_ACTIVITY", ["ENDED"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "MOBILE_LIVE_ACTIVITY" in tables:
        indexes = {index["name"] for index in inspector.get_indexes("MOBILE_LIVE_ACTIVITY")}
        for index_name in [
            "UN_INDX_MOBILE_LIVE_ACTIVITY_DA",
            "INDX_MOBILE_LIVE_ACTIVITY_DOWNLOAD",
            "INDX_MOBILE_LIVE_ACTIVITY_ENDED"
        ]:
            if index_name in indexes:
                op.drop_index(index_name, table_name="MOBILE_LIVE_ACTIVITY")
        op.drop_table("MOBILE_LIVE_ACTIVITY")

    if "MOBILE_DEVICE" in tables:
        indexes = {index["name"] for index in inspector.get_indexes("MOBILE_DEVICE")}
        if "UN_INDX_MOBILE_DEVICE_ID" in indexes:
            op.drop_index("UN_INDX_MOBILE_DEVICE_ID", table_name="MOBILE_DEVICE")
        op.drop_table("MOBILE_DEVICE")

"""add search result search id

Revision ID: 9f1b8c2d4e6a
Revises: 720a6289a697
Create Date: 2026-06-09 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = '9f1b8c2d4e6a'
down_revision = '720a6289a697'
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "SEARCH_RESULT_INFO" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("SEARCH_RESULT_INFO")}
    indexes = {index["name"] for index in inspector.get_indexes("SEARCH_RESULT_INFO")}

    if "SEARCH_ID" not in columns:
        with op.batch_alter_table("SEARCH_RESULT_INFO") as batch_op:
            batch_op.add_column(sa.Column('SEARCH_ID', sa.Text, nullable=True))

    if "SEARCH_TIME" not in columns:
        with op.batch_alter_table("SEARCH_RESULT_INFO") as batch_op:
            batch_op.add_column(sa.Column('SEARCH_TIME', sa.Text, nullable=True))

    if 'ix_SEARCH_RESULT_INFO_SEARCH_ID' not in indexes:
        with op.batch_alter_table("SEARCH_RESULT_INFO") as batch_op:
            batch_op.create_index('ix_SEARCH_RESULT_INFO_SEARCH_ID', ['SEARCH_ID'])

    if 'ix_SEARCH_RESULT_INFO_SEARCH_TIME' not in indexes:
        with op.batch_alter_table("SEARCH_RESULT_INFO") as batch_op:
            batch_op.create_index('ix_SEARCH_RESULT_INFO_SEARCH_TIME', ['SEARCH_TIME'])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "SEARCH_RESULT_INFO" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("SEARCH_RESULT_INFO")}
    indexes = {index["name"] for index in inspector.get_indexes("SEARCH_RESULT_INFO")}

    if 'ix_SEARCH_RESULT_INFO_SEARCH_ID' in indexes:
        with op.batch_alter_table("SEARCH_RESULT_INFO") as batch_op:
            batch_op.drop_index('ix_SEARCH_RESULT_INFO_SEARCH_ID')

    if 'ix_SEARCH_RESULT_INFO_SEARCH_TIME' in indexes:
        with op.batch_alter_table("SEARCH_RESULT_INFO") as batch_op:
            batch_op.drop_index('ix_SEARCH_RESULT_INFO_SEARCH_TIME')

    if "SEARCH_ID" in columns:
        with op.batch_alter_table("SEARCH_RESULT_INFO") as batch_op:
            batch_op.drop_column('SEARCH_ID')

    if "SEARCH_TIME" in columns:
        with op.batch_alter_table("SEARCH_RESULT_INFO") as batch_op:
            batch_op.drop_column('SEARCH_TIME')

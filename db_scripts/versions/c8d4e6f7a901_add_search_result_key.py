"""add search result key

Revision ID: c8d4e6f7a901
Revises: 9f1b8c2d4e6a
Create Date: 2026-06-09 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'c8d4e6f7a901'
down_revision = '9f1b8c2d4e6a'
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "SEARCH_RESULT_INFO" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("SEARCH_RESULT_INFO")}
    indexes = {index["name"] for index in inspector.get_indexes("SEARCH_RESULT_INFO")}

    if "SEARCH_KEY" not in columns:
        with op.batch_alter_table("SEARCH_RESULT_INFO") as batch_op:
            batch_op.add_column(sa.Column('SEARCH_KEY', sa.Text, nullable=True))

    if "SEARCH_META" not in columns:
        with op.batch_alter_table("SEARCH_RESULT_INFO") as batch_op:
            batch_op.add_column(sa.Column('SEARCH_META', sa.Text, nullable=True))

    if 'ix_SEARCH_RESULT_INFO_SEARCH_KEY' not in indexes:
        with op.batch_alter_table("SEARCH_RESULT_INFO") as batch_op:
            batch_op.create_index('ix_SEARCH_RESULT_INFO_SEARCH_KEY', ['SEARCH_KEY'])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "SEARCH_RESULT_INFO" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("SEARCH_RESULT_INFO")}
    indexes = {index["name"] for index in inspector.get_indexes("SEARCH_RESULT_INFO")}

    if 'ix_SEARCH_RESULT_INFO_SEARCH_KEY' in indexes:
        with op.batch_alter_table("SEARCH_RESULT_INFO") as batch_op:
            batch_op.drop_index('ix_SEARCH_RESULT_INFO_SEARCH_KEY')

    if "SEARCH_META" in columns:
        with op.batch_alter_table("SEARCH_RESULT_INFO") as batch_op:
            batch_op.drop_column('SEARCH_META')

    if "SEARCH_KEY" in columns:
        with op.batch_alter_table("SEARCH_RESULT_INFO") as batch_op:
            batch_op.drop_column('SEARCH_KEY')

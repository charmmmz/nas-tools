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
    try:
        with op.batch_alter_table("SEARCH_RESULT_INFO") as batch_op:
            batch_op.add_column(sa.Column('SEARCH_ID', sa.Text, nullable=True))
            batch_op.create_index('ix_SEARCH_RESULT_INFO_SEARCH_ID', ['SEARCH_ID'])
    except Exception as e:
        print(str(e))


def downgrade() -> None:
    try:
        with op.batch_alter_table("SEARCH_RESULT_INFO") as batch_op:
            batch_op.drop_index('ix_SEARCH_RESULT_INFO_SEARCH_ID')
            batch_op.drop_column('SEARCH_ID')
    except Exception as e:
        print(str(e))

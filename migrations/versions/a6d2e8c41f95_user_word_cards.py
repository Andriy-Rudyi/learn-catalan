"""user_word: Leitner box and next review time, for the cards

Words already in someone's list start in box 0 with no review time: they
are all due at the first session (a session takes 20 at a time).

Revision ID: a6d2e8c41f95
Revises: c9e4b7a2d316
Create Date: 2026-12-21 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a6d2e8c41f95'
down_revision = 'c9e4b7a2d316'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user_word', schema=None) as batch_op:
        batch_op.add_column(sa.Column('box', sa.Integer(), nullable=False, server_default='0'))
        batch_op.add_column(sa.Column('due_at', sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column('last_reviewed', sa.DateTime(), nullable=True))


def downgrade():
    with op.batch_alter_table('user_word', schema=None) as batch_op:
        batch_op.drop_column('last_reviewed')
        batch_op.drop_column('due_at')
        batch_op.drop_column('box')

"""user.google_id: log in with Google

The Google account's subject id ("sub", a string up to 255 characters), set
when an account logs in with Google or connects it on the account page; one
account per Google account.

Revision ID: 413e94a8c30c
Revises: 08bcbfc30527
Create Date: 2026-12-23 01:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '413e94a8c30c'
down_revision = '08bcbfc30527'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.add_column(sa.Column('google_id', sa.String(length=255), nullable=True))
        batch_op.create_index(batch_op.f('ix_user_google_id'), ['google_id'], unique=True)


def downgrade():
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_user_google_id'))
        batch_op.drop_column('google_id')

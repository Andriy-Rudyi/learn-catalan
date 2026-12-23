"""user.email_confirmed_at, user.email_pending: email confirmation

A new account opens once its email is confirmed by a link in a letter; an
address typed on the account page waits in email_pending until its link is
opened. The accounts already there keep logging in: their address was
accepted as typed, marked by the date 1970-01-01 (models.EMAIL_ACCEPTED).
Accounts made with Telegram (no email yet) stay unconfirmed.

Revision ID: 14866240b56f
Revises: 413e94a8c30c
Create Date: 2026-12-23 13:00:00.000000

"""
from datetime import datetime

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '14866240b56f'
down_revision = '413e94a8c30c'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.add_column(sa.Column('email_confirmed_at', sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column('email_pending', sa.String(length=120), nullable=True))
    user = sa.table('user', sa.column('email', sa.String), sa.column('email_confirmed_at', sa.DateTime))
    op.execute(user.update()
               .where(sa.not_(user.c.email.like('%@telegram.invalid')))
               .values(email_confirmed_at=datetime(1970, 1, 1)))


def downgrade():
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.drop_column('email_pending')
        batch_op.drop_column('email_confirmed_at')

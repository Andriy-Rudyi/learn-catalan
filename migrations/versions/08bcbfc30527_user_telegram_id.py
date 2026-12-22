"""user.telegram_id: log in with Telegram

The Telegram user's id (up to 52 bits), set when an account logs in with
Telegram or connects it on the account page; one account per Telegram user.

Revision ID: 08bcbfc30527
Revises: b3f7a1d5c829
Create Date: 2026-12-22 17:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '08bcbfc30527'
down_revision = 'b3f7a1d5c829'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.add_column(sa.Column('telegram_id', sa.BigInteger(), nullable=True))
        batch_op.create_index(batch_op.f('ix_user_telegram_id'), ['telegram_id'], unique=True)


def downgrade():
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_user_telegram_id'))
        batch_op.drop_column('telegram_id')

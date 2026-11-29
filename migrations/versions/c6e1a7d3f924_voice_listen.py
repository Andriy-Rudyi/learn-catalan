"""voice_listen: how much each audiobook voice is listened to

Revision ID: c6e1a7d3f924
Revises: a9d4e6f2b815
Create Date: 2026-11-29 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c6e1a7d3f924'
down_revision = 'a9d4e6f2b815'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'voice_listen',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('lang', sa.String(length=10), nullable=False),
        sa.Column('slug', sa.String(length=80), nullable=False),
        sa.Column('voice', sa.String(length=40), nullable=False),
        sa.Column('count', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('lang', 'slug', 'voice', name='uq_voice_listen'),
    )
    with op.batch_alter_table('voice_listen', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_voice_listen_lang'), ['lang'], unique=False)


def downgrade():
    with op.batch_alter_table('voice_listen', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_voice_listen_lang'))
    op.drop_table('voice_listen')

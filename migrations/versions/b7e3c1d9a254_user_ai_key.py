"""Users' own API keys for AI providers (encrypted)

Revision ID: b7e3c1d9a254
Revises: a4d8e2f61c93
Create Date: 2026-12-04 14:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b7e3c1d9a254'
down_revision = 'a4d8e2f61c93'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'user_ai_key',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('provider', sa.String(length=20), nullable=False),
        sa.Column('model', sa.String(length=100), nullable=False),
        sa.Column('sealed_key', sa.Text(), nullable=False),
        sa.Column('key_end', sa.String(length=4), nullable=False),
        sa.Column('date_added', sa.DateTime(), nullable=False),
        sa.Column('last_used', sa.DateTime(), nullable=True),
        sa.Column('last_error', sa.String(length=10), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'provider', name='uq_user_ai_key_provider'),
    )
    op.create_index('ix_user_ai_key_user_id', 'user_ai_key', ['user_id'])


def downgrade():
    op.drop_index('ix_user_ai_key_user_id', table_name='user_ai_key')
    op.drop_table('user_ai_key')

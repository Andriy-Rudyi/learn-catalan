"""feature_flag: only the editor's overrides (key, enabled, who, when)

The table made by 65650e026dab kept a default, an "environment" and a
description for each switch; the defaults are the settings in config.py and
each site has its own database, so they are dropped. Its rows were test
switches of the test site only: they are not kept.

Revision ID: c9e4b7a2d316
Revises: 65650e026dab
Create Date: 2026-12-10 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c9e4b7a2d316'
down_revision = '65650e026dab'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('feature_flag', schema=None) as batch_op:
        batch_op.drop_index('ix_feature_flag_key')
    op.drop_table('feature_flag')
    op.create_table(
        'feature_flag',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('key', sa.String(length=50), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False),
        sa.Column('date_updated', sa.DateTime(), nullable=False),
        sa.Column('updated_by_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['updated_by_id'], ['user.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('key', name='uq_feature_flag_key'),
    )


def downgrade():
    op.drop_table('feature_flag')
    op.create_table(
        'feature_flag',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('key', sa.String(length=50), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('default_value', sa.Boolean(), nullable=False),
        sa.Column('value', sa.Boolean(), nullable=True),
        sa.Column('environment', sa.String(length=20), nullable=False),
        sa.Column('date_created', sa.DateTime(), nullable=False),
        sa.Column('date_updated', sa.DateTime(), nullable=False),
        sa.Column('updated_by_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['updated_by_id'], ['user.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('feature_flag', schema=None) as batch_op:
        batch_op.create_index('ix_feature_flag_key', ['key'], unique=True)

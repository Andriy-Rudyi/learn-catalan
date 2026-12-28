"""site_suggestion: books, videos and lessons people propose

Revision ID: c2f8a5d1e937
Revises: d8f3b6c1e274
Create Date: 2026-12-28 13:40:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c2f8a5d1e937'
down_revision = 'd8f3b6c1e274'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'site_suggestion',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('kind', sa.String(length=10), nullable=False),
        sa.Column('lang', sa.String(length=5), nullable=True),
        sa.Column('title', sa.String(length=500), nullable=False),
        sa.Column('link', sa.String(length=500), nullable=True),
        sa.Column('page', sa.String(length=300), nullable=True),
        sa.Column('details', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=10), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_site_suggestion_user_id', 'site_suggestion', ['user_id'])
    op.create_index('ix_site_suggestion_status', 'site_suggestion', ['status'])


def downgrade():
    op.drop_index('ix_site_suggestion_status', table_name='site_suggestion')
    op.drop_index('ix_site_suggestion_user_id', table_name='site_suggestion')
    op.drop_table('site_suggestion')

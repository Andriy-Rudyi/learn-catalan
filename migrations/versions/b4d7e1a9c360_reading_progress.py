"""reading_progress: how far a reader has got in each chapter of a book

Revision ID: b4d7e1a9c360
Revises: c9a3f6b1d852
Create Date: 2027-01-01 19:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b4d7e1a9c360'
down_revision = 'c9a3f6b1d852'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'reading_progress',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('lang', sa.String(length=5), nullable=False),
        sa.Column('work', sa.String(length=80), nullable=False),
        sa.Column('part', sa.Integer(), nullable=False),
        sa.Column('word', sa.Integer(), nullable=False),
        sa.Column('words', sa.Integer(), nullable=False),
        sa.Column('finished', sa.Boolean(), nullable=False),
        sa.Column('date_updated', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'lang', 'work', 'part', name='uq_reading_progress_part'),
    )


def downgrade():
    op.drop_table('reading_progress')

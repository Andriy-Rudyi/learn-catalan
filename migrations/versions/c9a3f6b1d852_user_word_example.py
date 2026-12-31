"""user_word: the sentence of the text a word was added from

Revision ID: c9a3f6b1d852
Revises: b7d4e8f2a915
Create Date: 2026-12-31 21:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c9a3f6b1d852'
down_revision = 'b7d4e8f2a915'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('user_word', sa.Column('example', sa.String(length=500), nullable=True))


def downgrade():
    op.drop_column('user_word', 'example')

"""word_suggestion.status: what the editors decided about a word

Revision ID: a8e3d6b1c492
Revises: f3b8d1c6a927
Create Date: 2027-01-02 15:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a8e3d6b1c492'
down_revision = 'f3b8d1c6a927'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('word_suggestion') as batch:
        batch.add_column(sa.Column('status', sa.String(length=10), nullable=False, server_default='open'))
        batch.create_index('ix_word_suggestion_status', ['status'])


def downgrade():
    with op.batch_alter_table('word_suggestion') as batch:
        batch.drop_index('ix_word_suggestion_status')
        batch.drop_column('status')

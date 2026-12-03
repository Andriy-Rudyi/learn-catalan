"""user_note.source and words_json (notes read from photos); word_suggestion

Revision ID: f2a7c9d4e018
Revises: e8c4a2f7b153
Create Date: 2026-12-04 00:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f2a7c9d4e018'
down_revision = 'e8c4a2f7b153'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user_note', schema=None) as batch_op:
        batch_op.add_column(sa.Column('source', sa.String(length=10), nullable=True))
        batch_op.add_column(sa.Column('words_json', sa.Text(), nullable=True))
    op.create_table(
        'word_suggestion',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('lang', sa.String(length=5), nullable=False),
        sa.Column('term', sa.String(length=100), nullable=False),
        sa.Column('translation', sa.String(length=255), nullable=True),
        sa.Column('count', sa.Integer(), nullable=False),
        sa.Column('first_seen', sa.DateTime(), nullable=False),
        sa.Column('last_seen', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('lang', 'term', name='uq_word_suggestion'),
    )


def downgrade():
    op.drop_table('word_suggestion')
    with op.batch_alter_table('user_note', schema=None) as batch_op:
        batch_op.drop_column('words_json')
        batch_op.drop_column('source')

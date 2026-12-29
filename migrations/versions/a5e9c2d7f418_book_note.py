"""book_note: a reader's notes to a book, written beside its text

Revision ID: a5e9c2d7f418
Revises: c2f8a5d1e937
Create Date: 2026-12-29 20:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a5e9c2d7f418'
down_revision = 'c2f8a5d1e937'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'book_note',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('lang', sa.String(length=5), nullable=False),
        sa.Column('work', sa.String(length=80), nullable=False),
        sa.Column('part', sa.Integer(), nullable=False),
        sa.Column('first_word', sa.Integer(), nullable=True),
        sa.Column('last_word', sa.Integer(), nullable=True),
        sa.Column('quote', sa.Text(), nullable=True),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('date_created', sa.DateTime(), nullable=False),
        sa.Column('date_updated', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('book_note', schema=None) as batch_op:
        batch_op.create_index('ix_book_note_user_work', ['user_id', 'lang', 'work'], unique=False)


def downgrade():
    with op.batch_alter_table('book_note', schema=None) as batch_op:
        batch_op.drop_index('ix_book_note_user_work')
    op.drop_table('book_note')

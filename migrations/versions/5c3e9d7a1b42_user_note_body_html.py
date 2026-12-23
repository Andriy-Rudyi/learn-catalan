"""user_note.body_html: notes with tables, colours and highlights

The note as cleaned HTML (flaskblog/notes/rich.py); ``body`` keeps its
plain text for the search. The notes already there stay plain text.

Revision ID: 5c3e9d7a1b42
Revises: 14866240b56f
Create Date: 2026-12-23 21:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '5c3e9d7a1b42'
down_revision = '14866240b56f'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user_note', schema=None) as batch_op:
        batch_op.add_column(sa.Column('body_html', sa.Text(), nullable=True))


def downgrade():
    with op.batch_alter_table('user_note', schema=None) as batch_op:
        batch_op.drop_column('body_html')

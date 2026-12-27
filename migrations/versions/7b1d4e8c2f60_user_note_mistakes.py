"""user_note.mistakes_json: corrections suggested for a note from a photo

What the model that read the photo takes for mistakes. The text of the note
keeps them: the person accepts or dismisses each (flaskblog/notes).

Revision ID: 7b1d4e8c2f60
Revises: 5c3e9d7a1b42
Create Date: 2026-12-27 01:10:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '7b1d4e8c2f60'
down_revision = '5c3e9d7a1b42'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user_note', schema=None) as batch_op:
        batch_op.add_column(sa.Column('mistakes_json', sa.Text(), nullable=True))


def downgrade():
    with op.batch_alter_table('user_note', schema=None) as batch_op:
        batch_op.drop_column('mistakes_json')

"""user_word: room for a whole sentence added from a text

Revision ID: b7d4e8f2a915
Revises: a5e9c2d7f418
Create Date: 2026-12-31 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b7d4e8f2a915'
down_revision = 'a5e9c2d7f418'
branch_labels = None
depends_on = None


def upgrade():
    # SQLite does not enforce the lengths, and changing them would rebuild the table.
    if op.get_bind().dialect.name == 'sqlite':
        return
    op.alter_column('user_word', 'term', existing_type=sa.String(length=100), type_=sa.String(length=300),
                    existing_nullable=True)
    op.alter_column('user_word', 'translation', existing_type=sa.String(length=255), type_=sa.String(length=600),
                    existing_nullable=True)


def downgrade():
    if op.get_bind().dialect.name == 'sqlite':
        return
    op.alter_column('user_word', 'translation', existing_type=sa.String(length=600), type_=sa.String(length=255),
                    existing_nullable=True, postgresql_using='substr(translation, 1, 255)')
    op.alter_column('user_word', 'term', existing_type=sa.String(length=300), type_=sa.String(length=100),
                    existing_nullable=True, postgresql_using='substr(term, 1, 100)')

"""user_word: words of the language sections (lang, part_of_speech)

Revision ID: d3b9f1e6a472
Revises: c6e1a7d3f924
Create Date: 2026-12-03 16:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd3b9f1e6a472'
down_revision = 'c6e1a7d3f924'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user_word', schema=None) as batch_op:
        batch_op.add_column(sa.Column('lang', sa.String(length=5), nullable=True))
        batch_op.add_column(sa.Column('part_of_speech', sa.String(length=20), nullable=True))
        batch_op.create_index(batch_op.f('ix_user_word_lang'), ['lang'], unique=False)
    op.create_index('uq_user_section_word', 'user_word', ['user_id', 'lang', 'term', 'part_of_speech'],
                    unique=True, postgresql_where=sa.text('lang IS NOT NULL'),
                    sqlite_where=sa.text('lang IS NOT NULL'))


def downgrade():
    op.drop_index('uq_user_section_word', table_name='user_word')
    with op.batch_alter_table('user_word', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_user_word_lang'))
        batch_op.drop_column('part_of_speech')
        batch_op.drop_column('lang')

"""Trigram indexes for the dictionary search (PostgreSQL only)

The search looks for the text anywhere in a word, its translations and its
example (ILIKE '%text%'): without these indexes each search reads the whole
tables. pg_trgm is a trusted extension (Neon has it; the owner of a database
may create it).

Revision ID: a4d8e2f61c93
Revises: f2a7c9d4e018
Create Date: 2026-12-04 11:00:00.000000

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = 'a4d8e2f61c93'
down_revision = 'f2a7c9d4e018'
branch_labels = None
depends_on = None

INDEXES = (
    ('ix_word_term_trgm', 'word', 'term'),
    ('ix_word_example_ca_trgm', 'word', 'example_ca'),
    ('ix_word_translation_translation_trgm', 'word_translation', 'translation'),
)


def upgrade():
    if op.get_bind().dialect.name != 'postgresql':
        return
    op.execute('CREATE EXTENSION IF NOT EXISTS pg_trgm')
    for name, table, column in INDEXES:
        op.execute('CREATE INDEX IF NOT EXISTS {} ON {} USING gin ({} gin_trgm_ops)'.format(name, table, column))


def downgrade():
    if op.get_bind().dialect.name != 'postgresql':
        return
    for name, _table, _column in INDEXES:
        op.execute('DROP INDEX IF EXISTS {}'.format(name))

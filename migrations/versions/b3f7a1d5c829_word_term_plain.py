"""word.term_plain: the term without accents, for the search

"cafe" finds "cafè". Filled here for the words already there; the model
keeps it in step afterwards (flaskblog/vocabulary/plain.py: the same rule,
copied so that this migration does not change with the code). On
PostgreSQL a trigram index serves the search for the text anywhere in it.

Revision ID: b3f7a1d5c829
Revises: a6d2e8c41f95
Create Date: 2026-12-21 18:00:00.000000

"""
import unicodedata

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b3f7a1d5c829'
down_revision = 'a6d2e8c41f95'
branch_labels = None
depends_on = None

BATCH = 1000


def plain(text):
    out = []
    for char in unicodedata.normalize('NFD', (text or '').lower()):
        if unicodedata.combining(char) and out and out[-1].isascii():
            continue
        out.append(char)
    text = unicodedata.normalize('NFC', ''.join(out))
    return text.replace('ŀ', 'l').replace('l.l', 'll').replace('·', '')


def upgrade():
    with op.batch_alter_table('word', schema=None) as batch_op:
        batch_op.add_column(sa.Column('term_plain', sa.String(length=100), nullable=True))
        batch_op.create_index(batch_op.f('ix_word_term_plain'), ['term_plain'], unique=False)

    bind = op.get_bind()
    rows = bind.execute(sa.text('SELECT id, term FROM word')).fetchall()
    for start in range(0, len(rows), BATCH):
        batch = rows[start:start + BATCH]
        if bind.dialect.name == 'postgresql':
            # One statement a batch: row by row would take minutes against a
            # database across the network.
            values = ', '.join('(:id{0}, :plain{0})'.format(n) for n in range(len(batch)))
            params = {}
            for n, (word_id, term) in enumerate(batch):
                params['id{}'.format(n)] = word_id
                params['plain{}'.format(n)] = plain(term)
            bind.execute(sa.text('UPDATE word SET term_plain = v.plain FROM (VALUES {}) AS v(id, plain) '
                                 'WHERE word.id = v.id'.format(values)), params)
        else:
            bind.execute(sa.text('UPDATE word SET term_plain = :plain WHERE id = :id'),
                         [{'id': word_id, 'plain': plain(term)} for word_id, term in batch])

    if bind.dialect.name == 'postgresql':
        op.execute('CREATE EXTENSION IF NOT EXISTS pg_trgm')
        op.execute('CREATE INDEX IF NOT EXISTS ix_word_term_plain_trgm ON word USING gin (term_plain gin_trgm_ops)')


def downgrade():
    if op.get_bind().dialect.name == 'postgresql':
        op.execute('DROP INDEX IF EXISTS ix_word_term_plain_trgm')
    with op.batch_alter_table('word', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_word_term_plain'))
        batch_op.drop_column('term_plain')

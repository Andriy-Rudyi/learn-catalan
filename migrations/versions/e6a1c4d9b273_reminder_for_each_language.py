"""reading_reminder: one for all languages, or one for each

Revision ID: e6a1c4d9b273
Revises: d2f8b5c7e146
Create Date: 2027-01-01 22:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e6a1c4d9b273'
down_revision = 'd2f8b5c7e146'
branch_labels = None
depends_on = None

# What PostgreSQL called the constraint; SQLite gave it no name.
_NAMES = {'uq': '%(table_name)s_%(column_0_name)s_key'}


def upgrade():
    with op.batch_alter_table('reading_reminder', schema=None, naming_convention=_NAMES) as batch_op:
        batch_op.add_column(sa.Column('study_lang', sa.String(length=5), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('paused', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column('sent_at', sa.DateTime(), nullable=True))
        batch_op.drop_constraint('reading_reminder_user_id_key', type_='unique')
        batch_op.create_unique_constraint('uq_reading_reminder_study', ['user_id', 'study_lang'])


def downgrade():
    op.execute("DELETE FROM reading_reminder WHERE study_lang <> ''")
    with op.batch_alter_table('reading_reminder', schema=None) as batch_op:
        batch_op.drop_constraint('uq_reading_reminder_study', type_='unique')
        batch_op.create_unique_constraint('reading_reminder_user_id_key', ['user_id'])
        batch_op.drop_column('sent_at')
        batch_op.drop_column('paused')
        batch_op.drop_column('study_lang')

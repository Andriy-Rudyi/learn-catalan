"""reading_message: what two readers of a book write under its chapters

Revision ID: f3b8d1c6a927
Revises: c7e2f9a4d851
Create Date: 2027-01-02 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f3b8d1c6a927'
down_revision = 'c7e2f9a4d851'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'reading_message',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('partner_id', sa.Integer(), nullable=False),
        sa.Column('lang', sa.String(length=5), nullable=False),
        sa.Column('work', sa.String(length=80), nullable=False),
        sa.Column('part', sa.Integer(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('date_created', sa.DateTime(), nullable=False),
        sa.Column('read_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], name='fk_reading_message_user', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['partner_id'], ['user.id'], name='fk_reading_message_partner', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_reading_message_user_id', 'reading_message', ['user_id'])
    op.create_index('ix_reading_message_partner_id', 'reading_message', ['partner_id'])


def downgrade():
    op.drop_table('reading_message')

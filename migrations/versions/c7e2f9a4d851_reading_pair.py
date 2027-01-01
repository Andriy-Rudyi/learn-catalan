"""reading_pair: two people who read a book together

Revision ID: c7e2f9a4d851
Revises: e6a1c4d9b273
Create Date: 2027-01-01 23:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c7e2f9a4d851'
down_revision = 'e6a1c4d9b273'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'reading_pair',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('partner_id', sa.Integer(), nullable=True),
        sa.Column('lang', sa.String(length=5), nullable=False),
        sa.Column('work', sa.String(length=80), nullable=False),
        sa.Column('token', sa.String(length=43), nullable=True),
        sa.Column('date_created', sa.DateTime(), nullable=False),
        sa.Column('date_joined', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], name='fk_reading_pair_user', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['partner_id'], ['user.id'], name='fk_reading_pair_partner', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('token', name='uq_reading_pair_token'))
    op.create_index('ix_reading_pair_user_id', 'reading_pair', ['user_id'])
    op.create_index('ix_reading_pair_partner_id', 'reading_pair', ['partner_id'])


def downgrade():
    op.drop_table('reading_pair')

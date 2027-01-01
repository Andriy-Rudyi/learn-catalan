"""reading_reminder, push_device: reminders to read and where to send them

Revision ID: d2f8b5c7e146
Revises: b4d7e1a9c360
Create Date: 2027-01-01 20:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd2f8b5c7e146'
down_revision = 'b4d7e1a9c360'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'reading_reminder',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('frequency', sa.String(length=10), nullable=False),
        sa.Column('days', sa.String(length=7), nullable=True),
        sa.Column('month_day', sa.Integer(), nullable=False),
        sa.Column('started', sa.Date(), nullable=False),
        sa.Column('time', sa.String(length=5), nullable=False),
        sa.Column('timezone', sa.String(length=64), nullable=False),
        sa.Column('book_lang', sa.String(length=5), nullable=True),
        sa.Column('book_work', sa.String(length=80), nullable=True),
        sa.Column('telegram', sa.Boolean(), nullable=False),
        sa.Column('lang', sa.String(length=5), nullable=False),
        sa.Column('site', sa.String(length=100), nullable=False),
        sa.Column('base_url', sa.String(length=200), nullable=False),
        sa.Column('next_at', sa.DateTime(), nullable=False),
        sa.Column('failed', sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id'),
    )
    op.create_index('ix_reading_reminder_next_at', 'reading_reminder', ['next_at'])
    op.create_table(
        'push_device',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('endpoint', sa.String(length=1000), nullable=False),
        sa.Column('site', sa.String(length=100), nullable=False),
        sa.Column('date_created', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('endpoint'),
    )
    op.create_index('ix_push_device_user_id', 'push_device', ['user_id'])


def downgrade():
    op.drop_table('push_device')
    op.drop_table('reading_reminder')

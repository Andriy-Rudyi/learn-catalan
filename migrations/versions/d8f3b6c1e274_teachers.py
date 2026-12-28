"""teacher_profile and lesson_request: teachers who sign up, and learners'
requests to them (flaskblog/teachers)

Revision ID: d8f3b6c1e274
Revises: 7b1d4e8c2f60
Create Date: 2026-12-28 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd8f3b6c1e274'
down_revision = '7b1d4e8c2f60'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'teacher_profile',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=60), nullable=False),
        sa.Column('kind', sa.String(length=15), nullable=False),
        sa.Column('headline', sa.String(length=120), nullable=False),
        sa.Column('about', sa.Text(), nullable=False),
        sa.Column('experience', sa.Text(), nullable=True),
        sa.Column('availability', sa.String(length=200), nullable=True),
        sa.Column('teaches', sa.String(length=60), nullable=False),
        sa.Column('speaks', sa.String(length=60), nullable=False),
        sa.Column('lesson_types', sa.String(length=120), nullable=False),
        sa.Column('price', sa.Integer(), nullable=False),
        sa.Column('trial_price', sa.Integer(), nullable=True),
        sa.Column('video_id', sa.String(length=11), nullable=True),
        sa.Column('accepting', sa.Boolean(), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False),
        sa.Column('review_note', sa.String(length=500), nullable=True),
        sa.Column('locale', sa.String(length=5), nullable=False),
        sa.Column('date_created', sa.DateTime(), nullable=False),
        sa.Column('date_updated', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id'),
    )
    op.create_index('ix_teacher_profile_status', 'teacher_profile', ['status'])
    op.create_table(
        'lesson_request',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('teacher_id', sa.Integer(), nullable=False),
        sa.Column('student_id', sa.Integer(), nullable=False),
        sa.Column('lang', sa.String(length=5), nullable=False),
        sa.Column('trial', sa.Boolean(), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('contact', sa.String(length=120), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False),
        sa.Column('reply', sa.Text(), nullable=True),
        sa.Column('locale', sa.String(length=5), nullable=False),
        sa.Column('date_created', sa.DateTime(), nullable=False),
        sa.Column('date_answered', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['teacher_id'], ['teacher_profile.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['student_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_lesson_request_teacher_id', 'lesson_request', ['teacher_id'])
    op.create_index('ix_lesson_request_student_id', 'lesson_request', ['student_id'])


def downgrade():
    op.drop_table('lesson_request')
    op.drop_table('teacher_profile')

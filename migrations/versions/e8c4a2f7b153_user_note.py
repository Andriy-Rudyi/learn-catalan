"""user_note: everyone's own notes ("My notes")

Revision ID: e8c4a2f7b153
Revises: d3b9f1e6a472
Create Date: 2026-12-03 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e8c4a2f7b153'
down_revision = 'd3b9f1e6a472'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'user_note',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('lang', sa.String(length=5), nullable=True),
        sa.Column('title', sa.String(length=120), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('date_created', sa.DateTime(), nullable=False),
        sa.Column('date_updated', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('user_note', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_user_note_user_id'), ['user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_user_note_lang'), ['lang'], unique=False)


def downgrade():
    with op.batch_alter_table('user_note', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_user_note_lang'))
        batch_op.drop_index(batch_op.f('ix_user_note_user_id'))
    op.drop_table('user_note')

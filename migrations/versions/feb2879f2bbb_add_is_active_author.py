"""Add is_active and author to posts"""
from alembic import op
import sqlalchemy as sa


revision = 'feb2879f2bbb'
down_revision = '6b885c75ddb9'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('posts', schema=None) as batch_op:
        batch_op.add_column(sa.Column('is_active', sa.Boolean(), server_default=sa.text('1'), nullable=False))
        batch_op.add_column(sa.Column('author', sa.String(length=20), server_default='Anonymous', nullable=False))


def downgrade():
    with op.batch_alter_table('posts', schema=None) as batch_op:
        batch_op.drop_column('author')
        batch_op.drop_column('is_active')

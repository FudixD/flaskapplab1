"""Add active column to products"""
from alembic import op
import sqlalchemy as sa


revision = '352ccb18dfe0'
down_revision = 'c31d7253d622'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('products', schema=None) as batch_op:
        batch_op.add_column(sa.Column('active', sa.Boolean(), server_default=sa.true(), nullable=False))


def downgrade():
    with op.batch_alter_table('products', schema=None) as batch_op:
        batch_op.drop_column('active')

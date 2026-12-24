"""Add Product"""
from alembic import op
import sqlalchemy as sa


revision = '7eb767b427b0'
down_revision = 'feb2879f2bbb'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('products',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('price', sa.Float(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )


def downgrade():
    op.drop_table('products')

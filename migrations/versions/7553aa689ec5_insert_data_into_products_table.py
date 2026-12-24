"""Insert data into products table"""
from alembic import op
import sqlalchemy as sa


revision = '7553aa689ec5'
down_revision = 'de9218f339d9'
branch_labels = None
depends_on = None


def upgrade():
    categories_table = sa.table(
        "categories",
        sa.column("id", sa.Integer),
        sa.column("name", sa.String),
    )
    products_table = sa.table(
        "products",
        sa.column("name", sa.String),
        sa.column("price", sa.Float),
        sa.column("active", sa.Boolean),
        sa.column("category_id", sa.Integer),
    )

    op.bulk_insert(categories_table, [
        {"name": "Electronics"},
        {"name": "Books"},
        {"name": "Clothing"},
    ])

    rows = op.get_bind().execute(sa.select(categories_table.c.name, categories_table.c.id))
    ids = {name: category_id for name, category_id in rows}

    op.bulk_insert(products_table, [
        {"name": "Laptop", "price": 1200.0, "active": True, "category_id": ids["Electronics"]},
        {"name": "Smartphone LG", "price": 800.0, "active": True, "category_id": ids["Electronics"]},
        {"name": "Novel", "price": 20.0, "active": True, "category_id": ids["Books"]},
        {"name": "T-Shirt", "price": 25.0, "active": False, "category_id": ids["Clothing"]},
    ])


def downgrade():
    op.execute("DELETE FROM products WHERE name IN ('Laptop', 'Smartphone LG', 'Novel', 'T-Shirt')")
    op.execute("DELETE FROM categories WHERE name IN ('Electronics', 'Books', 'Clothing')")

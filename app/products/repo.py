import os
from contextlib import contextmanager
from datetime import datetime

from flask import current_app
from tinydb import TinyDB
from tinydb.table import Document

TABLE_NAME = "products"
META_TABLE = "meta"

SEED_PRODUCTS = [
    {
        "name": "Laptop",
        "content": "Ноутбук Lenovo Legion 5 15AHP11: AMD Ryzen 7 250, NVIDIA GeForce RTX 5050 8GB, 16GB DDR5, 512 SSD",
        "price": 72000.0,
        "category": "laptops",
        "quantity": 5,
        "image": None,
    },
    {
        "name": "Phone",
        "content": "iPhone 16 pro 256GB (Чудовий стан) 100%",
        "price": 38000.0,
        "category": "phones",
        "quantity": 3,
        "image": None,
    },
    {
        "name": "PC",
        "content": "Персональний комп'ютер ARTLINE Gaming X33WHITE: Intel Core i5-12400F, GeForce RTX 3050 6BG, 16GB DDR4, 1TB SSD",
        "price": 53000.0,
        "category": "pc",
        "quantity": 2,
        "image": None,
    },
]


def _open_db(path):
    return TinyDB(path, create_dirs=True, encoding="utf-8", ensure_ascii=False, indent=2)


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _next_id(db):
    meta = db.table(META_TABLE)
    counter = meta.get(doc_id=1)
    last_id = max([counter["last_id"] if counter else 0] + [doc.doc_id for doc in db.table(TABLE_NAME).all()])
    new_id = last_id + 1
    meta.upsert(Document({"last_id": new_id}, doc_id=1))
    return new_id


def _insert(db, data):
    doc_id = _next_id(db)
    db.table(TABLE_NAME).insert(Document(dict(data, id=doc_id, created_at=_now()), doc_id=doc_id))
    return doc_id


def init_storage(path):
    is_new = not os.path.exists(path)
    db = _open_db(path)
    try:
        if is_new and len(db.table(TABLE_NAME)) == 0:
            for product in SEED_PRODUCTS:
                _insert(db, product)
    finally:
        db.close()


@contextmanager
def _db():
    db = _open_db(current_app.config["PRODUCTS_DB"])
    try:
        yield db
    finally:
        db.close()


@contextmanager
def _table():
    with _db() as db:
        yield db.table(TABLE_NAME)


def _to_dict(doc):
    return dict(doc, id=doc.doc_id)


def get_all():
    with _table() as table:
        return sorted((_to_dict(doc) for doc in table.all()), key=lambda p: p["id"])


def get_by_id(product_id):
    with _table() as table:
        doc = table.get(doc_id=product_id)
        return _to_dict(doc) if doc else None


def create(data):
    with _db() as db:
        return _insert(db, data)


def update(product_id, data):
    data = {k: v for k, v in data.items() if k not in ("id", "created_at")}
    with _table() as table:
        return bool(table.update(data, doc_ids=[product_id]))


def delete(product_id):
    with _table() as table:
        return bool(table.remove(doc_ids=[product_id]))

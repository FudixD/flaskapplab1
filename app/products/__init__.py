import os

from flask import Blueprint

products_bp = Blueprint("products", __name__, template_folder="templates", static_folder="static")


@products_bp.record_once
def setup_storage(state):
    app = state.app
    app.config.setdefault("PRODUCTS_DB", os.path.join(os.path.dirname(app.root_path), "data", "products.json"))
    app.config.setdefault("PRODUCTS_UPLOAD_FOLDER", os.path.join(products_bp.root_path, "static", "uploads"))
    repo.init_storage(app.config["PRODUCTS_DB"])


from . import models, repo, views

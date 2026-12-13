import os
import uuid
from decimal import Decimal

from flask import abort, current_app, flash, redirect, render_template, request, url_for

from . import products_bp, repo
from .forms import CATEGORY_CHOICES, ProductForm

CATEGORIES = dict(CATEGORY_CHOICES)


def _upload_folder():
    return current_app.config["PRODUCTS_UPLOAD_FOLDER"]


def _save_image(file_storage):
    ext = os.path.splitext(file_storage.filename)[1].lower()
    filename = f"{uuid.uuid4().hex}{ext}"
    os.makedirs(_upload_folder(), exist_ok=True)
    file_storage.save(os.path.join(_upload_folder(), filename))
    return f"uploads/{filename}"


def _delete_image(relative_path):
    if not relative_path:
        return
    path = os.path.join(_upload_folder(), os.path.basename(relative_path))
    if os.path.isfile(path):
        os.remove(path)


def _with_image_url(product):
    image = product.get("image")
    exists = image and os.path.isfile(os.path.join(_upload_folder(), os.path.basename(image)))
    product["image_url"] = url_for("products.static", filename=image) if exists else None
    product["category_label"] = CATEGORIES.get(product.get("category"), product.get("category") or "—")
    return product


def _get_or_404(product_id):
    product = repo.get_by_id(product_id)
    if product is None:
        abort(404)
    return product


def _form_data(form):
    return {
        "name": form.name.data.strip(),
        "content": form.content.data.strip(),
        "price": float(round(form.price.data, 2)),
        "category": form.category.data,
        "quantity": form.quantity.data,
    }


@products_bp.route("")
@products_bp.route("/")
def list_products():
    products = [_with_image_url(p) for p in repo.get_all()]
    return render_template("products/products.html", products=products, title="Список товарів")


@products_bp.route("/<int:product_id>")
def detail_product(product_id):
    product = _with_image_url(_get_or_404(product_id))
    return render_template("products/detail_product.html", product=product, title=product["name"])


@products_bp.route("/add", methods=["GET", "POST"])
def add_product():
    form = ProductForm()

    if form.validate_on_submit():
        data = _form_data(form)
        data["image"] = _save_image(form.image.data) if form.image.data else None
        product_id = repo.create(data)
        flash(f"Товар «{data['name']}» успішно додано.", "success")
        return redirect(url_for("products.detail_product", product_id=product_id))

    if request.method == "POST":
        flash("Товар не додано: виправте помилки у формі.", "danger")

    return render_template("products/product_form.html", form=form, product=None, title="Новий товар")


@products_bp.route("/<int:product_id>/edit", methods=["GET", "POST"])
def edit_product(product_id):
    product = _with_image_url(_get_or_404(product_id))

    if request.method == "GET":
        form = ProductForm(data=dict(product, price=Decimal(str(product["price"]))))
    else:
        form = ProductForm()
    form.submit.label.text = "Зберегти зміни"

    if form.validate_on_submit():
        data = _form_data(form)
        if form.image.data:
            data["image"] = _save_image(form.image.data)
            _delete_image(product.get("image"))
        repo.update(product_id, data)
        flash(f"Товар «{data['name']}» оновлено.", "success")
        return redirect(url_for("products.detail_product", product_id=product_id))

    if request.method == "POST":
        flash("Зміни не збережено: виправте помилки у формі.", "danger")

    return render_template("products/product_form.html", form=form, product=product,
                           title=f"Редагування: {product['name']}")


@products_bp.route("/<int:product_id>/delete", methods=["POST"])
def delete_product(product_id):
    product = _get_or_404(product_id)
    repo.delete(product_id)
    _delete_image(product.get("image"))
    flash(f"Товар «{product['name']}» видалено.", "success")
    return redirect(url_for("products.list_products"))


@products_bp.app_errorhandler(413)
def too_large(error):
    flash("Файл завеликий: максимальний розмір завантаження — 5 МБ.", "danger")
    return redirect(request.url)

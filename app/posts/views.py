from flask import flash, redirect, render_template, request, url_for
from sqlalchemy.orm import joinedload, selectinload

from app import db
from . import post_bp
from .forms import CATEGORY_CHOICES, PostForm
from .models import Post, Tag

CATEGORY_LABELS = dict(CATEGORY_CHOICES)


@post_bp.app_template_filter("category_label")
def category_label(value):
    return CATEGORY_LABELS.get(value, value)


def _fill_post(post, form):
    post.title = form.title.data
    post.content = form.content.data
    post.is_active = form.is_active.data
    post.posted = form.publish_date.data
    post.category = form.category.data
    post.user_id = form.author_id.data
    post.tags = list(db.session.scalars(db.select(Tag).where(Tag.id.in_(form.tags.data))))


@post_bp.route("/")
@post_bp.route("")
def all_posts():
    stmt = (
        db.select(Post)
        .options(joinedload(Post.user), selectinload(Post.tags))
        .where(Post.is_active.is_(True))
        .order_by(Post.posted.desc())
    )
    posts = db.session.scalars(stmt).all()
    return render_template("posts/posts.html", posts=posts, title="Пости")


@post_bp.route("/create", methods=["GET", "POST"])
def add_post():
    form = PostForm()

    if form.validate_on_submit():
        post = Post()
        _fill_post(post, form)
        db.session.add(post)
        db.session.commit()
        flash("Post added successfully", "success")
        return redirect(url_for("posts.all_posts"))

    if request.method == "POST":
        flash("Enter the correct data in the form!", "danger")

    return render_template("posts/add_post.html", form=form, title="Новий пост")


@post_bp.route("/<int:id>")
def detail_post(id):
    post = db.get_or_404(Post, id)
    return render_template("posts/detail_post.html", post=post, title=post.title)


@post_bp.route("/<int:id>/update", methods=["GET", "POST"])
def update_post(id):
    post = db.get_or_404(Post, id)
    form = PostForm(obj=post)
    form.submit.label.text = "Save Changes"

    if request.method == "GET":
        form.publish_date.data = post.posted
        form.author_id.data = post.user_id
        form.tags.data = [tag.id for tag in post.tags]

    if form.validate_on_submit():
        _fill_post(post, form)
        db.session.commit()
        flash("Post updated successfully", "success")
        return redirect(url_for("posts.detail_post", id=post.id))

    if request.method == "POST":
        flash("Enter the correct data in the form!", "danger")

    return render_template("posts/add_post.html", form=form, post=post, title="Редагування поста")


@post_bp.route("/<int:id>/delete", methods=["GET", "POST"])
def delete_post(id):
    post = db.get_or_404(Post, id)

    if request.method == "POST":
        db.session.delete(post)
        db.session.commit()
        flash(f"Пост «{post.title}» видалено.", "success")
        return redirect(url_for("posts.all_posts"))

    return render_template("posts/delete_confirm.html", post=post, title="Видалення поста")

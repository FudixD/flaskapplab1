from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app import db
from app.images import delete_image, save_image
from app.users.models import Notification
from . import post_bp
from .forms import CATEGORY_CHOICES, PostForm
from .models import Post, Tag, post_bookmarks
from .queries import feed_posts, paginate, suggested_users, visible_posts

CATEGORY_LABELS = dict(CATEGORY_CHOICES)
IMAGE_SIZE = 1600


@post_bp.app_template_filter("category_label")
def category_label(value):
    return CATEGORY_LABELS.get(value, value)


def _collect_tags(form):
    tags = list(db.session.scalars(db.select(Tag).where(Tag.id.in_(form.tags.data or []))))
    for name in form.new_tag_names():
        tag = db.session.scalar(db.select(Tag).where(db.func.lower(Tag.name) == name.lower()))
        if tag is None:
            tag = Tag(name=name)
            db.session.add(tag)
        if tag not in tags:
            tags.append(tag)
    return tags


def _save_post(post, form):
    old_image = post.image
    if form.image.data:
        post.image = save_image(form.image.data.stream, "posts", IMAGE_SIZE)
    elif form.remove_image.data:
        post.image = None

    post.title = form.title.data
    post.content = form.content.data
    post.is_active = form.is_active.data
    post.posted = form.publish_date.data
    post.category = form.category.data
    post.tags = _collect_tags(form)
    db.session.add(post)
    db.session.commit()

    if old_image != post.image:
        delete_image(old_image)


def _managed_post(post_id):
    post = db.get_or_404(Post, post_id)
    if not post.can_view(current_user):
        abort(404)
    if not post.can_manage(current_user):
        abort(403)
    return post


@post_bp.route("/")
@post_bp.route("")
def all_posts():
    category = request.args.get("category")
    stmt = visible_posts()
    if category in CATEGORY_LABELS:
        stmt = stmt.where(Post.category == category)
    return render_template(
        "posts/posts.html", page=paginate(stmt), heading="Articles", categories=CATEGORY_CHOICES,
        category=category, title="Пости"
    )


@post_bp.route("/feed")
@login_required
def feed():
    return render_template(
        "posts/posts.html", page=paginate(feed_posts(current_user)), heading="Моя стрічка",
        suggestions=suggested_users(current_user),
        empty="Стрічка порожня. Підпишіться на когось або створіть перший пост.", title="Стрічка"
    )


@post_bp.route("/bookmarks")
@login_required
def bookmarks():
    stmt = visible_posts().join(post_bookmarks).where(post_bookmarks.c.user_id == current_user.id)
    return render_template(
        "posts/posts.html", page=paginate(stmt), heading="Збережені пости",
        empty="Ви ще нічого не зберегли.", title="Збережене"
    )


@post_bp.route("/tag/<string:name>")
def posts_by_tag(name):
    tag = db.first_or_404(db.select(Tag).filter_by(name=name))
    stmt = visible_posts().where(Post.tags.any(Tag.id == tag.id))
    return render_template("posts/posts.html", page=paginate(stmt), heading=f"#{tag.name}", title=f"#{tag.name}")


@post_bp.route("/create", methods=["GET", "POST"])
@login_required
def add_post():
    form = PostForm()

    if form.validate_on_submit():
        _save_post(Post(user_id=current_user.id), form)
        flash("Post added successfully", "success")
        return redirect(url_for("posts.all_posts"))

    if request.method == "POST":
        flash("Enter the correct data in the form!", "danger")

    return render_template("posts/add_post.html", form=form, title="Новий пост")


@post_bp.route("/<int:id>")
def detail_post(id):
    post = db.get_or_404(Post, id)
    if not post.can_view(current_user):
        abort(404)
    if current_user.is_authenticated:
        db.session.execute(
            db.update(Notification)
            .where(Notification.user_id == current_user.id, Notification.post_id == post.id)
            .values(is_read=True)
        )
        db.session.commit()
    return render_template("posts/detail_post.html", post=post, title=post.title)


@post_bp.route("/<int:id>/update", methods=["GET", "POST"])
@login_required
def update_post(id):
    post = _managed_post(id)
    form = PostForm(obj=post)
    form.submit.label.text = "Save Changes"

    if request.method == "GET":
        form.publish_date.data = post.posted
        form.tags.data = [tag.id for tag in post.tags]

    if form.validate_on_submit():
        _save_post(post, form)
        flash("Post updated successfully", "success")
        return redirect(url_for("posts.detail_post", id=post.id))

    if request.method == "POST":
        flash("Enter the correct data in the form!", "danger")

    return render_template("posts/add_post.html", form=form, post=post, title="Редагування поста")


@post_bp.route("/<int:id>/delete", methods=["GET", "POST"])
@login_required
def delete_post(id):
    post = _managed_post(id)

    if request.method == "POST":
        title, image = post.title, post.image
        db.session.delete(post)
        db.session.commit()
        delete_image(image)
        flash(f"Пост «{title}» видалено.", "success")
        return redirect(url_for("posts.all_posts"))

    return render_template("posts/delete_confirm.html", post=post, title="Видалення поста")

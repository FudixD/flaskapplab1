from datetime import datetime, timedelta

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload

from app import db
from app.images import delete_image
from app.posts.models import Comment, Post, post_likes
from app.posts.queries import paginate
from app.users.models import User
from . import admin_bp

PER_PAGE = 20


@admin_bp.before_request
@login_required
def require_admin():
    if not current_user.is_admin:
        abort(403)


def _back(endpoint):
    page = request.form.get("page", 1, int)
    return redirect(url_for(endpoint, q=request.form.get("q") or None, page=page if page > 1 else None))


def _count(column):
    return db.session.scalar(db.select(func.count()).select_from(column))


@admin_bp.get("/")
def dashboard():
    today = datetime.now().date()
    days = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
    start = datetime.combine(days[0], datetime.min.time())
    dates = [
        value.date()
        for column in (Post.posted, Comment.created_at)
        for value in db.session.scalars(db.select(column).where(column >= start))
    ]
    activity = [(day.strftime("%d.%m"), dates.count(day)) for day in days]
    posts = func.count(Post.id)
    top = db.session.execute(
        db.select(User.username, posts).join(Post).group_by(User.id).order_by(posts.desc()).limit(5)
    ).all()
    totals = {
        "Користувачі": _count(User),
        "Пости": _count(Post),
        "Коментарі": _count(Comment),
        "Вподобання": _count(post_likes),
    }
    return render_template(
        "admin/dashboard.html", totals=totals, activity=activity, top=top, title="Адмінпанель"
    )


@admin_bp.get("/users")
def users():
    query = request.args.get("q", "").strip()
    stmt = db.select(User).order_by(User.id)
    if query:
        stmt = stmt.where(or_(
            func.lower(User.username).contains(query.lower(), autoescape=True),
            func.lower(User.email).contains(query.lower(), autoescape=True),
        ))
    return render_template("admin/users.html", page=paginate(stmt, PER_PAGE), q=query, title="Користувачі")


@admin_bp.post("/users/<int:user_id>/<string:action>")
def change_user(user_id, action):
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        flash("Власний акаунт тут змінити не можна.", "warning")
        return _back("admin.users")

    if action == "role":
        user.role = "user" if user.is_admin else "admin"
        text = f"Роль {user.username}: {user.role}."
    elif action == "block":
        user.is_blocked = not user.is_blocked
        text = f"{user.username}: {'заблоковано' if user.is_blocked else 'розблоковано'}."
    elif action == "delete":
        images = [post.image for post in user.posts] + [user.profile.avatar]
        db.session.delete(user)
        text = f"Користувача {user.username} видалено."
    else:
        abort(404)

    db.session.commit()
    if action == "delete":
        for image in images:
            delete_image(image)
    flash(text, "success")
    return _back("admin.users")


@admin_bp.get("/posts")
def posts():
    query = request.args.get("q", "").strip()
    stmt = db.select(Post).options(joinedload(Post.user)).order_by(Post.id.desc())
    if query:
        stmt = stmt.where(func.lower(Post.title).contains(query.lower(), autoescape=True))
    return render_template("admin/posts.html", page=paginate(stmt, PER_PAGE), q=query, title="Пости")


@admin_bp.post("/posts/<int:post_id>/<string:action>")
def change_post(post_id, action):
    post = db.get_or_404(Post, post_id)
    image = None
    if action == "toggle":
        post.is_active = not post.is_active
        text = f"Пост «{post.title}» {'опубліковано' if post.is_active else 'приховано'}."
    elif action == "delete":
        image = post.image
        text = f"Пост «{post.title}» видалено."
        db.session.delete(post)
    else:
        abort(404)
    db.session.commit()
    delete_image(image)
    flash(text, "success")
    return _back("admin.posts")


@admin_bp.get("/comments")
def comments():
    query = request.args.get("q", "").strip()
    stmt = (
        db.select(Comment)
        .options(joinedload(Comment.user), joinedload(Comment.post))
        .order_by(Comment.id.desc())
    )
    if query:
        stmt = stmt.where(func.lower(Comment.content).contains(query.lower(), autoescape=True))
    return render_template("admin/comments.html", page=paginate(stmt, PER_PAGE), q=query, title="Коментарі")


@admin_bp.post("/comments/<int:comment_id>/delete")
def delete_comment(comment_id):
    db.session.delete(db.get_or_404(Comment, comment_id))
    db.session.commit()
    flash("Коментар видалено.", "success")
    return _back("admin.comments")

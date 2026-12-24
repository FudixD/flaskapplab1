from datetime import datetime
from functools import wraps

from flask import abort, current_app, jsonify, request, url_for
from flask_login import current_user
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload, selectinload

from app import db
from app.notifications import notify
from app.posts.models import Comment, Post, post_bookmarks, post_likes
from app.posts.queries import paginate, search_posts, visible_posts
from app.users.models import Notification, User, follows
from . import api_bp

MAX_COMMENT = 1000


def api_login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify(error="Спершу увійдіть у систему."), 401
        return view(*args, **kwargs)
    return wrapper


def user_json(user):
    avatar = user.profile.avatar
    return {
        "id": user.id,
        "username": user.username,
        "url": url_for("users.public_profile", username=user.username),
        "avatar": url_for("main.uploads", name=avatar) if avatar else None,
    }


def post_json(post):
    return {
        "id": post.id,
        "title": post.title,
        "content": post.content,
        "category": post.category,
        "posted": post.posted.isoformat(timespec="seconds"),
        "author": user_json(post.user) if post.user else None,
        "tags": [tag.name for tag in post.tags],
        "image": url_for("main.uploads", name=post.image) if post.image else None,
        "likes_count": post.likes_count,
        "comments_count": post.comments_count,
        "url": url_for("posts.detail_post", id=post.id),
    }


def comment_json(comment):
    return {
        "id": comment.id,
        "parent_id": comment.parent_id,
        "content": comment.content,
        "created_at": comment.created_at.strftime("%Y-%m-%d %H:%M"),
        "edited": comment.updated_at is not None,
        "author": user_json(comment.user),
        "can_edit": comment.can_edit(current_user),
        "can_delete": comment.can_delete(current_user),
        "replies": [] if comment.parent_id else [comment_json(reply) for reply in comment.replies],
    }


def page_json(page, items):
    return {"items": items, "page": page.page, "pages": page.pages, "total": page.total}


def get_post(post_id):
    post = db.session.get(Post, post_id)
    if post is None or not post.can_view(current_user):
        abort(404)
    return post


def get_comment(comment_id):
    comment = db.session.get(Comment, comment_id)
    if comment is None or not comment.post.can_view(current_user):
        abort(404)
    return comment


def read_content():
    data = request.get_json(silent=True)
    content = data.get("content") if isinstance(data, dict) else None
    content = content.strip() if isinstance(content, str) else ""
    if not content:
        return None, (jsonify(error="Коментар не може бути порожнім."), 422)
    if len(content) > MAX_COMMENT:
        return None, (jsonify(error=f"Коментар має містити до {MAX_COMMENT} символів."), 422)
    return content, None


def set_link(table, on, **values):
    exists = db.session.execute(db.select(table).filter_by(**values)).first() is not None
    if on and not exists:
        try:
            db.session.execute(table.insert().values(**values))
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return False
        return True
    if not on and exists:
        db.session.execute(table.delete().filter_by(**values))
        db.session.commit()
    return False


@api_bp.get("/posts")
def list_posts():
    query = request.args.get("q", "").strip()
    page = paginate(search_posts(query) if query else visible_posts())
    return jsonify(page_json(page, [post_json(post) for post in page.items]))


@api_bp.get("/posts/<int:post_id>")
def show_post(post_id):
    return jsonify(post_json(get_post(post_id)))


@api_bp.route("/posts/<int:post_id>/like", methods=["PUT", "DELETE"])
@api_login_required
def like_post(post_id):
    post = get_post(post_id)
    liked = request.method == "PUT"
    if set_link(post_likes, liked, user_id=current_user.id, post_id=post.id):
        notify(post.user, current_user, "like", post)
    count = db.session.scalar(db.select(func.count()).select_from(post_likes).filter_by(post_id=post.id))
    return jsonify(active=liked, count=count)


@api_bp.route("/posts/<int:post_id>/bookmark", methods=["PUT", "DELETE"])
@api_login_required
def bookmark_post(post_id):
    post = get_post(post_id)
    saved = request.method == "PUT"
    set_link(post_bookmarks, saved, user_id=current_user.id, post_id=post.id)
    return jsonify(active=saved)


@api_bp.route("/users/<int:user_id>/follow", methods=["PUT", "DELETE"])
@api_login_required
def follow_user(user_id):
    user = db.session.get(User, user_id)
    if user is None or user.is_blocked:
        abort(404)
    if user.id == current_user.id:
        return jsonify(error="Не можна підписатися на себе."), 422
    following = request.method == "PUT"
    if set_link(follows, following, follower_id=current_user.id, followed_id=user.id):
        notify(user, current_user, "follow")
    count = db.session.scalar(db.select(func.count()).select_from(follows).filter_by(followed_id=user.id))
    return jsonify(active=following, count=count)


@api_bp.get("/posts/<int:post_id>/comments")
def list_comments(post_id):
    post = get_post(post_id)
    stmt = (
        db.select(Comment)
        .options(joinedload(Comment.user), selectinload(Comment.replies).joinedload(Comment.user))
        .where(Comment.post_id == post.id, Comment.parent_id.is_(None))
        .order_by(Comment.id.desc())
    )
    page = paginate(stmt, current_app.config["COMMENTS_PER_PAGE"])
    return jsonify(page_json(page, [comment_json(comment) for comment in page.items]))


@api_bp.post("/posts/<int:post_id>/comments")
@api_login_required
def add_comment(post_id):
    post = get_post(post_id)
    content, error = read_content()
    if error:
        return error

    target = None
    parent_id = request.get_json().get("parent_id")
    if parent_id is not None:
        target = db.session.get(Comment, parent_id) if isinstance(parent_id, int) else None
        if target is None or target.post_id != post.id:
            return jsonify(error="Коментар, на який ви відповідаєте, не знайдено."), 422

    comment = Comment(
        content=content,
        user_id=current_user.id,
        post_id=post.id,
        parent_id=(target.parent_id or target.id) if target else None,
    )
    db.session.add(comment)
    db.session.commit()

    if target:
        notify(target.user, current_user, "reply", post)
    if target is None or target.user_id != post.user_id:
        notify(post.user, current_user, "comment", post)
    return jsonify(comment_json(comment)), 201


@api_bp.patch("/comments/<int:comment_id>")
@api_login_required
def edit_comment(comment_id):
    comment = get_comment(comment_id)
    if not comment.can_edit(current_user):
        abort(403)
    content, error = read_content()
    if error:
        return error
    comment.content = content
    comment.updated_at = datetime.now()
    db.session.commit()
    return jsonify(comment_json(comment))


@api_bp.delete("/comments/<int:comment_id>")
@api_login_required
def delete_comment(comment_id):
    comment = get_comment(comment_id)
    if not comment.can_delete(current_user):
        abort(403)
    db.session.delete(comment)
    db.session.commit()
    return "", 204


@api_bp.get("/notifications/unread")
@api_login_required
def unread_notifications():
    count = db.session.scalar(
        db.select(func.count(Notification.id)).filter_by(user_id=current_user.id, is_read=False)
    )
    return jsonify(count=count)

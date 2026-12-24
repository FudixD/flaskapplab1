from flask import current_app, request
from flask_login import current_user
from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload, selectinload

from app import db
from app.users.models import User, follows
from .models import Post, Tag, post_bookmarks, post_likes


def visible_posts():
    return (
        db.select(Post)
        .options(joinedload(Post.user), selectinload(Post.tags))
        .where(Post.is_active.is_(True))
        .order_by(Post.posted.desc(), Post.id.desc())
    )


def feed_posts(user):
    followed = db.select(follows.c.followed_id).where(follows.c.follower_id == user.id)
    return visible_posts().where(or_(Post.user_id == user.id, Post.user_id.in_(followed)))


def search_posts(text):
    text = text.lower()
    return visible_posts().where(
        or_(
            func.lower(Post.title).contains(text, autoescape=True),
            func.lower(Post.content_text).contains(text, autoescape=True),
            Post.tags.any(func.lower(Tag.name).contains(text.lstrip("#"), autoescape=True)),
        )
    )


def search_users(text):
    return (
        db.select(User)
        .where(User.is_blocked.is_(False), func.lower(User.username).contains(text.lower(), autoescape=True))
        .order_by(User.username)
    )


def suggested_users(user, limit=5):
    followed = db.select(follows.c.followed_id).where(follows.c.follower_id == user.id)
    followers = (
        db.select(func.count())
        .select_from(follows)
        .where(follows.c.followed_id == User.id)
        .correlate(User)
        .scalar_subquery()
    )
    stmt = (
        db.select(User)
        .where(User.id != user.id, User.id.not_in(followed), User.is_blocked.is_(False))
        .order_by(followers.desc(), User.id)
        .limit(limit)
    )
    return db.session.scalars(stmt).all()


def paginate(stmt, per_page=None):
    page = max(request.args.get("page", 1, int), 1)
    return db.paginate(stmt, page=page, per_page=per_page or current_app.config["POSTS_PER_PAGE"], error_out=False)


def reactions(posts):
    if not current_user.is_authenticated:
        return {"liked": set(), "saved": set()}
    ids = [post.id for post in posts]

    def chosen(table):
        stmt = db.select(table.c.post_id).where(table.c.user_id == current_user.id, table.c.post_id.in_(ids))
        return set(db.session.scalars(stmt))

    return {"liked": chosen(post_likes), "saved": chosen(post_bookmarks)}

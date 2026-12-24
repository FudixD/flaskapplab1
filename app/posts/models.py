from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, String, Text, func, select, true
from sqlalchemy.orm import Mapped, column_property, mapped_column, relationship, validates

from app import db
from app.html import sanitize, to_text

if TYPE_CHECKING:
    from app.users.models import Notification, User

CATEGORIES = ("news", "publication", "tech", "other")

post_tags = db.Table(
    "post_tags",
    Column("post_id", ForeignKey("posts.id"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id"), primary_key=True),
)

post_likes = db.Table(
    "post_likes",
    Column("user_id", ForeignKey("users.id"), primary_key=True),
    Column("post_id", ForeignKey("posts.id"), primary_key=True),
)

post_bookmarks = db.Table(
    "post_bookmarks",
    Column("user_id", ForeignKey("users.id"), primary_key=True),
    Column("post_id", ForeignKey("posts.id"), primary_key=True),
)


class Post(db.Model):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_text: Mapped[str] = mapped_column(Text, default="", server_default="")
    image: Mapped[str | None] = mapped_column(String(100))
    posted: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    category: Mapped[str] = mapped_column(Enum(*CATEGORIES, name="post_category"), default="other")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    user: Mapped["User | None"] = relationship(back_populates="posts")
    tags: Mapped[list["Tag"]] = relationship(secondary=post_tags, back_populates="posts")
    comments: Mapped[list["Comment"]] = relationship(back_populates="post", cascade="all, delete-orphan")
    likers: Mapped[list["User"]] = relationship(secondary=post_likes, back_populates="liked_posts")
    bookmarked_by: Mapped[list["User"]] = relationship(secondary=post_bookmarks, back_populates="bookmarks")
    notifications: Mapped[list["Notification"]] = relationship(back_populates="post", cascade="all, delete-orphan")

    @validates("content")
    def _clean_content(self, key, value):
        self.content_text = to_text(value)
        return sanitize(value)

    def can_manage(self, user):
        return user.is_authenticated and (user.is_admin or self.user_id == user.id)

    def can_view(self, user):
        return self.is_active or self.can_manage(user)

    def __repr__(self):
        return f"<Post id={self.id} title={self.title!r} category={self.category}>"


class Tag(db.Model):
    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)

    posts: Mapped[list["Post"]] = relationship(secondary=post_tags, back_populates="tags")

    def __repr__(self):
        return f"<Tag id={self.id} name={self.name!r}>"


class Comment(db.Model):
    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(primary_key=True)
    content: Mapped[str] = mapped_column(String(1000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    post_id: Mapped[int] = mapped_column(ForeignKey("posts.id"), index=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("comments.id"))

    user: Mapped["User"] = relationship(back_populates="comments")
    post: Mapped["Post"] = relationship(back_populates="comments")
    parent: Mapped["Comment | None"] = relationship(back_populates="replies", remote_side=[id])
    replies: Mapped[list["Comment"]] = relationship(
        back_populates="parent", cascade="all, delete-orphan", order_by="Comment.id"
    )

    def can_edit(self, user):
        return user.is_authenticated and self.user_id == user.id

    def can_delete(self, user):
        return user.is_authenticated and (
            user.is_admin or user.id in (self.user_id, self.post.user_id)
        )


Post.likes_count = column_property(
    select(func.count(post_likes.c.user_id))
    .where(post_likes.c.post_id == Post.id)
    .correlate_except(post_likes)
    .scalar_subquery()
)
Post.comments_count = column_property(
    select(func.count(Comment.id))
    .where(Comment.post_id == Post.id)
    .correlate_except(Comment)
    .scalar_subquery()
)

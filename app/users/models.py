from datetime import datetime
from typing import TYPE_CHECKING

from flask_login import UserMixin
from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, String, Text, false, func, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app import bcrypt, db, login_manager

if TYPE_CHECKING:
    from app.posts.models import Comment, Post

ROLES = ("user", "admin")
NOTIFICATION_KINDS = ("follow", "like", "comment", "reply")

follows = db.Table(
    "follows",
    Column("follower_id", ForeignKey("users.id"), primary_key=True),
    Column("followed_id", ForeignKey("users.id"), primary_key=True),
)


@login_manager.user_loader
def load_user(user_id):
    user = db.session.get(User, int(user_id))
    return user if user and user.is_active else None


class User(db.Model, UserMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(Enum(*ROLES, name="user_role"), default="user", server_default="user")
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())

    profile: Mapped["Profile"] = relationship(back_populates="user", cascade="all, delete-orphan", lazy="joined")
    posts: Mapped[list["Post"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    comments: Mapped[list["Comment"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    liked_posts: Mapped[list["Post"]] = relationship(secondary="post_likes", back_populates="likers")
    bookmarks: Mapped[list["Post"]] = relationship(secondary="post_bookmarks", back_populates="bookmarked_by")
    following: Mapped[list["User"]] = relationship(
        secondary=follows,
        primaryjoin=lambda: User.id == follows.c.follower_id,
        secondaryjoin=lambda: User.id == follows.c.followed_id,
        back_populates="followers",
    )
    followers: Mapped[list["User"]] = relationship(
        secondary=follows,
        primaryjoin=lambda: User.id == follows.c.followed_id,
        secondaryjoin=lambda: User.id == follows.c.follower_id,
        back_populates="following",
    )
    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="user", foreign_keys="Notification.user_id", cascade="all, delete-orphan"
    )
    caused_notifications: Mapped[list["Notification"]] = relationship(
        back_populates="actor", foreign_keys="Notification.actor_id", cascade="all, delete-orphan"
    )

    def __init__(self, **kwargs):
        kwargs.setdefault("profile", Profile())
        super().__init__(**kwargs)

    @staticmethod
    def hash_password(password):
        return bcrypt.generate_password_hash(password).decode("utf-8")

    def check_password(self, password):
        try:
            return bcrypt.check_password_hash(self.password, password)
        except ValueError:
            return False

    @property
    def is_active(self):
        return not self.is_blocked

    @property
    def is_admin(self):
        return self.role == "admin"

    @property
    def unread_count(self):
        stmt = db.select(func.count(Notification.id)).filter_by(user_id=self.id, is_read=False)
        return db.session.scalar(stmt)

    def is_following(self, user):
        stmt = db.select(follows.c.follower_id).filter_by(follower_id=self.id, followed_id=user.id)
        return db.session.scalar(stmt) is not None

    def __repr__(self):
        return f"<User id={self.id} username={self.username!r}>"


class Profile(db.Model):
    __tablename__ = "profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    bio: Mapped[str] = mapped_column(Text, default="", server_default="")
    location: Mapped[str] = mapped_column(String(80), default="", server_default="")
    avatar: Mapped[str | None] = mapped_column(String(100))
    email_notifications: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())

    user: Mapped["User"] = relationship(back_populates="profile")


class Notification(db.Model):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    post_id: Mapped[int | None] = mapped_column(ForeignKey("posts.id"))
    kind: Mapped[str] = mapped_column(Enum(*NOTIFICATION_KINDS, name="notification_kind"))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="notifications", foreign_keys=[user_id])
    actor: Mapped["User"] = relationship(back_populates="caused_notifications", foreign_keys=[actor_id])
    post: Mapped["Post | None"] = relationship(back_populates="notifications")

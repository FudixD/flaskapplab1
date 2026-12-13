from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, String, Text, true
from sqlalchemy.orm import Mapped, mapped_column

from app import db

CATEGORIES = ("news", "publication", "tech", "other")


class Post(db.Model):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    posted: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    category: Mapped[str] = mapped_column(Enum(*CATEGORIES, name="post_category"), default="other")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    author: Mapped[str] = mapped_column(String(20), default="Anonymous", server_default="Anonymous")

    def __repr__(self):
        return f"<Post id={self.id} title={self.title!r} category={self.category}>"

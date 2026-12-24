import re
from datetime import datetime

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileSize
from werkzeug.datastructures import FileStorage
from wtforms import (
    BooleanField,
    DateTimeLocalField,
    SelectField,
    SelectMultipleField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, InputRequired, Length, ValidationError

from app import db
from app.html import to_text
from app.images import InvalidImage, check_image
from .models import Tag

CATEGORY_CHOICES = [
    ("news", "Новини"),
    ("publication", "Публікація"),
    ("tech", "Технології"),
    ("other", "Інше"),
]


TAG_PATTERN = re.compile(r"[\w-]{2,30}")
MAX_NEW_TAGS = 5


class PostForm(FlaskForm):
    title = StringField(
        "Заголовок",
        validators=[
            DataRequired(message="Вкажіть заголовок."),
            Length(min=2, max=150, message="Заголовок має містити від 2 до 150 символів."),
        ],
    )
    content = TextAreaField(
        "Текст поста",
        render_kw={"rows": 8, "data-editor": "1"},
        validators=[DataRequired(message="Напишіть текст поста.")],
    )
    is_active = BooleanField("Активний пост", default=True)
    publish_date = DateTimeLocalField(
        "Дата публікації",
        format="%Y-%m-%dT%H:%M",
        default=datetime.now,
        validators=[InputRequired(message="Вкажіть дату публікації.")],
    )
    category = SelectField(
        "Категорія",
        choices=[SelectChoice(value, label) for value, label in CATEGORY_CHOICES],
        validators=[DataRequired(message="Оберіть категорію.")],
    )
    tags = SelectMultipleField("Теги", coerce=int)
    new_tags = StringField("Нові теги (через кому)", validators=[Length(max=200, message="Забагато тексту.")])
    image = FileField(
        "Зображення (PNG, JPG, WEBP, до 4 МБ)",
        validators=[
            FileAllowed(["png", "jpg", "jpeg", "webp"], "Дозволені лише файли PNG, JPG або WEBP."),
            FileSize(max_size=4 * 1024 * 1024, message="Розмір зображення не може перевищувати 4 МБ."),
        ],
    )
    remove_image = BooleanField("Прибрати поточне зображення")
    submit = SubmitField("Add Post")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not isinstance(self.image.data, FileStorage):
            self.image.data = None
        tags = db.session.scalars(db.select(Tag).order_by(Tag.name))
        self.tags.choices = [SelectChoice(tag.id, tag.name) for tag in tags]

    def validate_content(self, field):
        if not to_text(field.data):
            raise ValidationError("Напишіть текст поста.")

    def validate_new_tags(self, field):
        names = self.new_tag_names()
        if len(names) > MAX_NEW_TAGS:
            raise ValidationError(f"Можна додати не більше {MAX_NEW_TAGS} нових тегів.")
        if not all(TAG_PATTERN.fullmatch(name) for name in names):
            raise ValidationError("Тег має містити 2-30 літер, цифр, дефісів або підкреслень.")

    def validate_image(self, field):
        if field.data:
            try:
                check_image(field.data.stream)
            except InvalidImage as error:
                raise ValidationError(str(error)) from error

    def new_tag_names(self):
        names = {}
        for part in (self.new_tags.data or "").split(","):
            name = part.strip().lstrip("#")
            if name:
                names.setdefault(name.lower(), name)
        return list(names.values())

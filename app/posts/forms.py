from datetime import datetime

from flask_wtf import FlaskForm
from wtforms import BooleanField, DateTimeLocalField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, InputRequired, Length

CATEGORY_CHOICES = [
    ("news", "Новини"),
    ("publication", "Публікація"),
    ("tech", "Технології"),
    ("other", "Інше"),
]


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
        render_kw={"rows": 5, "cols": 40},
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
    submit = SubmitField("Add Post")

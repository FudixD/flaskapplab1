from decimal import Decimal

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileSize
from wtforms import DecimalField, IntegerField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, InputRequired, Length, NumberRange, ValidationError

CATEGORY_CHOICES = [
    ("laptops", "Ноутбуки"),
    ("phones", "Смартфони"),
    ("pc", "Комп'ютери"),
    ("accessories", "Аксесуари"),
    ("other", "Інше"),
]

ALLOWED_EXTENSIONS = ["png", "jpg", "jpeg"]
MAX_IMAGE_SIZE = 2 * 1024 * 1024


def two_decimal_places(form, field):
    if field.data is not None and field.data.as_tuple().exponent < -2:
        raise ValidationError("Ціна може мати не більше двох знаків після коми.")


class ProductForm(FlaskForm):
    name = StringField(
        "Назва",
        validators=[
            DataRequired(message="Вкажіть назву товару."),
            Length(min=3, max=100, message="Назва має містити від 3 до 100 символів."),
        ],
    )
    content = TextAreaField(
        "Опис",
        render_kw={"rows": 5, "cols": 40},
        validators=[DataRequired(message="Додайте опис товару.")],
    )
    price = DecimalField(
        "Ціна",
        places=2,
        validators=[
            InputRequired(message="Вкажіть ціну."),
            NumberRange(min=Decimal("0.01"), message="Ціна має бути додатною."),
            two_decimal_places,
        ],
    )
    category = SelectField(
        "Категорія",
        choices=[SelectChoice(value, label) for value, label in CATEGORY_CHOICES],
        validators=[DataRequired(message="Оберіть категорію.")],
    )
    quantity = IntegerField(
        "Кількість",
        validators=[
            InputRequired(message="Вкажіть кількість."),
            NumberRange(min=0, message="Кількість не може бути від'ємною."),
        ],
    )
    image = FileField(
        "Зображення (PNG, JPG, JPEG, до 2 МБ)",
        validators=[
            FileAllowed(ALLOWED_EXTENSIONS, "Дозволені лише файли PNG, JPG або JPEG."),
            FileSize(max_size=MAX_IMAGE_SIZE, message="Розмір зображення не може перевищувати 2 МБ."),
        ],
    )
    submit = SubmitField("Додати товар")

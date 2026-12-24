from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileSize
from sqlalchemy import func
from werkzeug.datastructures import FileStorage
from wtforms import BooleanField, PasswordField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Regexp, ValidationError

from app import db
from app.images import InvalidImage, check_image
from .models import User

MAX_PASSWORD_BYTES = 72


class RegistrationForm(FlaskForm):
    username = StringField(
        "Ім'я користувача",
        validators=[
            DataRequired(message="Це поле обов'язкове."),
            Length(min=4, max=14, message="Ім'я має містити від 4 до 14 символів."),
            Regexp(
                r"^[A-Za-z][A-Za-z0-9_.]*$",
                message="Ім'я має починатися з літери й містити лише латинські літери, цифри, крапки та підкреслення.",
            ),
        ],
    )
    email = StringField(
        "Email",
        validators=[
            DataRequired(message="Це поле обов'язкове."),
            Length(max=120, message="Email задовгий."),
            Email(message="Введіть коректний email."),
        ],
    )
    password = PasswordField(
        "Пароль",
        validators=[
            DataRequired(message="Це поле обов'язкове."),
            Length(min=6, message="Пароль має містити щонайменше 6 символів."),
        ],
    )
    confirm_password = PasswordField(
        "Повторіть пароль",
        validators=[
            DataRequired(message="Це поле обов'язкове."),
            EqualTo("password", message="Паролі не збігаються."),
        ],
    )
    submit = SubmitField("Зареєструватися")

    def validate_username(self, field):
        stmt = db.select(User).where(func.lower(User.username) == field.data.lower())
        if db.session.scalar(stmt):
            raise ValidationError(f"Користувач з іменем {field.data} вже існує.")

    def validate_email(self, field):
        stmt = db.select(User).where(func.lower(User.email) == field.data.lower())
        if db.session.scalar(stmt):
            raise ValidationError(f"Користувач з email {field.data} вже існує.")

    def validate_password(self, field):
        if len(field.data.encode("utf-8")) > MAX_PASSWORD_BYTES:
            raise ValidationError("Пароль задовгий.")


class LoginForm(FlaskForm):
    email = StringField(
        "Email",
        validators=[
            DataRequired(message="Введіть email."),
            Email(message="Введіть коректний email."),
        ],
    )
    password = PasswordField("Пароль", validators=[DataRequired(message="Введіть пароль.")])
    remember = BooleanField("Запам'ятати мене")
    submit = SubmitField("Увійти")


class ProfileForm(FlaskForm):
    bio = TextAreaField(
        "Про себе",
        render_kw={"rows": 4},
        validators=[Length(max=500, message="Не більше 500 символів.")],
    )
    location = StringField("Місто", validators=[Length(max=80, message="Не більше 80 символів.")])
    avatar = FileField(
        "Аватар (PNG, JPG, WEBP, до 2 МБ)",
        validators=[
            FileAllowed(["png", "jpg", "jpeg", "webp"], "Дозволені лише файли PNG, JPG або WEBP."),
            FileSize(max_size=2 * 1024 * 1024, message="Розмір аватара не може перевищувати 2 МБ."),
        ],
    )
    remove_avatar = BooleanField("Прибрати поточний аватар")
    email_notifications = BooleanField("Надсилати сповіщення на email")
    submit = SubmitField("Зберегти")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not isinstance(self.avatar.data, FileStorage):
            self.avatar.data = None

    def validate_avatar(self, field):
        if field.data:
            try:
                check_image(field.data.stream)
            except InvalidImage as error:
                raise ValidationError(str(error)) from error

from flask_wtf import FlaskForm
from sqlalchemy import func
from wtforms import BooleanField, PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Regexp, ValidationError

from app import db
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

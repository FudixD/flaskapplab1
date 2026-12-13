from flask_wtf import FlaskForm
from wtforms import StringField, SelectField, TextAreaField, SubmitField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, Email, Length, Optional, Regexp

SUBJECT_CHOICES = [
    ("", "Оберіть тему..."),
    ("cooperation", "Співпраця"),
    ("project", "Навчальний проєкт"),
    ("question", "Запитання"),
    ("feedback", "Відгук"),
    ("other", "Інше"),
]


class ContactForm(FlaskForm):
    name = StringField(
        "Ім'я",
        validators=[
            DataRequired(message="Вкажіть ім'я."),
            Length(min=4, max=10, message="Ім'я має містити від 4 до 10 символів."),
        ],
    )
    email = StringField(
        "Email",
        validators=[
            DataRequired(message="Вкажіть email."),
            Email(message="Некоректна адреса електронної пошти."),
        ],
    )
    phone = StringField(
        "Телефон",
        validators=[
            Optional(),
            Regexp(r"^\+380\d{9}$", message="Телефон має бути у форматі +380XXXXXXXXX."),
        ],
    )
    subject = SelectField(
        "Тема",
        choices=[SelectChoice(value, label) for value, label in SUBJECT_CHOICES],
        validators=[DataRequired(message="Оберіть тему звернення.")],
    )
    message = TextAreaField(
        "Повідомлення",
        render_kw={"rows": 4},
        validators=[
            DataRequired(message="Напишіть повідомлення."),
            Length(max=500, message="Повідомлення не може бути довшим за 500 символів."),
        ],
    )
    submit = SubmitField("Надіслати повідомлення")

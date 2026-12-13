import logging
import os

from flask import request, redirect, url_for, render_template, flash
from . import app
from .forms import ContactForm, SUBJECT_CHOICES

LOG_DIR = os.path.join(os.path.dirname(app.root_path), "logs")
os.makedirs(LOG_DIR, exist_ok=True)

contact_logger = logging.getLogger("contacts")
contact_logger.setLevel(logging.INFO)
if not contact_logger.handlers:
    _handler = logging.FileHandler(os.path.join(LOG_DIR, "contacts.log"), encoding="utf-8")
    _handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    contact_logger.addHandler(_handler)


@app.route("/")
def resume():
    return render_template("resume.html", title="Резюме: Марк Ткачук")


@app.route("/contacts", methods=["GET", "POST"])
@app.route("/contact", methods=["GET", "POST"])
def contacts():
    form = ContactForm()

    if form.validate_on_submit():
        subject = dict(SUBJECT_CHOICES).get(form.subject.data, form.subject.data)
        try:
            contact_logger.info(
                "name=%s | email=%s | phone=%s | subject=%s | message=%s",
                form.name.data,
                form.email.data,
                form.phone.data or "-",
                subject,
                form.message.data.replace("\n", " "),
            )
        except Exception:
            flash("Не вдалося зберегти повідомлення. Спробуйте пізніше.", "danger")
            return redirect(url_for("contacts"))

        flash(f"Дякуємо, {form.name.data}! Ваше повідомлення успішно надіслано.", "success")
        return redirect(url_for("contacts"))

    if request.method == "POST":
        flash("Повідомлення не надіслано: виправте помилки у формі.", "danger")

    return render_template("contacts.html", form=form, title="Контакти: Марк Ткачук")


@app.route("/homepage")
def home():
    agent = request.user_agent
    return render_template("homepage.html", agent=agent, title="Головна сторінка")

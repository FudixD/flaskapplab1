import logging
import os

from flask import Blueprint, current_app, flash, redirect, render_template, request, send_from_directory, url_for

from .forms import ContactForm, SUBJECT_CHOICES
from .posts.queries import paginate, search_posts, search_users

main_bp = Blueprint("main", __name__)


def _contact_logger():
    log_dir = current_app.config["LOG_DIR"]
    log_path = os.path.join(log_dir, "contacts.log")
    logger = logging.getLogger("contacts")
    logger.setLevel(logging.INFO)
    if not any(getattr(h, "baseFilename", None) == os.path.abspath(log_path) for h in logger.handlers):
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            handler.close()
        os.makedirs(log_dir, exist_ok=True)
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
        logger.addHandler(handler)
    return logger


@main_bp.route("/")
def resume():
    return render_template("resume.html", title="Резюме: Марк Ткачук")


@main_bp.route("/contacts", methods=["GET", "POST"])
@main_bp.route("/contact", methods=["GET", "POST"])
def contacts():
    form = ContactForm()

    if form.validate_on_submit():
        subject = dict(SUBJECT_CHOICES).get(form.subject.data, form.subject.data)
        try:
            _contact_logger().info(
                "name=%s | email=%s | phone=%s | subject=%s | message=%s",
                form.name.data,
                form.email.data,
                form.phone.data or "-",
                subject,
                form.message.data.replace("\n", " "),
            )
        except Exception:
            flash("Не вдалося зберегти повідомлення. Спробуйте пізніше.", "danger")
            return redirect(url_for("main.contacts"))

        flash(f"Дякуємо, {form.name.data}! Ваше повідомлення успішно надіслано.", "success")
        return redirect(url_for("main.contacts"))

    if request.method == "POST":
        flash("Повідомлення не надіслано: виправте помилки у формі.", "danger")

    return render_template("contacts.html", form=form, title="Контакти: Марк Ткачук")


@main_bp.route("/homepage")
def home():
    agent = request.user_agent
    return render_template("homepage.html", agent=agent, title="Головна сторінка")


@main_bp.route("/uploads/<path:name>")
def uploads(name):
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], name, max_age=3600)


@main_bp.route("/search")
def search():
    query = request.args.get("q", "").strip()[:100]
    kind = "users" if request.args.get("type") == "users" else "posts"
    page = None
    if query and kind == "users":
        page = paginate(search_users(query), current_app.config["USERS_PER_PAGE"])
    elif query:
        page = paginate(search_posts(query))
    return render_template("search.html", q=query, kind=kind, page=page, title="Пошук")

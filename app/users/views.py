from flask import flash, make_response, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func

from app import db
from . import users_bp
from .forms import LoginForm, RegistrationForm
from .models import User

COLOR_SCHEMES = ("light", "dark")
THEME_COOKIE = "color_scheme"
THEME_COOKIE_MAX_AGE = 60 * 60 * 24 * 365


def _safe_next_url():
    target = request.args.get("next", "")
    if target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return None


@users_bp.route("/hi/<string:name>")
def greetings(name):
    name = name.upper()
    age = request.args.get("age", None, int)
    return render_template("users/hi.html", name=name, age=age, title="Greeting Page")


@users_bp.route("/admin")
def admin():
    to_url = url_for("users.greetings", name="administrator", age=45, _external=True)
    print(to_url)
    return redirect(to_url)


@users_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("users.account"))

    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(
            username=form.username.data,
            email=form.email.data.lower(),
            password=User.hash_password(form.password.data),
        )
        db.session.add(user)
        db.session.commit()
        flash(f"Акаунт для {user.username} створено! Тепер увійдіть.", "success")
        return redirect(url_for("users.login"))

    return render_template("users/register.html", form=form, title="Реєстрація")


@users_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("users.account"))

    form = LoginForm()
    if form.validate_on_submit():
        stmt = db.select(User).where(func.lower(User.email) == form.email.data.lower())
        user = db.session.scalar(stmt)
        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember.data)
            flash(f"Ви успішно увійшли як {user.username}!", "success")
            return redirect(_safe_next_url() or url_for("users.account"))
        flash("Невірний email або пароль.", "danger")

    return render_template("users/login.html", form=form, title="Вхід")


@users_bp.route("/account")
@login_required
def account():
    return render_template("users/account.html", user=current_user, title="Мій акаунт")


@users_bp.route("/list")
@login_required
def list_users():
    users = db.session.scalars(db.select(User).order_by(User.id)).all()
    return render_template("users/users.html", users=users, title="Користувачі")


@users_bp.route("/profile")
@login_required
def profile():
    theme = request.cookies.get(THEME_COOKIE, "light")
    if theme not in COLOR_SCHEMES:
        theme = "light"
    return render_template(
        "users/profile.html",
        title="Профіль",
        username=current_user.username,
        cookies=request.cookies,
        theme=theme,
    )


@users_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("Ви вийшли з системи.", "info")
    return redirect(url_for("users.login"))


@users_bp.route("/cookies/add", methods=["POST"])
@login_required
def add_cookie():
    key = request.form.get("key", "").strip()
    value = request.form.get("value", "")
    max_age_raw = request.form.get("max_age", "").strip()

    if not key:
        flash("Ключ кукі не може бути порожнім.", "warning")
        return redirect(url_for("users.profile"))

    max_age = None
    if max_age_raw:
        try:
            max_age = int(max_age_raw)
            if max_age <= 0:
                raise ValueError
        except ValueError:
            flash("Термін дії має бути додатним цілим числом (секунди).", "warning")
            return redirect(url_for("users.profile"))

    response = make_response(redirect(url_for("users.profile")))
    response.set_cookie(key, value, max_age=max_age)
    flash(f"Кукі «{key}» успішно додано.", "success")
    return response


@users_bp.route("/cookies/delete", methods=["POST"])
@login_required
def delete_cookie():
    key = request.form.get("key", "").strip()
    response = make_response(redirect(url_for("users.profile")))

    if not key or key not in request.cookies:
        flash(f"Кукі з ключем «{key}» не знайдено.", "warning")
        return response
    if key == "session":
        flash("Кукі сесії видаляти не можна — для виходу натисніть «Вийти».", "warning")
        return response

    response.delete_cookie(key)
    flash(f"Кукі «{key}» видалено.", "success")
    return response


@users_bp.route("/cookies/delete_all", methods=["POST"])
@login_required
def delete_all_cookies():
    response = make_response(redirect(url_for("users.profile")))
    removed = 0
    for key in request.cookies:
        if key == "session":
            continue
        response.delete_cookie(key)
        removed += 1
    flash(f"Видалено всі кукі (крім сесії): {removed} шт.", "success")
    return response


@users_bp.route("/theme/<string:scheme>")
@login_required
def set_theme(scheme):
    if scheme not in COLOR_SCHEMES:
        flash("Невідома кольорова схема.", "warning")
        return redirect(url_for("users.profile"))

    response = make_response(redirect(url_for("users.profile")))
    response.set_cookie(THEME_COOKIE, scheme, max_age=THEME_COOKIE_MAX_AGE)
    flash("Кольорову схему змінено на " + ("темну" if scheme == "dark" else "світлу") + ".", "info")
    return response

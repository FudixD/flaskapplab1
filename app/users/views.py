from functools import wraps

from flask import request, redirect, url_for, render_template, session, flash, make_response
from . import users_bp

USERS = {
    "admin": "admin123",
    "user1": "password1",
}

COLOR_SCHEMES = ("light", "dark")
THEME_COOKIE = "color_scheme"
THEME_COOKIE_MAX_AGE = 60 * 60 * 24 * 365


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "username" not in session:
            flash("Спершу увійдіть у систему!", "danger")
            return redirect(url_for("users.login"))
        return view(*args, **kwargs)
    return wrapper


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


@users_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if USERS.get(username) == password and username:
            session["username"] = username
            flash(f"Ви успішно увійшли як {username}!", "success")
            return redirect(url_for("users.profile"))

        flash("Невірні дані! Спробуйте ще раз.", "danger")
        return redirect(url_for("users.login"))

    if "username" in session:
        return redirect(url_for("users.profile"))
    return render_template("users/login.html", title="Вхід")


@users_bp.route("/profile")
@login_required
def profile():
    theme = request.cookies.get(THEME_COOKIE, "light")
    if theme not in COLOR_SCHEMES:
        theme = "light"
    return render_template(
        "users/profile.html",
        title="Профіль",
        username=session["username"],
        cookies=request.cookies,
        theme=theme,
    )


@users_bp.route("/logout", methods=["POST"])
def logout():
    session.pop("username", None)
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

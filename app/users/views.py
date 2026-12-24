from flask import abort, current_app, flash, make_response, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func

from app import db
from app.images import delete_image, save_image
from app.posts.models import Post
from app.posts.queries import paginate, visible_posts
from . import users_bp
from .forms import LoginForm, ProfileForm, RegistrationForm
from .models import Notification, User, follows

COLOR_SCHEMES = ("light", "dark")
AVATAR_SIZE = 256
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
            if user.is_blocked:
                flash("Ваш акаунт заблоковано адміністратором.", "danger")
                return redirect(url_for("users.login"))
            login_user(user, remember=form.remember.data)
            flash(f"Ви успішно увійшли як {user.username}!", "success")
            return redirect(_safe_next_url() or url_for("users.account"))
        flash("Невірний email або пароль.", "danger")

    return render_template("users/login.html", form=form, title="Вхід")


@users_bp.route("/account")
@login_required
def account():
    return render_template("users/account.html", user=current_user, title="Мій акаунт")


@users_bp.route("/account/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    profile = current_user.profile
    form = ProfileForm(obj=profile)

    if form.validate_on_submit():
        old_avatar = profile.avatar
        if form.avatar.data:
            profile.avatar = save_image(form.avatar.data.stream, "avatars", AVATAR_SIZE, square=True)
        elif form.remove_avatar.data:
            profile.avatar = None
        profile.bio = form.bio.data.strip()
        profile.location = form.location.data.strip()
        profile.email_notifications = form.email_notifications.data
        db.session.commit()
        if old_avatar != profile.avatar:
            delete_image(old_avatar)
        flash("Профіль оновлено.", "success")
        return redirect(url_for("users.public_profile", username=current_user.username))

    return render_template("users/edit_profile.html", form=form, title="Редагування профілю")


def _public_user(username):
    user = db.first_or_404(db.select(User).filter_by(username=username))
    if user.is_blocked and not (current_user.is_authenticated and current_user.is_admin):
        abort(404)
    return user


def _count_follows(column, user):
    return db.session.scalar(db.select(func.count()).select_from(follows).where(column == user.id))


@users_bp.route("/u/<string:username>")
def public_profile(username):
    user = _public_user(username)
    if current_user.is_authenticated:
        db.session.execute(
            db.update(Notification)
            .where(
                Notification.user_id == current_user.id,
                Notification.actor_id == user.id,
                Notification.kind == "follow",
            )
            .values(is_read=True)
        )
        db.session.commit()
    return render_template(
        "users/public_profile.html",
        user=user,
        page=paginate(visible_posts().where(Post.user_id == user.id)),
        followers=_count_follows(follows.c.followed_id, user),
        following=_count_follows(follows.c.follower_id, user),
        title=user.username,
    )


@users_bp.route("/u/<string:username>/<any(followers, following):kind>")
def user_follows(username, kind):
    user = _public_user(username)
    if kind == "followers":
        stmt = db.select(User).join(follows, follows.c.follower_id == User.id).where(follows.c.followed_id == user.id)
    else:
        stmt = db.select(User).join(follows, follows.c.followed_id == User.id).where(follows.c.follower_id == user.id)
    stmt = stmt.where(User.is_blocked.is_(False)).order_by(User.username)
    heading = "Підписники" if kind == "followers" else "Підписки"
    return render_template(
        "users/follows.html", user=user, heading=heading,
        page=paginate(stmt, current_app.config["USERS_PER_PAGE"]), title=f"{heading}: {user.username}"
    )


@users_bp.route("/notifications", methods=["GET", "POST"])
@login_required
def notifications():
    if request.method == "POST":
        db.session.execute(
            db.update(Notification).where(Notification.user_id == current_user.id).values(is_read=True)
        )
        db.session.commit()
        return redirect(url_for("users.notifications"))
    stmt = db.select(Notification).filter_by(user_id=current_user.id).order_by(Notification.id.desc())
    return render_template("users/notifications.html", page=paginate(stmt, 20), title="Сповіщення")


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

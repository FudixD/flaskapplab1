import logging
import os
import sqlite3
from logging.handlers import RotatingFileHandler

import click
from flask import Flask, jsonify, render_template, request
from flask_bcrypt import Bcrypt
from flask_login import LoginManager
from flask_mail import Mail
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect
from flask_wtf.csrf import CSRFError
from sqlalchemy import MetaData, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase

from .config import config


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={
        "ix": "ix_%(column_0_label)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    })


db = SQLAlchemy(model_class=Base)
migrate = Migrate()
csrf = CSRFProtect()
bcrypt = Bcrypt()
mail = Mail()
login_manager = LoginManager()
login_manager.login_view = "users.login"
login_manager.login_message = "Спершу увійдіть у систему!"
login_manager.login_message_category = "warning"

ERRORS = {
    400: ("Некоректний запит", "Сервер не зміг обробити запит. Оновіть сторінку і спробуйте ще раз."),
    403: ("Доступ заборонено", "У вас немає прав на цю дію."),
    500: ("Помилка сервера", "Щось пішло не так. Спробуйте пізніше."),
}


@event.listens_for(Engine, "connect")
def add_unicode_lower(connection, record):
    if isinstance(connection, sqlite3.Connection):
        connection.create_function(
            "lower", 1, lambda value: value.lower() if isinstance(value, str) else value, deterministic=True
        )


def _is_api():
    return request.path.startswith("/api/")


def _setup_logging(app):
    if app.testing:
        return
    os.makedirs(app.config["LOG_DIR"], exist_ok=True)
    handler = RotatingFileHandler(
        os.path.join(app.config["LOG_DIR"], "app.log"), maxBytes=1_000_000, backupCount=3, encoding="utf-8", delay=True
    )
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    app.logger.addHandler(handler)
    app.logger.setLevel(logging.INFO)


def _register_errors(app):
    def show_error(code):
        title, text = ERRORS[code]
        if _is_api():
            return jsonify(error=title), code
        return render_template("error.html", code=code, text=text, title=title), code

    @app.errorhandler(404)
    def page_not_found(error):
        if _is_api():
            return jsonify(error="Не знайдено"), 404
        return render_template("404.html", title="Сторінку не знайдено"), 404

    @app.errorhandler(405)
    def method_not_allowed(error):
        return (jsonify(error="Метод не дозволено"), 405) if _is_api() else error

    @app.errorhandler(400)
    @app.errorhandler(CSRFError)
    def bad_request(error):
        return show_error(400)

    @app.errorhandler(403)
    def forbidden(error):
        return show_error(403)

    @app.errorhandler(500)
    def server_error(error):
        db.session.rollback()
        return show_error(500)


def _register_commands(app):
    @app.cli.command("make-admin")
    @click.argument("email")
    def make_admin(email):
        from .users.models import User

        user = db.session.scalar(db.select(User).where(db.func.lower(User.email) == email.lower()))
        if user is None:
            raise click.ClickException("Користувача з таким email немає.")
        user.role = "admin"
        db.session.commit()
        click.echo(f"{user.username} тепер адміністратор.")


def create_app(config_name=None):
    config_name = config_name or os.environ.get("FLASK_CONFIG", "default")

    app = Flask(__name__)
    app.config.from_object(config[config_name])

    if config_name == "production" and not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY must be set in production")

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    bcrypt.init_app(app)
    mail.init_app(app)
    login_manager.init_app(app)

    from .views import main_bp
    from .users import users_bp
    from .products import products_bp
    from .posts import post_bp
    from .api import api_bp
    from .admin import admin_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(users_bp, url_prefix="/users")
    app.register_blueprint(products_bp, url_prefix="/product")
    app.register_blueprint(post_bp, url_prefix="/post")
    app.register_blueprint(api_bp, url_prefix="/api/v1")
    app.register_blueprint(admin_bp, url_prefix="/admin")

    from .html import rich
    from .notifications import TEXTS, notification_url
    from .posts.queries import reactions

    app.add_template_filter(rich, "rich")
    app.jinja_env.globals.update(
        reactions=reactions, notification_url=notification_url, NOTIFICATION_TEXTS=TEXTS
    )

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    _setup_logging(app)
    _register_errors(app)
    _register_commands(app)

    return app

from flask import Flask
from flask_wtf import CSRFProtect

app = Flask(__name__)
app.config.from_pyfile("../config.py")

csrf = CSRFProtect(app)

from . import views

from .users import users_bp
from .products import products_bp

app.register_blueprint(users_bp, url_prefix="/users")
app.register_blueprint(products_bp, url_prefix="/product")

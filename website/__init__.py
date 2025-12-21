import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

db = SQLAlchemy()


def create_app():
    app = Flask(__name__)

    # basic app config
    app.config['SECRET_KEY'] = 'your-secret-key-here'

    # 🔹 MySQL connection string
    # change USER, PASSWORD and DB NAME to match your MySQL
    app.config["SQLALCHEMY_DATABASE_URI"] = (
        "mysql+pymysql://root:root@localhost/event_management"
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))

    # folder: website/static/uploads
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)

    app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB max file size

    db.init_app(app)
    # --- NEW: upload settings ---
    upload_folder = os.path.join(app.root_path, 'static', 'uploads')
    os.makedirs(upload_folder, exist_ok=True)

    app.config['UPLOAD_FOLDER'] = upload_folder
    app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024  # 2 MB

    # blueprints
    from .views import views
    from .auth import auth

    app.register_blueprint(views, url_prefix='/')
    app.register_blueprint(auth, url_prefix='/')

    # models (import so SQLAlchemy knows the tables)
    from .models import User  # later: Event, Booking etc.

    # create tables in MySQL if not exist
    create_database(app)

    # login manager
    login_manager = LoginManager()
    login_manager.login_view = 'auth.login'
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(id):
        return User.query.get(int(id))

    return app


def create_database(app):
    # For MySQL, no file to check – just ensure tables
    with app.app_context():
        db.create_all()
    print("Ensured tables exist in MySQL!")

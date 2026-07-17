import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect


# -------------------------------------------------
# Project paths and environment variables
# -------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"

load_dotenv(
    dotenv_path=ENV_FILE,
    override=True,
)


# -------------------------------------------------
# Flask extensions
# Create each extension only once
# -------------------------------------------------

db = SQLAlchemy()
login_manager = LoginManager()
migrate = Migrate()
csrf = CSRFProtect()


def create_app():
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )

    # -------------------------------------------------
    # Folder paths
    # -------------------------------------------------

    default_upload_folder = os.path.join(
        app.root_path,
        "uploads",
    )

    upload_folder = os.getenv(
        "UPLOAD_FOLDER",
        default_upload_folder,
    )

    profile_upload_folder = os.path.join(
        upload_folder,
        "profiles",
    )

    os.makedirs(
        upload_folder,
        exist_ok=True,
    )

    os.makedirs(
        profile_upload_folder,
        exist_ok=True,
    )

    # -------------------------------------------------
    # Secret key
    # -------------------------------------------------

    secret_key = os.getenv("SECRET_KEY")

    if not secret_key:
        secret_key = "development-secret-key-change-this"

    app.config["SECRET_KEY"] = secret_key

    # -------------------------------------------------
    # Database configuration
    # -------------------------------------------------

    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        database_url = (
            "mysql+pymysql://root:"
            "MySQL%40123@localhost/CampusFlowAI"
        )

    # Some hosting platforms provide mysql:// instead
    # of mysql+pymysql://.
    if database_url.startswith("mysql://"):
        database_url = database_url.replace(
            "mysql://",
            "mysql+pymysql://",
            1,
        )

    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    # -------------------------------------------------
    # Upload configuration
    # -------------------------------------------------

    app.config["UPLOAD_FOLDER"] = upload_folder

    app.config["PROFILE_UPLOAD_FOLDER"] = (
        profile_upload_folder
    )

    app.config["MAX_CONTENT_LENGTH"] = (
        10 * 1024 * 1024
    )

    # -------------------------------------------------
    # CSRF configuration
    # -------------------------------------------------

    app.config["WTF_CSRF_ENABLED"] = True
    app.config["WTF_CSRF_TIME_LIMIT"] = None
    app.config["WTF_CSRF_SSL_STRICT"] = False

    # -------------------------------------------------
    # Initialize extensions
    # -------------------------------------------------

    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    # -------------------------------------------------
    # Login configuration
    # -------------------------------------------------

    login_manager.login_view = "auth.login"

    login_manager.login_message = (
        "Please log in to access this page."
    )

    login_manager.login_message_category = "warning"

    # -------------------------------------------------
    # Import models
    # -------------------------------------------------

    from app.models.user import User
    from app.models.application import Application
    from app.models.review import Review
    from app.models.notification import Notification

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(
                User,
                int(user_id),
            )
        except (TypeError, ValueError):
            return None

    # -------------------------------------------------
    # Register blueprints
    # -------------------------------------------------

    from app.routes.main import main
    from app.auth import auth
    from app.student import student
    from app.junior import junior
    from app.superintendent import superintendent
    from app.dean import dean
    from app.director import director

    app.register_blueprint(main)
    app.register_blueprint(auth)
    app.register_blueprint(student)
    app.register_blueprint(junior)
    app.register_blueprint(superintendent)
    app.register_blueprint(dean)
    app.register_blueprint(director)

    # -------------------------------------------------
    # Create missing database tables
    # -------------------------------------------------

    with app.app_context():
        db.create_all()

    return app
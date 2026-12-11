import os
from flask import Flask, url_for as flask_url_for
from flask_login import LoginManager
from app.config import Config
from app.db import User

login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message_category = "info"


@login_manager.user_loader
def load_user(user_id):
    return User.get_by_id(int(user_id))


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    upload_root = app.config.get("UPLOAD_FOLDER") or os.path.join(app.root_path, "static", "uploads")
    app.config["UPLOAD_FOLDER"] = upload_root
    for folder in ("documents", "leases", "properties"):
        os.makedirs(os.path.join(upload_root, folder), exist_ok=True)

    login_manager.init_app(app)

    from app.routes.auth import auth_bp
    from app.routes.public import public_bp
    from app.routes.student import student_bp
    from app.routes.admin import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(public_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(admin_bp)
    from app.db import init_db_schema
    with app.app_context():
        init_db_schema()

    @app.context_processor
    def override_url_for():
        def smart_url_for(endpoint, **values):
            if endpoint == "static":
                filename = values.get("filename", "")
                if isinstance(filename, str) and filename.startswith(("http://", "https://")):
                    return filename
            return flask_url_for(endpoint, **values)

        return dict(url_for=smart_url_for)

    return app
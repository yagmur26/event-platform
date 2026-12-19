import os

from flask import Flask
from flask_login import current_user

from app.extensions import db, login_manager, migrate
from config import Config


def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)

    # Modelleri ve user_loader'ı yükle
    from app.models.favorite import Favorite
    from app.models.user import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    # Blueprint'leri kaydet
    from app.routes.admin import admin_bp
    from app.routes.auth import auth_bp
    from app.routes.events import events_bp
    from app.routes.main import main_bp
    from app.routes.payment import payment_bp
    from app.routes.user import user_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(events_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(payment_bp)
    app.register_blueprint(admin_bp)

    # Hata sayfalarını (403, 404, 500) kaydet
    from app.errors.handlers import register_error_handlers

    register_error_handlers(app)

    # Şablonlara favori etkinlik kimliklerini enjekte et
    @app.context_processor
    def inject_favorite_ids():
        if not current_user.is_authenticated:
            return {"favorite_ids": set()}

        ids = {
            event_id
            for (event_id,) in Favorite.query.filter_by(user_id=current_user.id)
            .with_entities(Favorite.event_id)
            .all()
        }
        return {"favorite_ids": ids}

    return app

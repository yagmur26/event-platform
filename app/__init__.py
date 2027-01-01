import os

from flask import Flask
from flask_login import current_user

from app.extensions import login_manager
from config import Config
from veritabani import baglan, tablolari_olustur


def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    # Gerekli klasörleri oluştur
    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # SQLite veritabanı klasörünü oluştur
    veritabani_klasoru = os.path.dirname(os.path.abspath(app.config["VERITABANI"]))
    os.makedirs(veritabani_klasoru, exist_ok=True)

    # Flask-Login'i başlat
    login_manager.init_app(app)

    # Veritabanı tablolarını oluştur
    with app.app_context():
        tablolari_olustur()

    # Kullanıcı modelini yükle
    from app.models.user import User

    @login_manager.user_loader
    def load_user(user_id):
        try:
            kullanici = User.id_ile_bul(int(user_id))

            if kullanici and kullanici.is_active:
                return kullanici

            return None

        except (ValueError, TypeError):
            return None

    # Blueprint'leri yükle
    from app.routes.admin import admin_bp
    from app.routes.auth import auth_bp
    from app.routes.events import events_bp
    from app.routes.main import main_bp
    from app.routes.payment import payment_bp
    from app.routes.user import user_bp

    # Blueprint'leri kaydet
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(events_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(payment_bp)
    app.register_blueprint(admin_bp)

    # Hata sayfalarını kaydet
    from app.errors.handlers import register_error_handlers

    register_error_handlers(app)

    # Favori etkinlik kimliklerini şablonlara gönder
    @app.context_processor
    def inject_favorite_ids():
        if not current_user.is_authenticated:
            return {"favorite_ids": set()}

        baglanti = baglan()

        try:
            kayitlar = baglanti.execute(
                """
                SELECT event_id
                FROM favorites
                WHERE user_id = ?
                """,
                (current_user.id,),
            ).fetchall()

            ids = {kayit["event_id"] for kayit in kayitlar}

            return {"favorite_ids": ids}

        finally:
            baglanti.close()

    return app

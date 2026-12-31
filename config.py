import os

from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-prod")
    VERITABANI = os.path.join(BASE_DIR, "instance", "event_platform.db")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "sqlite:///" + os.path.join(BASE_DIR, "instance", "event_platform.db"),
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "app", "static", "images")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # Maksimum 5 MB görsel yükleme


class TestConfig(Config):
    TESTING = True
    VERITABANI = os.path.join(BASE_DIR, "test.db")
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + VERITABANI
    WTF_CSRF_ENABLED = False
    SECRET_KEY = "test-secret-key"

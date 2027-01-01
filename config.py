import os

from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


class Config:
    SECRET_KEY = os.environ.get(
        "SECRET_KEY",
        "dev-secret-key-change-in-prod",
    )

    VERITABANI = os.environ.get(
        "VERITABANI_YOLU",
        os.path.join(BASE_DIR, "instance", "event_platform.db"),
    )

    UPLOAD_FOLDER = os.path.join(BASE_DIR, "app", "static", "images")

    MAX_CONTENT_LENGTH = 5 * 1024 * 1024


class TestConfig(Config):
    TESTING = True
    VERITABANI = os.path.join(BASE_DIR, "test.db")
    WTF_CSRF_ENABLED = False
    SECRET_KEY = "test-secret-key"

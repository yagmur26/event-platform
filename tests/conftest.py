from datetime import UTC, datetime, timedelta

import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.models import Category, Event, User
from config import TestConfig
from veritabani import baglan


@pytest.fixture
def app(tmp_path):
    """Her test için bağımsız bir veritabanı oluşturur."""

    class GeciciTestConfig(TestConfig):
        VERITABANI = str(tmp_path / "test.db")
        UPLOAD_FOLDER = str(tmp_path / "uploads")

    flask_app = create_app(GeciciTestConfig)

    with flask_app.app_context():
        yield flask_app


@pytest.fixture
def client(app):
    return app.test_client()


def _kullanici_olustur(ad, email, sifre, rol):
    baglanti = baglan()

    try:
        cursor = baglanti.execute(
            """
            INSERT INTO users (
                full_name,
                email,
                password_hash,
                role,
                is_active,
                created_at
            )
            VALUES (?, ?, ?, ?, 1, CURRENT_TIMESTAMP)
            """,
            (
                ad,
                email,
                generate_password_hash(sifre),
                rol,
            ),
        )

        baglanti.commit()
        kullanici_id = cursor.lastrowid

    finally:
        baglanti.close()

    return User.id_ile_bul(kullanici_id)


@pytest.fixture
def sample_user(app):
    return _kullanici_olustur(
        "Test Kullanıcı",
        "user@example.com",
        "Test1234!",
        "user",
    )


@pytest.fixture
def admin_user(app):
    return _kullanici_olustur(
        "Admin Kullanıcı",
        "admin@example.com",
        "Admin1234!",
        "admin",
    )


@pytest.fixture
def sample_category(app):
    baglanti = baglan()

    try:
        cursor = baglanti.execute(
            """
            INSERT INTO categories (
                name,
                description,
                icon,
                created_at
            )
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            """,
            (
                "Genel",
                "Genel etkinlik kategorisi",
                "calendar",
            ),
        )

        baglanti.commit()
        kategori_id = cursor.lastrowid

    finally:
        baglanti.close()

    return Category.id_ile_bul(kategori_id)


@pytest.fixture
def sample_event(app, sample_category):
    etkinlik_tarihi = datetime.now(UTC) + timedelta(days=7)

    baglanti = baglan()

    try:
        cursor = baglanti.execute(
            """
            INSERT INTO events (
                title,
                description,
                location,
                event_date,
                capacity,
                price,
                seating_type,
                is_published,
                is_featured,
                category_id,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """,
            (
                "Örnek Etkinlik",
                "Örnek etkinlik açıklaması",
                "Antalya",
                etkinlik_tarihi.isoformat(),
                100,
                150.0,
                "seated",
                1,
                0,
                sample_category.id,
            ),
        )

        baglanti.commit()
        etkinlik_id = cursor.lastrowid

    finally:
        baglanti.close()

    return Event.id_ile_bul(etkinlik_id)

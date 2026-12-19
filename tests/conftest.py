from datetime import UTC, datetime, timedelta

import pytest

from app import create_app
from app.extensions import db
from app.models import Category, Event, User
from config import TestConfig


@pytest.fixture
def app():
    flask_app = create_app(TestConfig)
    flask_app.config.update(TESTING=True)

    with flask_app.app_context():
        db.create_all()
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def sample_user(app):
    user = User(
        full_name="Test Kullanıcı",
        email="user@example.com",
        role="user",
        is_active=True,
    )
    user.set_password("Test1234!")
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture
def admin_user(app):
    user = User(
        full_name="Admin Kullanıcı",
        email="admin@example.com",
        role="admin",
        is_active=True,
    )
    user.set_password("Admin1234!")
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture
def sample_category(app):
    category = Category(name="Genel", description="Genel etkinlik kategorisi")
    db.session.add(category)
    db.session.commit()
    return category


@pytest.fixture
def sample_event(app, sample_category):
    event = Event(
        title="Örnek Etkinlik",
        description="Örnek etkinlik açıklaması",
        location="Antalya",
        event_date=datetime.now(UTC) + timedelta(days=7),
        capacity=100,
        price=150.0,
        seating_type="seated",
        is_published=True,
        is_featured=False,
        category_id=sample_category.id,
    )
    db.session.add(event)
    db.session.commit()
    return event

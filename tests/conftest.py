from datetime import UTC, datetime, timedelta

import pytest

from app import create_app
from app.extensions import db
from app.models import Category, Event, User
from config import TestConfig


@pytest.fixture
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def sample_user(app):
    user = User(full_name="Test Kullanıcı", email="user@example.com", role="user")
    user.set_password("Test1234!")
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture
def admin_user(app):
    admin = User(full_name="Sistem Yöneticisi", email="admin@example.com", role="admin")
    admin.set_password("Admin1234!")
    db.session.add(admin)
    db.session.commit()
    return admin


@pytest.fixture
def sample_category(app):
    category = Category(
        name="Yazılım ve Teknoloji", description="Teknik seminer ve atölyeler"
    )
    db.session.add(category)
    db.session.commit()
    return category


@pytest.fixture
def sample_event(app, sample_category):
    event = Event(
        title="Flask ile Yazılım Testi Atölyesi",
        description="Pytest ve branch coverage uygulamalı eğitimi.",
        event_date=datetime.now(UTC).replace(tzinfo=None) + timedelta(days=7),
        location="Mühendislik Fakültesi Konferans Salonu",
        capacity=50,
        price=0.0,
        is_published=True,
        is_featured=True,
        category_id=sample_category.id,
    )
    db.session.add(event)
    db.session.commit()
    return event

from datetime import UTC, datetime, timedelta

from app.extensions import db
from app.models.category import Category
from app.models.event import Event
from app.models.favorite import Favorite
from app.models.user import User


def _kullanici_olustur(
    email: str = "test@example.com",
    password: str = "secret123",
    full_name: str = "Test Kullanıcı",
) -> User:
    user = User(email=email, full_name=full_name)
    if hasattr(user, "set_password"):
        user.set_password(password)
    else:
        user.password_hash = password
    db.session.add(user)
    db.session.commit()
    return user


def _kategori_olustur(name: str = "Genel") -> Category:
    category = Category.query.filter_by(name=name).first()
    if category is None:
        category = Category(name=name)
        db.session.add(category)
        db.session.commit()
    return category


def _etkinlik_olustur(title: str = "Konser Etkinliği") -> Event:
    category = _kategori_olustur()
    event_kwargs = {
        "title": title,
        "description": f"{title} açıklaması",
        "location": "Antalya",
        "price": 150.0,
        "category_id": category.id,
    }
    target_dt = datetime.now(UTC) + timedelta(days=7)

    for attr in ("event_date", "start_date", "starts_at", "datetime"):
        if hasattr(Event, attr) and not isinstance(getattr(Event, attr), property):
            event_kwargs[attr] = target_dt
            break

    if hasattr(Event, "capacity"):
        event_kwargs["capacity"] = 100

    if hasattr(Event, "is_published"):
        event_kwargs["is_published"] = True

    event = Event(**event_kwargs)
    db.session.add(event)
    db.session.commit()
    return event


def _giris_yap(client, email: str = "test@example.com", password: str = "secret123"):
    return client.post(
        "/auth/giris",
        data={"email": email, "sifre": password},
        follow_redirects=False,
    )


def test_misafir_favori_degistirme_giris_sayfasina_yonlendirir(app, client):
    with app.app_context():
        event = _etkinlik_olustur()
        event_id = event.id

    response = client.post(f"/user/favori/{event_id}", follow_redirects=False)

    assert response.status_code == 302
    location = response.headers["Location"].lower()
    assert "/auth/" in location
    assert "next=" in location

    with app.app_context():
        assert Favorite.query.filter_by(event_id=event_id).count() == 0


def test_giris_yapmis_kullanici_favori_ekler_ve_cikarir(app, client):
    with app.app_context():
        user = _kullanici_olustur()
        event = _etkinlik_olustur("Tiyatro Gecesi")
        user_id = user.id
        event_id = event.id

    login_res = _giris_yap(client)
    assert login_res.status_code == 302
    assert "/auth" not in login_res.headers.get("Location", "")

    res_add = client.post(f"/user/favori/{event_id}", follow_redirects=False)
    assert res_add.status_code == 302
    with app.app_context():
        assert Favorite.query.filter_by(user_id=user_id, event_id=event_id).count() == 1

    res_remove = client.post(f"/user/favori/{event_id}", follow_redirects=False)
    assert res_remove.status_code == 302
    with app.app_context():
        assert Favorite.query.filter_by(user_id=user_id, event_id=event_id).count() == 0


def test_favoriler_sayfasi_eklenen_etkinligi_listeler(app, client):
    with app.app_context():
        _kullanici_olustur()
        event = _etkinlik_olustur("Açık Hava Festivali")
        event_id = event.id

    login_res = _giris_yap(client)
    assert login_res.status_code == 302
    assert "/auth" not in login_res.headers.get("Location", "")

    toggle_res = client.post(f"/user/favori/{event_id}", follow_redirects=False)
    assert toggle_res.status_code == 302

    response = client.get("/user/favoriler")
    assert response.status_code == 200
    assert "Açık Hava Festivali".encode() in response.data

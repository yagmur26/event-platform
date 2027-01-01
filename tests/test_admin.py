from datetime import datetime, timedelta

from flask import session
from flask_login import login_user
from werkzeug.security import generate_password_hash

from app.models.event import TURKIYE_SAATI, Event
from app.models.registration import Registration
from app.models.user import User
from veritabani import baglan


def _test_tarihi(gun):
    return (datetime.now(TURKIYE_SAATI) + timedelta(days=gun)).strftime(
        "%Y-%m-%dT%H:%M"
    )


def _sorgula(sorgu, parametreler=()):
    baglanti = baglan()

    try:
        return baglanti.execute(sorgu, parametreler).fetchone()

    finally:
        baglanti.close()


def _kaydet(sorgu, parametreler=()):
    baglanti = baglan()

    try:
        cursor = baglanti.execute(sorgu, parametreler)
        baglanti.commit()
        return cursor.lastrowid

    finally:
        baglanti.close()


def _kullanici_olustur(ad, email, is_admin=False):
    kullanici_id = _kaydet(
        """
        INSERT INTO users (
            full_name, email, password_hash,
            role, is_active, created_at
        )
        VALUES (?, ?, ?, ?, 1, CURRENT_TIMESTAMP)
        """,
        (
            ad,
            email,
            generate_password_hash("Test1234!"),
            "admin" if is_admin else "user",
        ),
    )

    return User.id_ile_bul(kullanici_id)


def _login_user(client, email, is_admin=False):
    user = _kullanici_olustur(
        "Test Kullanıcısı",
        email,
        is_admin,
    )

    with client.application.test_request_context():
        login_user(user)

        oturum_bilgileri = dict(session)

        with client.session_transaction() as sess:
            sess.update(oturum_bilgileri)

    return user


def _kategori_olustur(ad):
    return _kaydet(
        """
        INSERT INTO categories (name, icon, created_at)
        VALUES (?, 'calendar', CURRENT_TIMESTAMP)
        """,
        (ad,),
    )


def test_admin_requires_admin_role(client):
    """Yetkisiz kullanıcıların admin paneline erişimini test eder."""

    protected_routes = [
        "/admin/",
        "/admin/events",
        "/admin/categories",
        "/admin/users",
    ]

    for route in protected_routes:
        res_anon = client.get(route)
        assert res_anon.status_code == 403

    _login_user(client, "normal@example.com")

    for route in protected_routes:
        res_normal = client.get(route)
        assert res_normal.status_code == 403


def test_admin_dashboard_and_categories_crud(client):
    """Admin panelini, kategori eklemeyi ve silmeyi test eder."""

    _login_user(client, "admin@example.com", is_admin=True)

    res_dash = client.get("/admin/")

    assert res_dash.status_code == 200
    assert "Genel Bakış" in res_dash.get_data(as_text=True)

    assert client.get("/admin/categories").status_code == 200

    res_add = client.post(
        "/admin/categories",
        data={"name": "Stand-up"},
        follow_redirects=True,
    )

    assert res_add.status_code == 200
    assert "Stand-up" in res_add.get_data(as_text=True)

    cat = _sorgula(
        "SELECT * FROM categories WHERE name = ?",
        ("Stand-up",),
    )

    assert cat is not None

    res_del = client.post(
        f"/admin/categories/delete/{cat['id']}",
        follow_redirects=True,
    )

    assert res_del.status_code == 200

    assert (
        _sorgula(
            "SELECT * FROM categories WHERE name = ?",
            ("Stand-up",),
        )
        is None
    )


def test_admin_categories_edge_cases(client):
    """Kategori işlemlerindeki sınır durumlarını test eder."""

    _login_user(
        client,
        "admin_cat_edge@example.com",
        is_admin=True,
    )

    res_empty = client.post(
        "/admin/categories",
        data={"name": "  "},
        follow_redirects=True,
    )

    assert res_empty.status_code == 200
    assert "Kategori adı boş olamaz." in res_empty.get_data(as_text=True)

    assert _sorgula("SELECT COUNT(*) FROM categories")[0] == 0

    client.post(
        "/admin/categories",
        data={"name": "Tiyatro"},
        follow_redirects=True,
    )

    res_dup = client.post(
        "/admin/categories",
        data={"name": "Tiyatro"},
        follow_redirects=True,
    )

    assert res_dup.status_code == 200
    assert "Bu kategori zaten mevcut." in res_dup.get_data(as_text=True)

    assert _sorgula("SELECT COUNT(*) FROM categories")[0] == 1

    res_missing = client.post(
        "/admin/categories/delete/9999",
        follow_redirects=True,
    )

    assert res_missing.status_code == 200


def test_admin_events_create_and_delete(client):
    """Etkinlik oluşturma ve silme işlemlerini test eder."""

    _login_user(client, "admin2@example.com", is_admin=True)

    kategori_id = _kategori_olustur("Konser")

    assert client.get("/admin/events").status_code == 200

    res_invalid = client.post(
        "/admin/events",
        data={"title": ""},
        follow_redirects=True,
    )

    assert res_invalid.status_code == 200
    assert _sorgula("SELECT COUNT(*) FROM events")[0] == 0

    etkinlik_verisi = {
        "title": "Jazz Akşamı",
        "location": "Kadıköy Sahne",
        "date": _test_tarihi(-1),
        "price": "300",
        "capacity": "120",
        "category_id": kategori_id,
        "description": "Canlı caz performansı",
        "image_url": "https://example.com/caz-muzik.jpg",
    }

    # Geçmiş tarihli etkinlik oluşturulamaz.
    res_past = client.post(
        "/admin/events",
        data=etkinlik_verisi,
        follow_redirects=True,
    )

    assert res_past.status_code == 200
    assert "gelecekte olmalıdır" in res_past.get_data(as_text=True)
    assert _sorgula("SELECT COUNT(*) FROM events")[0] == 0

    # Gelecek tarihli etkinlik oluşturulabilir.
    etkinlik_verisi["date"] = _test_tarihi(10)

    res_create = client.post(
        "/admin/events",
        data=etkinlik_verisi,
        follow_redirects=True,
    )

    assert res_create.status_code == 200

    kayit = _sorgula(
        "SELECT * FROM events WHERE title = ?",
        ("Jazz Akşamı",),
    )

    assert kayit is not None

    event = Event.from_row(kayit)

    assert event.location == "Kadıköy Sahne"
    assert event.price == 300.0
    assert event.capacity == 120
    assert event.is_published is True

    res_missing = client.post(
        "/admin/events/delete/9999",
        follow_redirects=True,
    )

    assert res_missing.status_code == 200

    res_del = client.post(
        f"/admin/events/delete/{event.id}",
        follow_redirects=True,
    )

    assert res_del.status_code == 200

    assert (
        _sorgula(
            "SELECT * FROM events WHERE title = ?",
            ("Jazz Akşamı",),
        )
        is None
    )


def test_admin_toggle_user_status(client):
    """Kullanıcının aktif ve pasif durumunu test eder."""

    admin = _login_user(
        client,
        "admin3@example.com",
        is_admin=True,
    )

    target = _kullanici_olustur(
        "Normal Üye",
        "uye@example.com",
    )

    res_list = client.get("/admin/users")

    assert res_list.status_code == 200
    assert "Normal Üye" in res_list.get_data(as_text=True)

    initial_status = target.is_active

    res = client.post(
        f"/admin/users/toggle/{target.id}",
        follow_redirects=True,
    )

    assert res.status_code == 200

    target = User.id_ile_bul(target.id)

    assert target.is_active is (not initial_status)

    client.post(
        f"/admin/users/toggle/{admin.id}",
        follow_redirects=True,
    )

    admin = User.id_ile_bul(admin.id)

    assert admin.is_active is True

    res_missing = client.post(
        "/admin/users/toggle/9999",
        follow_redirects=True,
    )

    assert res_missing.status_code == 200


def test_admin_edit_and_toggle_publish_event(client):
    """Etkinlik güncelleme ve yayın durumunu test eder."""

    _login_user(
        client,
        "admin_edit@example.com",
        is_admin=True,
    )

    kategori_id = _kategori_olustur("Konser")

    client.post(
        "/admin/events",
        data={
            "title": "Eski Başlık",
            "location": "Ankara",
            "date": _test_tarihi(10),
            "price": "150",
            "capacity": "80",
            "category_id": kategori_id,
            "description": "İlk açıklama",
        },
        follow_redirects=True,
    )

    kayit = _sorgula(
        "SELECT * FROM events WHERE title = ?",
        ("Eski Başlık",),
    )

    assert kayit is not None

    event = Event.from_row(kayit)

    assert client.get(f"/admin/events/edit/{event.id}").status_code == 200

    assert (
        client.get(
            "/admin/events/edit/9999",
            follow_redirects=True,
        ).status_code
        == 200
    )

    res_bad = client.post(
        f"/admin/events/edit/{event.id}",
        data={
            "title": "",
            "location": "İzmir",
            "date": _test_tarihi(15),
        },
        follow_redirects=True,
    )

    assert res_bad.status_code == 200

    event = Event.id_ile_bul(event.id)

    assert event.title == "Eski Başlık"

    eski_tarih = event.event_date

    etkinlik_verisi = {
        "title": "Güncel Başlık",
        "location": "İzmir",
        "date": _test_tarihi(-1),
        "price": "220",
        "capacity": "100",
        "category_id": kategori_id,
        "description": "Güncel Açıklama",
    }

    # Etkinliğin tarihi geçmiş bir tarihle değiştirilemez.
    res_past = client.post(
        f"/admin/events/edit/{event.id}",
        data=etkinlik_verisi,
        follow_redirects=True,
    )

    assert res_past.status_code == 200
    assert "gelecekte olmalıdır" in res_past.get_data(as_text=True)

    event = Event.id_ile_bul(event.id)

    assert event.event_date == eski_tarih
    assert event.title == "Eski Başlık"

    # Geçerli bilgilerle güncelleme.
    etkinlik_verisi["date"] = _test_tarihi(15)

    res_edit = client.post(
        f"/admin/events/edit/{event.id}",
        data=etkinlik_verisi,
        follow_redirects=True,
    )

    assert res_edit.status_code == 200

    event = Event.id_ile_bul(event.id)

    assert event.title == "Güncel Başlık"
    assert event.location == "İzmir"
    assert event.price == 220.0
    assert event.capacity == 100
    assert event.is_published is False

    client.post(
        f"/admin/events/toggle-publish/{event.id}",
        follow_redirects=True,
    )

    event = Event.id_ile_bul(event.id)

    assert event.is_published is True


def test_admin_prevent_deleting_category_with_events(client):
    """Etkinliği bulunan kategorinin silinmesini engeller."""

    _login_user(
        client,
        "admin_cat_protect@example.com",
        is_admin=True,
    )

    kategori_id = _kategori_olustur("Dolu Kategori")

    client.post(
        "/admin/events",
        data={
            "title": "Kategori Etkinliği",
            "location": "Bursa",
            "date": _test_tarihi(20),
            "price": "100",
            "capacity": "50",
            "category_id": kategori_id,
            "description": "Test",
        },
        follow_redirects=True,
    )

    assert (
        _sorgula(
            "SELECT COUNT(*) FROM events WHERE category_id = ?",
            (kategori_id,),
        )[0]
        == 1
    )

    res = client.post(
        f"/admin/categories/delete/{kategori_id}",
        follow_redirects=True,
    )

    assert res.status_code == 200
    assert "silinemez" in res.get_data(as_text=True)

    assert (
        _sorgula(
            "SELECT * FROM categories WHERE name = ?",
            ("Dolu Kategori",),
        )
        is not None
    )


def test_admin_participants_list_and_cancel(client):
    """Katılımcı listeleme ve bilet iptalini test eder."""

    admin = _login_user(
        client,
        "admin_part@example.com",
        is_admin=True,
    )

    kategori_id = _kategori_olustur("Seminer")

    etkinlik_id = _kaydet(
        """
        INSERT INTO events (
            title, description, location,
            event_date, price, capacity,
            category_id, is_published, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, 1, CURRENT_TIMESTAMP)
        """,
        (
            "Yazılım Zirvesi",
            "Zirve Açıklaması",
            "İstanbul",
            _test_tarihi(30),
            0,
            200,
            kategori_id,
        ),
    )

    kayit_id = _kaydet(
        """
        INSERT INTO registrations (
            user_id, event_id, status, registered_at
        )
        VALUES (?, ?, 'confirmed', CURRENT_TIMESTAMP)
        """,
        (admin.id, etkinlik_id),
    )

    assert client.get("/admin/participants").status_code == 200

    res = client.post(
        f"/admin/participants/cancel/{kayit_id}",
        follow_redirects=True,
    )

    assert res.status_code == 200

    reg = Registration.id_ile_bul(kayit_id)

    assert reg.status == "cancelled"

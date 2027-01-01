from datetime import UTC, datetime, timedelta

from app.models.category import Category
from app.models.event import Event
from app.models.user import User
from veritabani import baglan


def _kullanici_olustur(
    email="test@example.com",
    password="secret123",
    full_name="Test Kullanıcı",
):
    return User.olustur(full_name, "05551234567", email, password)


def _kategori_olustur(name="Genel"):
    baglanti = baglan()

    try:
        kategori = baglanti.execute(
            "SELECT id FROM categories WHERE name = ?",
            (name,),
        ).fetchone()

        if kategori is None:
            cursor = baglanti.execute(
                "INSERT INTO categories (name) VALUES (?)",
                (name,),
            )

            kategori_id = cursor.lastrowid
            baglanti.commit()

        else:
            kategori_id = kategori["id"]

    finally:
        baglanti.close()

    return Category.id_ile_bul(kategori_id)


def _etkinlik_olustur(title="Konser Etkinliği"):
    category = _kategori_olustur()
    target_dt = datetime.now(UTC) + timedelta(days=7)

    baglanti = baglan()

    try:
        cursor = baglanti.execute(
            """
            INSERT INTO events (
                title, description, location,
                event_date, price, capacity,
                category_id, is_published
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                title,
                f"{title} açıklaması",
                "Antalya",
                target_dt.isoformat(),
                150.0,
                100,
                category.id,
            ),
        )

        etkinlik_id = cursor.lastrowid
        baglanti.commit()

    finally:
        baglanti.close()

    return Event.id_ile_bul(etkinlik_id)


def _favori_sayisi(event_id, user_id=None):
    baglanti = baglan()

    try:
        sorgu = """
            SELECT COUNT(*) FROM favorites
            WHERE event_id = ?
        """

        parametreler = [event_id]

        if user_id is not None:
            sorgu += " AND user_id = ?"
            parametreler.append(user_id)

        return baglanti.execute(sorgu, parametreler).fetchone()[0]

    finally:
        baglanti.close()


def _giris_yap(
    client,
    email="test@example.com",
    password="secret123",
):
    return client.post(
        "/auth/giris",
        data={"email": email, "sifre": password},
        follow_redirects=False,
    )


def test_misafir_favori_degistirme_giris_sayfasina_yonlendirir(app, client):
    with app.app_context():
        event = _etkinlik_olustur()
        event_id = event.id

    response = client.post(
        f"/user/favori/{event_id}",
        follow_redirects=False,
    )

    assert response.status_code == 302

    location = response.headers["Location"].lower()

    assert "/auth/" in location
    assert "next=" in location

    with app.app_context():
        assert _favori_sayisi(event_id) == 0


def test_giris_yapmis_kullanici_favori_ekler_ve_cikarir(app, client):
    with app.app_context():
        user = _kullanici_olustur()
        event = _etkinlik_olustur("Tiyatro Gecesi")

        user_id = user.id
        event_id = event.id

    login_res = _giris_yap(client)

    assert login_res.status_code == 302
    assert "/auth" not in login_res.headers.get("Location", "")

    res_add = client.post(
        f"/user/favori/{event_id}",
        follow_redirects=False,
    )

    assert res_add.status_code == 302

    with app.app_context():
        assert _favori_sayisi(event_id, user_id) == 1

    res_remove = client.post(
        f"/user/favori/{event_id}",
        follow_redirects=False,
    )

    assert res_remove.status_code == 302

    with app.app_context():
        assert _favori_sayisi(event_id, user_id) == 0


def test_favoriler_sayfasi_eklenen_etkinligi_listeler(app, client):
    with app.app_context():
        _kullanici_olustur()

        event = _etkinlik_olustur("Açık Hava Festivali")

        event_id = event.id

    login_res = _giris_yap(client)

    assert login_res.status_code == 302
    assert "/auth" not in login_res.headers.get("Location", "")

    toggle_res = client.post(
        f"/user/favori/{event_id}",
        follow_redirects=False,
    )

    assert toggle_res.status_code == 302

    response = client.get("/user/favoriler")

    assert response.status_code == 200
    assert "Açık Hava Festivali" in response.get_data(as_text=True)

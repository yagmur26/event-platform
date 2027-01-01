from datetime import UTC, datetime, timedelta

from app.models.category import Category
from app.models.event import Event
from veritabani import baglan


def _create_sample_data():
    """Test için kategori ve etkinlik kayıtları oluşturur."""

    future_date = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=10)

    baglanti = baglan()

    try:
        # Konser kategorisi.
        cursor = baglanti.execute(
            "INSERT INTO categories (name) VALUES (?)",
            ("Konser",),
        )
        konser_id = cursor.lastrowid

        # Tiyatro kategorisi.
        cursor = baglanti.execute(
            "INSERT INTO categories (name) VALUES (?)",
            ("Tiyatro",),
        )
        tiyatro_id = cursor.lastrowid

        etkinlik_sorgusu = """
            INSERT INTO events (
                title,
                description,
                event_date,
                location,
                price,
                capacity,
                is_published,
                is_featured,
                category_id,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """

        # Birinci etkinlik: yayınlanmış konser.
        cursor = baglanti.execute(
            etkinlik_sorgusu,
            (
                "Rock Gecesi",
                "Açık hava rock konseri",
                future_date.isoformat(),
                "Harbiye Açıkhava",
                250.0,
                100,
                1,
                1,
                konser_id,
            ),
        )

        ev1_id = cursor.lastrowid

        # İkinci etkinlik: yayınlanmış tiyatro.
        cursor = baglanti.execute(
            etkinlik_sorgusu,
            (
                "Hamlet Oyunu",
                "Klasik tiyatro gösterisi",
                (future_date + timedelta(days=2)).isoformat(),
                "Tiyatro Salonu",
                150.0,
                80,
                1,
                0,
                tiyatro_id,
            ),
        )

        ev2_id = cursor.lastrowid

        # Üçüncü etkinlik: yayınlanmamış taslak.
        cursor = baglanti.execute(
            etkinlik_sorgusu,
            (
                "Gizli Taslak Etkinlik",
                "Henüz yayınlanmadı",
                future_date.isoformat(),
                "Gizli Mekan",
                500.0,
                50,
                0,
                0,
                konser_id,
            ),
        )

        taslak_id = cursor.lastrowid

        baglanti.commit()

    finally:
        baglanti.close()

    cat_concert = Category.id_ile_bul(konser_id)
    cat_theater = Category.id_ile_bul(tiyatro_id)

    ev1 = Event.id_ile_bul(ev1_id)
    ev2 = Event.id_ile_bul(ev2_id)

    yayinlanmamis_etkinlik = Event.id_ile_bul(taslak_id)

    return (
        cat_concert,
        cat_theater,
        ev1,
        ev2,
        yayinlanmamis_etkinlik,
    )


def test_events_list_shows_only_published(client):
    """Yalnızca yayınlanmış etkinliklerin gösterilmesini test eder."""

    _create_sample_data()

    response = client.get("/events/")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Rock Gecesi" in html
    assert "Hamlet Oyunu" in html
    assert "Gizli Taslak Etkinlik" not in html


def test_events_filter_by_category_and_search(client):
    """Kategori filtreleme ve arama işlemlerini test eder."""

    cat_concert, _, _, _, _ = _create_sample_data()

    res_cat = client.get(f"/events/?category_id={cat_concert.id}")

    html_cat = res_cat.get_data(as_text=True)

    assert res_cat.status_code == 200
    assert "Rock Gecesi" in html_cat
    assert "Hamlet Oyunu" not in html_cat

    res_search = client.get("/events/?q=Hamlet")
    html_search = res_search.get_data(as_text=True)

    assert res_search.status_code == 200
    assert "Hamlet Oyunu" in html_search
    assert "Rock Gecesi" not in html_search


def test_events_sorting(client):
    """Etkinliklerin fiyat sıralamasını test eder."""

    _create_sample_data()

    # Artan fiyat sıralaması.
    res_asc = client.get("/events/?sort=price_asc")
    html_asc = res_asc.get_data(as_text=True)

    assert res_asc.status_code == 200
    assert html_asc.index("Hamlet Oyunu") < html_asc.index("Rock Gecesi")

    # Azalan fiyat sıralaması.
    res_desc = client.get("/events/?sort=price_desc")
    html_desc = res_desc.get_data(as_text=True)

    assert res_desc.status_code == 200
    assert html_desc.index("Rock Gecesi") < html_desc.index("Hamlet Oyunu")


def test_event_detail_success_and_404(client):
    """Etkinlik detay sayfasını ve 404 durumlarını test eder."""

    _, _, ev1, _, yayinlanmamis_etkinlik = _create_sample_data()

    res_ok = client.get(f"/events/{ev1.id}")

    assert res_ok.status_code == 200
    assert "Rock Gecesi" in res_ok.get_data(as_text=True)

    res_yayinlanmamis = client.get(f"/events/{yayinlanmamis_etkinlik.id}")

    assert res_yayinlanmamis.status_code == 404

    res_missing = client.get("/events/9999")

    assert res_missing.status_code == 404


def test_search_by_category_name_from_showcase_card(app, client, sample_event):
    """Kategori adına göre etkinlik aramayı test eder."""

    with app.app_context():
        baglanti = baglan()

        try:
            baglanti.execute(
                """
                UPDATE events
                SET is_published = 1
                WHERE id = ?
                """,
                (sample_event.id,),
            )

            baglanti.commit()

        finally:
            baglanti.close()

        ev = Event.id_ile_bul(sample_event.id)

        cat_name = ev.category.name
        title = ev.title

    response = client.get(f"/events/?q={cat_name}")

    assert response.status_code == 200
    assert title in response.get_data(as_text=True)


def test_event_calendar_route_and_date_filter(client):
    """Takvim sayfasını ve tarih filtrelemesini test eder."""

    res = client.get("/events/calendar")

    assert res.status_code == 200
    assert "Etkinlik Takvimi" in res.get_data(as_text=True)

    filtered = client.get("/events/calendar?start=2026-01-01&end=2026-01-07")

    assert filtered.status_code == 200

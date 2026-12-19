from datetime import UTC, datetime, timedelta

from app.extensions import db
from app.models.category import Category
from app.models.event import Event


def _create_sample_data():
    cat_concert = Category(name="Konser")
    cat_theater = Category(name="Tiyatro")  ##tiyatro ve konser kategorileru oluşturuldu
    db.session.add_all([cat_concert, cat_theater])
    db.session.flush()

    future_date = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=10)

    ev1 = Event(
        title="Rock Gecesi",
        description="Açık hava rock konseri",
        event_date=future_date,
        location="Harbiye Açıkhava",
        price=250.0,
        capacity=100,
        is_published=True,
        is_featured=True,
        category_id=cat_concert.id,
    )
    ev2 = Event(
        title="Hamlet Oyunu",
        description="Klasik tiyatro gösterisi",
        event_date=future_date + timedelta(days=2),
        location="Şehir Tiyatrosu",
        price=120.0,
        capacity=80,
        is_published=True,
        is_featured=False,
        category_id=cat_theater.id,
    )
    yayinlanmamis_etkinlik = Event(
        title="Gizli Taslak Etkinlik",
        description="Henüz yayınlanmadı",
        event_date=future_date,
        location="Gizli Mekan",
        price=500.0,
        capacity=50,
        is_published=False,
        category_id=cat_concert.id,
    )
    db.session.add_all([ev1, ev2, yayinlanmamis_etkinlik])
    db.session.commit()
    return cat_concert, cat_theater, ev1, ev2, yayinlanmamis_etkinlik


def test_events_list_shows_only_published(
    client,
):  ##yayınlanmış etkinlikleri göreceğim birim(unit) testi
    _create_sample_data()
    response = client.get("/events/")  ##get isteği gönderiliyor
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Rock Gecesi" in html
    assert "Hamlet Oyunu" in html
    assert "Gizli Taslak Etkinlik" not in html


def test_events_filter_by_category_and_search(
    client,
):  ##kategori filtreleme ve kelime arama ozellikleri
    cat_concert, _, _, _, _ = _create_sample_data()

    res_cat = client.get(
        f"/events/?category_id={cat_concert.id}"
    )  ##konser id ekleyerek sadece konser listeler
    html_cat = res_cat.get_data(as_text=True)
    assert "Rock Gecesi" in html_cat
    assert "Hamlet Oyunu" not in html_cat

    res_search = client.get(
        "/events/?q=Hamlet"
    )  ##arama çubuğuna Hamlet yazıp test ediyoruz
    html_search = res_search.get_data(as_text=True)
    assert "Hamlet Oyunu" in html_search
    assert "Rock Gecesi" not in html_search


def test_events_sorting(
    client,
):  ##bilet fiyatlarını artan azalıp sıralanmadığının kontrolü
    _create_sample_data()
    res_asc = client.get("/events/?sort=price_asc")  ##artan fiyat sıralaması
    html_asc = res_asc.get_data(as_text=True)
    assert html_asc.index("Hamlet Oyunu") < html_asc.index("Rock Gecesi")

    res_desc = client.get("/events/?sort=price_desc")
    html_desc = res_desc.get_data(as_text=True)
    assert html_desc.index("Rock Gecesi") < html_desc.index("Hamlet Oyunu")


def test_event_detail_success_and_404(client):
    _, _, ev1, _, yayinlanmamis_etkinlik = _create_sample_data()

    res_ok = client.get(f"/events/{ev1.id}")
    assert res_ok.status_code == 200
    assert "Rock Gecesi" in res_ok.get_data(as_text=True)

    res_yayinlanmamis = client.get(f"/events/{yayinlanmamis_etkinlik.id}")
    assert res_yayinlanmamis.status_code == 404

    res_missing = client.get("/events/9999")
    assert res_missing.status_code == 404


def test_search_by_category_name_from_showcase_card(app, client, sample_event):
    from app.extensions import db

    with app.app_context():
        ev = db.session.get(type(sample_event), sample_event.id)
        ev.is_published = True
        db.session.commit()
        cat_name = ev.category.name
        title = ev.title

    response = client.get(f"/events/?q={cat_name}")
    assert response.status_code == 200
    assert title in response.get_data(as_text=True)


def test_event_calendar_route_and_date_filter(client):
    res = client.get("/events/calendar")
    assert res.status_code == 200
    assert b"Etkinlik Takvimi" in res.data

    filtered = client.get("/events/calendar?start=2026-01-01&end=2026-01-07")
    assert filtered.status_code == 200

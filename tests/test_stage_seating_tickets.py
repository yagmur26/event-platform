from datetime import UTC, datetime, timedelta

import pytest

from app.extensions import db
from app.models.category import Category
from app.models.event import Event
from app.models.registration import Registration
from app.models.user import User
from app.services.registration_service import (
    MAKSIMUM_BILET_LIMITI,
    coklu_etkinlik_rezervasyonu,
    kayit_iptali,
)
from app.services.seating_service import (
    ana_fiyat_al,
    dolu_yer_kodlarini_al,
    etkinlik_duzen_tipi_al,
    oturma_plani_olusturma,
)


def _varsayilan_kategori_id() -> int | None:
    if not hasattr(Event, "category_id"):
        return None
    mevcut = Category.query.first()
    if mevcut:
        return mevcut.id
    kat = Category(name="Genel Etkinlik")
    db.session.add(kat)
    db.session.flush()
    return kat.id


def _etkinlik_olustur(
    title: str,
    location: str,
    capacity: int,
    price: float,
    seating_type: str,
    days_offset: int = 10,
) -> Event:
    dt = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=days_offset)
    kwargs: dict = {
        "title": title,
        "location": location,
        "capacity": capacity,
    }

    if hasattr(Event, "description"):
        kwargs["description"] = f"{title} açıklaması"

    kat_id = _varsayilan_kategori_id()
    if kat_id is not None:
        kwargs["category_id"] = kat_id

    if hasattr(Event, "price"):
        kwargs["price"] = price
    elif hasattr(Event, "base_price"):
        kwargs["base_price"] = price
    elif hasattr(Event, "ticket_price"):
        kwargs["ticket_price"] = price

    if hasattr(Event, "event_date"):
        kwargs["event_date"] = dt
    elif hasattr(Event, "date") and not isinstance(Event.date, property):
        kwargs["date"] = dt

    if hasattr(Event, "is_published"):
        kwargs["is_published"] = True

    if hasattr(Event, "seating_type"):
        kwargs["seating_type"] = seating_type

    ev = Event(**kwargs)
    ev.seating_type = seating_type
    if not hasattr(Event, "price"):
        ev.price = price

    db.session.add(ev)
    db.session.commit()
    return ev


@pytest.fixture
def sample_user(app):
    user = User(
        full_name="Test Kullanıcı",
        email="test.koltuk@example.com",
    )
    if hasattr(user, "set_password"):
        user.set_password("Parola123!")
    elif hasattr(user, "password_hash"):
        user.password_hash = "hashed_test_password"
    if hasattr(user, "is_active"):
        user.is_active = True

    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture
def seated_event(app):
    return _etkinlik_olustur(
        title="Senfoni Gecesi",
        location="Antalya Kültür Merkezi",
        capacity=100,
        price=150.0,
        seating_type="seated",
        days_offset=10,
    )


@pytest.fixture
def standing_event(app):
    return _etkinlik_olustur(
        title="Açık Hava Konseri",
        location="Alanya Sahne",
        capacity=500,
        price=200.0,
        seating_type="standing",
        days_offset=15,
    )


def _login_client(app, client, user):
    login_manager = getattr(app, "login_manager", None)
    if login_manager is not None:
        login_manager.login_view = "auth.index"

    client.post(
        "/auth/giris",
        data={
            "email": user.email,
            "sifre": "Parola123!",
        },
        follow_redirects=True,
    )

    with client.session_transaction() as sess:
        if "_user_id" not in sess:
            sess["_user_id"] = str(user.id)
            sess["_fresh"] = True


def test_oturmali_plan_ve_fiyat_farki(seated_event):
    plan = oturma_plani_olusturma(seated_event, layout_type="seated")

    assert len(plan) == 100
    assert ana_fiyat_al(seated_event) == 150.0
    assert etkinlik_duzen_tipi_al(seated_event) == "seated"

    zones = [item["zone"] for item in plan]
    assert "VIP / En Ön" in zones
    assert "B1-B-A-A1 / Ön Sıra" in zones
    assert "F-E-D-C / Arka Sıra" in zones

    vip_seat = next(item for item in plan if item["zone"] == "VIP / En Ön")
    std_seat = next(item for item in plan if item["zone"] == "B1-B-A-A1 / Ön Sıra")
    back_seat = next(item for item in plan if item["zone"] == "F-E-D-C / Arka Sıra")

    assert vip_seat["price_diff"] == 250.0
    assert vip_seat["total_price"] == 400.0

    assert std_seat["price_diff"] == 120.0
    assert std_seat["total_price"] == 270.0

    assert back_seat["price_diff"] == 0.0
    assert back_seat["total_price"] == 150.0


def test_ayakta_bolge_plani_uretir(standing_event):
    plan = oturma_plani_olusturma(standing_event, layout_type="standing")

    assert len(plan) > 0
    assert etkinlik_duzen_tipi_al(standing_event) == "standing"
    assert sum(item["capacity"] for item in plan) == standing_event.capacity

    vip_bolgesi = next(item for item in plan if item["code"] == "VIP-BLOK")
    assert vip_bolgesi["kind"] == "zone"
    assert vip_bolgesi["price_diff"] == 260.0
    assert vip_bolgesi["total_price"] == 460.0
    assert vip_bolgesi["remaining"] == vip_bolgesi["capacity"]
    assert vip_bolgesi["occupied"] is False


def test_checkout_sayfasi_acilir_ve_post_calisir(
    app, client, seated_event, sample_user
):
    _login_client(app, client, sample_user)

    get_resp = client.get(f"/events/{seated_event.id}/checkout")
    assert get_resp.status_code == 200
    html = get_resp.get_data(as_text=True)
    assert "SAHNE" in html
    assert "VIP / En Ön" in html
    assert "B1-B-A-A1 / Ön Sıra" in html
    assert "F-E-D-C / Arka Sıra" in html

    post_resp = client.post(
        f"/events/{seated_event.id}/checkout",
        data={
            "ticket_count": "2",
            "attendee_0": "Fatma Oğuzgüneyli",
            "attendee_1": "Misafir 1",
            "seats": ["VIP-01", "STD-01"],
        },
        follow_redirects=False,
    )
    assert post_resp.status_code in (302, 303)
    assert f"/payment/checkout/{seated_event.id}" in post_resp.headers["Location"]

    pay_get = client.get(post_resp.headers["Location"])
    assert pay_get.status_code == 200

    pay_resp = client.post(
        f"/payment/process/{seated_event.id}",
        data={
            "katilimci_adi": "Fatma Oğuzgüneyli",
            "card_holder": "Fatma Oguzguneyli",
            "card_number": "4111111111111111",
            "expiry_month": "12",
            "expiry_year": "2029",
            "cvv": "123",
        },
        follow_redirects=False,
    )
    assert pay_resp.status_code in (302, 303)

    onaylilar = Registration.query.filter_by(
        event_id=seated_event.id,
        status="confirmed",
    ).all()
    assert len(onaylilar) == 2
    assert {r.seat_code for r in onaylilar} == {"VIP-01", "STD-01"}


def test_secilen_koltuk_gercekten_dolu_gorunur(seated_event, sample_user):
    basarili, _, kodlar = coklu_etkinlik_rezervasyonu(
        user_id=sample_user.id,
        event_id=seated_event.id,
        katilimci_isimleri=["Fatma Oğuzgüneyli"],
        secilen_yerler=["VIP-01"],
        tahmini_toplam_tutar=400.0,
    )

    assert basarili is True
    assert len(kodlar) == 1
    assert "VIP-01" in dolu_yer_kodlarini_al(seated_event.id)

    guncel_plan = oturma_plani_olusturma(seated_event, layout_type="seated")
    vip_01 = next(item for item in guncel_plan if item["code"] == "VIP-01")
    assert vip_01["occupied"] is True
    assert vip_01["remaining"] == 0

    cakisan_sonuc, mesaj, _ = coklu_etkinlik_rezervasyonu(
        user_id=sample_user.id,
        event_id=seated_event.id,
        katilimci_isimleri=["İkinci Kişi"],
        secilen_yerler=["VIP-01"],
    )
    assert cakisan_sonuc is False
    assert "VIP-01" in mesaj


def test_kayit_iptali_koltugu_bosa_cikarir(seated_event, sample_user):
    coklu_etkinlik_rezervasyonu(
        user_id=sample_user.id,
        event_id=seated_event.id,
        katilimci_isimleri=["Fatma Oğuzgüneyli"],
        secilen_yerler=["STD-01"],
    )

    kayit = Registration.query.filter_by(
        event_id=seated_event.id,
        seat_code="STD-01",
        status="confirmed",
    ).first()
    assert kayit is not None

    iptal_ok, _ = kayit_iptali(kayit.id, sample_user.id)
    assert iptal_ok is True
    assert "STD-01" not in dolu_yer_kodlarini_al(seated_event.id)


def test_coklu_katilimci_ve_limit_kontrolu(seated_event, sample_user):
    fazla_isimler = [f"Kişi {i + 1}" for i in range(MAKSIMUM_BILET_LIMITI + 1)]
    basarili, _, _ = coklu_etkinlik_rezervasyonu(
        user_id=sample_user.id,
        event_id=seated_event.id,
        katilimci_isimleri=fazla_isimler,
    )
    assert basarili is False

    uygun_isimler = [f"Katılımcı {i + 1}" for i in range(3)]
    uygun_koltuklar = ["VIP-01", "VIP-02", "ARK-01"]
    ok, _, kodlar = coklu_etkinlik_rezervasyonu(
        user_id=sample_user.id,
        event_id=seated_event.id,
        katilimci_isimleri=uygun_isimler,
        secilen_yerler=uygun_koltuklar,
        tahmini_toplam_tutar=950.0,
    )
    assert ok is True
    assert len(kodlar) == 3

    kayitli_koltuklar = {
        r.seat_code
        for r in Registration.query.filter_by(
            event_id=seated_event.id, status="confirmed"
        ).all()
    }
    assert kayitli_koltuklar == {"VIP-01", "VIP-02", "ARK-01"}

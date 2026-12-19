from datetime import UTC, datetime, timedelta

import pytest

from app import create_app
from app.extensions import db
from app.models.category import Category
from app.models.event import Event
from app.models.registration import Registration
from app.models.user import User
from app.services.payment_service import (
    kart_bilgisi_dogrula,
    kart_numarasi_temizle,
    luhn_kontrol,
    odeme_islemi_yap,
)


class PaymentTestConfig:
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = "test-secret-key-payment"
    WTF_CSRF_ENABLED = False
    UPLOAD_FOLDER = "/tmp/test_uploads"


@pytest.fixture
def payment_client():
    app = create_app(PaymentTestConfig)
    with app.app_context():
        db.create_all()

        category = Category(name="Konser")
        db.session.add(category)
        db.session.flush()

        user = User(full_name="Yağmur Gül", email="yagmur@test.com", role="user")
        user.set_password("123456")
        db.session.add(user)

        paid_event = Event(
            title="Rock Gecesi",
            description="Canlı Sahne Performansı",
            event_date=datetime.now(UTC) + timedelta(days=10),
            location="Afyon Kültür Merkezi",
            capacity=5,
            price=250.0,
            is_published=True,
            category_id=category.id,
        )
        free_event = Event(
            title="Açık Hava Söyleşisi",
            description="Ücretsiz katılım",
            event_date=datetime.now(UTC) + timedelta(days=5),
            location="Üniversite Amfi",
            capacity=10,
            price=0.0,
            is_published=True,
            category_id=category.id,
        )
        sold_out_event = Event(
            title="Tükenen Tiyatro",
            description="Kontenjan dolu",
            event_date=datetime.now(UTC) + timedelta(days=7),
            location="Şehir Tiyatrosu",
            capacity=1,
            price=150.0,
            is_published=True,
            category_id=category.id,
        )
        unpublished_event = Event(
            title="Taslak Konser",
            description="Yayında değil",
            event_date=datetime.now(UTC) + timedelta(days=12),
            location="Gizli Mekan",
            capacity=20,
            price=300.0,
            is_published=False,
            category_id=category.id,
        )

        db.session.add_all([paid_event, free_event, sold_out_event, unpublished_event])
        db.session.flush()

        diger_kullanici = User(
            full_name="Fatma Oğuzgüneyli", email="fatma@test.com", role="user"
        )
        diger_kullanici.set_password("123456")
        db.session.add(diger_kullanici)
        db.session.flush()

        reg = Registration(
            user_id=diger_kullanici.id,
            event_id=sold_out_event.id,
            attendee_name="Fatma Oğuzgüneyli",
            status="confirmed",
        )

        db.session.add(reg)
        db.session.commit()

        client = app.test_client()
        yield {
            "app": app,
            "client": client,
            "user_id": user.id,
            "paid_event_id": paid_event.id,
            "free_event_id": free_event.id,
            "sold_out_event_id": sold_out_event.id,
            "unpublished_event_id": unpublished_event.id,
        }

        db.session.remove()
        db.drop_all()
        db.engine.dispose()


def _giris_yap(client, email="yagmur@test.com", password="123456"):
    return client.post(
        "/auth/giris",
        data={"email": email, "sifre": password},
        follow_redirects=True,
    )


def test_kart_numarasi_temizle():
    assert kart_numarasi_temizle("4532-0151 1283-0366") == "4532015112830366"
    assert kart_numarasi_temizle("") == ""
    assert kart_numarasi_temizle(None) == ""


def test_luhn_kontrol_gecerli_ve_gecersiz():
    assert luhn_kontrol("4532015112830366") is True
    assert luhn_kontrol("4532015112830367") is False
    assert luhn_kontrol("12345") is False
    assert luhn_kontrol("453201511283036a") is False


def test_kart_bilgisi_dogrula_basarili():
    ref = datetime(2026, 12, 15)
    ok, msg = kart_bilgisi_dogrula(
        card_holder="Yağmur Gül",
        card_number="4532 0151 1283 0366",
        expiry_month="12",
        expiry_year="2026",
        cvv="456",
        reference_date=ref,
    )
    assert ok is True
    assert "doğrulandı" in msg


def test_kart_bilgisi_dogrula_eksik_kart_sahibi():
    ok, msg = kart_bilgisi_dogrula("Yağmur", "4532015112830366", "12", "2028", "123")
    assert ok is False
    assert "ad ve soyadı" in msg


def test_kart_bilgisi_dogrula_eksik_hane():
    ok, msg = kart_bilgisi_dogrula("Yağmur Gül", "4532 0151", "12", "2028", "123")
    assert ok is False
    assert "16 haneli" in msg


def test_kart_bilgisi_dogrula_luhn_hatali():
    ok, msg = kart_bilgisi_dogrula(
        "Yağmur Gül", "4532 0151 1283 0360", "12", "2028", "123"
    )
    assert ok is False
    assert "Geçersiz kart numarası" in msg


def test_kart_bilgisi_dogrula_gecersiz_ay():
    ok_zero, _ = kart_bilgisi_dogrula(
        "Yağmur Gül", "4532015112830366", "0", "2028", "123"
    )
    ok_thirteen, _ = kart_bilgisi_dogrula(
        "Yağmur Gül", "4532015112830366", "13", "2028", "123"
    )
    ok_text, _ = kart_bilgisi_dogrula(
        "Yağmur Gül", "4532015112830366", "aa", "2028", "123"
    )
    assert ok_zero is False
    assert ok_thirteen is False
    assert ok_text is False


def test_kart_bilgisi_dogrula_suresi_dolmus_kart():
    ref = datetime(2026, 12, 15)
    ok, msg = kart_bilgisi_dogrula(
        card_holder="Yağmur Gül",
        card_number="4532015112830366",
        expiry_month="11",
        expiry_year="26",
        cvv="123",
        reference_date=ref,
    )
    assert ok is False
    assert "dolmuştur" in msg


def test_kart_bilgisi_dogrula_hatali_cvv():
    ok_short, _ = kart_bilgisi_dogrula(
        "Yağmur Gül", "4532015112830366", "12", "2028", "12"
    )
    ok_alpha, _ = kart_bilgisi_dogrula(
        "Yağmur Gül", "4532015112830366", "12", "2028", "abc"
    )
    assert ok_short is False
    assert ok_alpha is False


def test_odeme_islemi_yap_ucretsiz_ve_ucretli():
    ok_free, msg_free = odeme_islemi_yap(amount=0.0)
    assert ok_free is True
    assert "Ücretsiz" in msg_free

    ok_paid, msg_paid = odeme_islemi_yap(
        amount=250.0,
        card_holder="Yağmur Gül",
        card_number="4532 0151 1283 0366",
        expiry_month="08",
        expiry_year="2029",
        cvv="987",
    )
    assert ok_paid is True
    assert "0366" in msg_paid
    assert "250.00" in msg_paid


def test_checkout_giris_yapmamis_kullanici_yonlendirilir(payment_client):
    client = payment_client["client"]
    event_id = payment_client["paid_event_id"]
    resp = client.get(f"/payment/checkout/{event_id}")
    assert resp.status_code == 302
    assert "/auth" in resp.headers["Location"]


def test_checkout_sayfasi_acilmasi(payment_client):
    client = payment_client["client"]
    event_id = payment_client["paid_event_id"]
    _giris_yap(client)

    resp = client.get(f"/payment/checkout/{event_id}?katilimci_adi=Yağmur%20Gül")
    assert resp.status_code == 200
    html = resp.data.decode("utf-8")
    assert "Güvenli Bilet Ödemesi" in html
    assert "Rock Gecesi" in html
    assert "250.00" in html


def test_checkout_olmayan_veya_taslak_etkinlik_yonlendirir(payment_client):
    client = payment_client["client"]
    _giris_yap(client)

    resp_missing = client.get("/payment/checkout/99999")
    assert resp_missing.status_code == 302

    resp_unpub = client.get(
        f"/payment/checkout/{payment_client['unpublished_event_id']}"
    )
    assert resp_unpub.status_code == 302


def test_checkout_kontenjan_dolu_etkinlik_engelleme(payment_client):
    client = payment_client["client"]
    sold_out_id = payment_client["sold_out_event_id"]
    _giris_yap(client)

    resp = client.get(f"/payment/checkout/{sold_out_id}", follow_redirects=True)
    assert resp.status_code == 200
    assert "kontenjanı dolmuştur" in resp.data.decode("utf-8")


def test_process_gecerli_kartla_odeme_ve_bilet_olusturma(payment_client):
    client = payment_client["client"]
    event_id = payment_client["paid_event_id"]
    user_id = payment_client["user_id"]
    _giris_yap(client)

    resp = client.post(
        f"/payment/process/{event_id}",
        data={
            "katilimci_adi": "Yağmur Gül",
            "card_holder": "Yağmur Gül",
            "card_number": "4532 0151 1283 0366",
            "expiry_month": "10",
            "expiry_year": "2029",
            "cvv": "321",
        },
        follow_redirects=False,
    )

    assert resp.status_code == 302
    assert "/user/dashboard" in resp.headers["Location"]

    reg = Registration.query.filter_by(user_id=user_id, event_id=event_id).first()
    assert reg is not None
    assert reg.status == "confirmed"
    assert reg.attendee_name == "Yağmur Gül"


def test_process_hatali_kart_bilet_olusturma(payment_client):
    client = payment_client["client"]
    event_id = payment_client["paid_event_id"]
    user_id = payment_client["user_id"]
    _giris_yap(client)

    resp = client.post(
        f"/payment/process/{event_id}",
        data={
            "katilimci_adi": "Yağmur Gül",
            "card_holder": "Yağmur Gül",
            "card_number": "4532 0151 1283 0360",
            "expiry_month": "10",
            "expiry_year": "2029",
            "cvv": "321",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 400
    assert "Geçersiz kart numarası" in resp.data.decode("utf-8")

    reg = Registration.query.filter_by(user_id=user_id, event_id=event_id).first()
    assert reg is None


def test_process_ucretsiz_etkinlik_kartsiz_alim(payment_client):
    client = payment_client["client"]
    free_id = payment_client["free_event_id"]
    user_id = payment_client["user_id"]
    _giris_yap(client)

    resp = client.post(
        f"/payment/process/{free_id}",
        data={"katilimci_adi": "Yağmur Gül"},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert "/user/dashboard" in resp.headers["Location"]

    reg = Registration.query.filter_by(user_id=user_id, event_id=free_id).first()
    assert reg is not None
    assert reg.status == "confirmed"


def test_process_olmayan_etkinlik(payment_client):
    client = payment_client["client"]
    _giris_yap(client)

    resp = client.post("/payment/process/8888", data={"katilimci_adi": "Yağmur Gül"})
    assert resp.status_code == 302
    assert "/events" in resp.headers["Location"]

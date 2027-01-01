from datetime import UTC, datetime, timedelta

import pytest

from app.models.user import User
from app.services.payment_service import (
    kart_bilgisi_dogrula,
    kart_numarasi_temizle,
    luhn_kontrol,
    odeme_islemi_yap,
)
from veritabani import baglan


def _etkinlik_olustur(
    baglanti,
    title,
    description,
    gun,
    location,
    capacity,
    price,
    category_id,
    is_published=True,
):
    etkinlik_tarihi = datetime.now(UTC) + timedelta(days=gun)

    cursor = baglanti.execute(
        """
        INSERT INTO events (
            title, description, event_date,
            location, capacity, price,
            category_id, is_published
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            title,
            description,
            etkinlik_tarihi.isoformat(),
            location,
            capacity,
            price,
            category_id,
            int(is_published),
        ),
    )

    return cursor.lastrowid


@pytest.fixture
def payment_client(app, client):
    """Ödeme testleri için gerekli kayıtları oluşturur."""

    user = User.olustur(
        "Yağmur Gül",
        "05551234567",
        "yagmur@test.com",
        "123456",
    )

    diger_kullanici = User.olustur(
        "Fatma Oğuzgüneyli",
        "05559876543",
        "fatma@test.com",
        "123456",
    )

    baglanti = baglan()

    try:
        cursor = baglanti.execute(
            "INSERT INTO categories (name) VALUES (?)",
            ("Konser",),
        )

        category_id = cursor.lastrowid

        # Ücretli etkinlik.
        paid_event_id = _etkinlik_olustur(
            baglanti,
            title="Rock Gecesi",
            description="Canlı Sahne Performansı",
            gun=10,
            location="Afyon Kültür Merkezi",
            capacity=5,
            price=250.0,
            category_id=category_id,
        )

        # Ücretsiz etkinlik.
        free_event_id = _etkinlik_olustur(
            baglanti,
            title="Açık Hava Söyleşisi",
            description="Ücretsiz katılım",
            gun=5,
            location="Üniversite Amfi",
            capacity=10,
            price=0.0,
            category_id=category_id,
        )

        # Kontenjanı dolu olacak etkinlik.
        sold_out_event_id = _etkinlik_olustur(
            baglanti,
            title="Tükenen Tiyatro",
            description="Kontenjan dolu",
            gun=7,
            location="Şehir Tiyatrosu",
            capacity=1,
            price=150.0,
            category_id=category_id,
        )

        # Yayınlanmamış etkinlik.
        unpublished_event_id = _etkinlik_olustur(
            baglanti,
            title="Taslak Konser",
            description="Yayında değil",
            gun=12,
            location="Gizli Mekan",
            capacity=20,
            price=300.0,
            category_id=category_id,
            is_published=False,
        )

        # Tek kişilik etkinliğin kontenjanını doldur.
        baglanti.execute(
            """
            INSERT INTO registrations (
                user_id,
                event_id,
                attendee_name,
                status,
                registered_at
            )
            VALUES (?, ?, ?, 'confirmed', CURRENT_TIMESTAMP)
            """,
            (
                diger_kullanici.id,
                sold_out_event_id,
                "Fatma Oğuzgüneyli",
            ),
        )

        baglanti.commit()

    finally:
        baglanti.close()

    return {
        "app": app,
        "client": client,
        "user_id": user.id,
        "paid_event_id": paid_event_id,
        "free_event_id": free_event_id,
        "sold_out_event_id": sold_out_event_id,
        "unpublished_event_id": unpublished_event_id,
    }


def _kayit_bul(user_id, event_id):
    baglanti = baglan()

    try:
        return baglanti.execute(
            """
            SELECT * FROM registrations
            WHERE user_id = ? AND event_id = ?
            ORDER BY id
            LIMIT 1
            """,
            (user_id, event_id),
        ).fetchone()

    finally:
        baglanti.close()


def _giris_yap(
    client,
    email="yagmur@test.com",
    password="123456",
):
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
    ok, msg = kart_bilgisi_dogrula(
        "Yağmur",
        "4532015112830366",
        "12",
        "2028",
        "123",
    )

    assert ok is False
    assert "ad ve soyadı" in msg


def test_kart_bilgisi_dogrula_eksik_hane():
    ok, msg = kart_bilgisi_dogrula(
        "Yağmur Gül",
        "4532 0151",
        "12",
        "2028",
        "123",
    )

    assert ok is False
    assert "16 haneli" in msg


def test_kart_bilgisi_dogrula_luhn_hatali():
    ok, msg = kart_bilgisi_dogrula(
        "Yağmur Gül",
        "4532 0151 1283 0360",
        "12",
        "2028",
        "123",
    )

    assert ok is False
    assert "Geçersiz kart numarası" in msg


def test_kart_bilgisi_dogrula_gecersiz_ay():
    ok_zero, _ = kart_bilgisi_dogrula(
        "Yağmur Gül",
        "4532015112830366",
        "0",
        "2028",
        "123",
    )

    ok_thirteen, _ = kart_bilgisi_dogrula(
        "Yağmur Gül",
        "4532015112830366",
        "13",
        "2028",
        "123",
    )

    ok_text, _ = kart_bilgisi_dogrula(
        "Yağmur Gül",
        "4532015112830366",
        "aa",
        "2028",
        "123",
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
        "Yağmur Gül",
        "4532015112830366",
        "12",
        "2028",
        "12",
    )

    ok_alpha, _ = kart_bilgisi_dogrula(
        "Yağmur Gül",
        "4532015112830366",
        "12",
        "2028",
        "abc",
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

    html = resp.get_data(as_text=True)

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

    resp = client.get(
        f"/payment/checkout/{sold_out_id}",
        follow_redirects=True,
    )

    assert resp.status_code == 200
    assert "kontenjanı dolmuştur" in resp.get_data(as_text=True)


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

    reg = _kayit_bul(user_id, event_id)

    assert reg is not None
    assert reg["status"] == "confirmed"
    assert reg["attendee_name"] == "Yağmur Gül"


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
    assert "Geçersiz kart numarası" in resp.get_data(as_text=True)

    reg = _kayit_bul(user_id, event_id)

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

    reg = _kayit_bul(user_id, free_id)

    assert reg is not None
    assert reg["status"] == "confirmed"


def test_process_olmayan_etkinlik(payment_client):
    client = payment_client["client"]

    _giris_yap(client)

    resp = client.post(
        "/payment/process/8888",
        data={"katilimci_adi": "Yağmur Gül"},
    )

    assert resp.status_code == 302
    assert "/events" in resp.headers["Location"]

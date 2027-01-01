from datetime import UTC, datetime, timedelta

from app.models.event import Event
from app.models.registration import Registration
from app.models.user import User
from app.services.registration_service import (
    bilet_kodu_olusturma,
    bilet_qr_url_al,
    etkinlik_rezervasyonu,
    kayit_iptali,
    kullanici_kayitlari_al,
)
from veritabani import baglan


def _kaydet(sorgu, parametreler=()):
    """Test veritabanında ekleme ve güncelleme yapar."""

    baglanti = baglan()

    try:
        cursor = baglanti.execute(sorgu, parametreler)
        baglanti.commit()

        return cursor.lastrowid

    finally:
        baglanti.close()


def _kayit_bul(user_id, event_id):
    """Kullanıcının etkinlik kaydını getirir."""

    baglanti = baglan()

    try:
        kayit = baglanti.execute(
            """
            SELECT * FROM registrations
            WHERE user_id = ? AND event_id = ?
            ORDER BY id
            LIMIT 1
            """,
            (user_id, event_id),
        ).fetchone()

        return Registration.from_row(kayit)

    finally:
        baglanti.close()


def test_etkinlik_bilet_alma_basarisi_ve_qr_olusturma(app, sample_user, sample_event):
    with app.app_context():
        ev = Event.id_ile_bul(sample_event.id)

        baslangic_kontenjan = ev.remaining_seats

        success, msg = etkinlik_rezervasyonu(
            sample_user.id,
            ev.id,
            katilimci_adi="Ayşe Demir",
        )

        assert success is True
        assert "ETK-" in msg

        ev = Event.id_ile_bul(ev.id)

        assert ev.remaining_seats == baslangic_kontenjan - 1

        regs = kullanici_kayitlari_al(sample_user.id)

        assert len(regs) == 1
        assert regs[0].attendee_name == "Ayşe Demir"

        assert bilet_kodu_olusturma(regs[0].id, ev.id).startswith("ETK-")

        qr_url = bilet_qr_url_al(regs[0])

        assert qr_url.startswith("data:image/svg+xml;base64,")


def test_ayni_etkinlige_bilet_limiti(app, sample_user, sample_event):
    with app.app_context():
        # İlk dört bilet alınabilmeli.
        for i in range(4):
            ok, _ = etkinlik_rezervasyonu(
                sample_user.id,
                sample_event.id,
                katilimci_adi=f"Kişi {i + 1}",
            )

            assert ok is True

        # Beşinci bilet alınamamalı.
        success, msg = etkinlik_rezervasyonu(
            sample_user.id,
            sample_event.id,
            katilimci_adi="Kişi 5",
        )

        assert success is False
        assert "en fazla 4 adet bilet" in msg


def test_etkinlik_dolu(app, sample_user, sample_event):
    with app.app_context():
        # Etkinlik kapasitesini bir kişiye düşür.
        _kaydet(
            """
            UPDATE events
            SET capacity = ?
            WHERE id = ?
            """,
            (1, sample_event.id),
        )

        ev = Event.id_ile_bul(sample_event.id)

        diger_kullanici = User.olustur(
            "İkinci Kullanıcı",
            "05559876543",
            "ikinci@test.com",
            "test1234!",
        )

        first_ok, _ = etkinlik_rezervasyonu(
            diger_kullanici.id,
            ev.id,
        )

        second_ok, msg = etkinlik_rezervasyonu(
            sample_user.id,
            ev.id,
        )

        assert first_ok is True
        assert second_ok is False
        assert "kontenjanı dolmuştur" in msg


def test_gecmis_tarihli_ve_eksik_kayit_rezervasyon(app, sample_user, sample_event):
    with app.app_context():
        # Olmayan etkinliğe rezervasyon yapılamamalı.
        missing_ok, _ = etkinlik_rezervasyonu(
            sample_user.id,
            99999,
        )

        assert missing_ok is False

        # Geçmiş tarihli etkinlik oluştur.
        gecmis_tarih = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=2)

        gecmis_etkinlik_id = _kaydet(
            """
            INSERT INTO events (
                title,
                description,
                event_date,
                location,
                capacity,
                category_id,
                price,
                is_published,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, 0, 1, CURRENT_TIMESTAMP)
            """,
            (
                "Geçmiş Etkinlik",
                "Tarihi geçmiş test etkinliği",
                gecmis_tarih.isoformat(),
                "İzmir",
                20,
                sample_event.category_id,
            ),
        )

        past_ok, msg = etkinlik_rezervasyonu(
            sample_user.id,
            gecmis_etkinlik_id,
        )

        assert past_ok is False
        assert "Tarihi geçmiş" in msg


def test_kayit_iptal_sureci(app, sample_user, sample_event):
    with app.app_context():
        success, _ = etkinlik_rezervasyonu(
            sample_user.id,
            sample_event.id,
            katilimci_adi="Arkadaşım",
        )

        assert success is True

        reg = _kayit_bul(
            sample_user.id,
            sample_event.id,
        )

        assert reg is not None

        # Başka kullanıcı bileti iptal edememeli.
        wrong_user_ok, _ = kayit_iptali(
            reg.id,
            user_id=99999,
        )

        assert wrong_user_ok is False

        # Bilet sahibi iptal edebilmeli.
        cancel_ok, _ = kayit_iptali(
            reg.id,
            sample_user.id,
        )

        assert cancel_ok is True

        # Güncel kayıt veritabanından tekrar okunur.
        reg = Registration.id_ile_bul(reg.id)

        assert reg.status == "cancelled"

        # İptal edilmiş bilet tekrar iptal edilememeli.
        again_ok, _ = kayit_iptali(
            reg.id,
            sample_user.id,
        )

        assert again_ok is False


def test_gecmis_etkinlik_kaydi_iptal_engel(app, sample_user, sample_event):
    with app.app_context():
        success, _ = etkinlik_rezervasyonu(
            sample_user.id,
            sample_event.id,
        )

        assert success is True

        reg = _kayit_bul(
            sample_user.id,
            sample_event.id,
        )

        assert reg is not None

        # Etkinliğin tarihini geçmişe al.
        gecmis_tarih = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=3)

        _kaydet(
            """
            UPDATE events
            SET event_date = ?
            WHERE id = ?
            """,
            (
                gecmis_tarih.isoformat(),
                sample_event.id,
            ),
        )

        past_cancel_ok, msg = kayit_iptali(
            reg.id,
            sample_user.id,
        )

        assert past_cancel_ok is False
        assert "Tarihi geçmiş" in msg

        reg = Registration.id_ile_bul(reg.id)

        assert reg.status == "confirmed"

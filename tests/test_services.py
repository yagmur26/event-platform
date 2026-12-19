from datetime import UTC, datetime, timedelta

from app.extensions import db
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


def test_etkinlik_bilet_alma_basarisi_ve_qr_olusturma(app, sample_user, sample_event):
    with app.app_context():
        ev = db.session.get(Event, sample_event.id)
        baslangic_kontenjan = ev.remaining_seats
        success, msg = etkinlik_rezervasyonu(
            sample_user.id,
            ev.id,
            katilimci_adi="Ayşe Demir",
        )

        assert success is True
        assert "ETK-" in msg
        assert ev.remaining_seats == baslangic_kontenjan - 1

        regs = kullanici_kayitlari_al(sample_user.id)
        assert len(regs) == 1
        assert regs[0].attendee_name == "Ayşe Demir"
        assert bilet_kodu_olusturma(regs[0].id, ev.id).startswith("ETK-")
        qr_url = bilet_qr_url_al(regs[0])
        assert qr_url.startswith("data:image/svg+xml;base64,")


def test_ayni_etkinlige_bilet_limiti(app, sample_user, sample_event):
    with app.app_context():
        for i in range(4):
            ok, _ = etkinlik_rezervasyonu(
                sample_user.id,
                sample_event.id,
                katilimci_adi=f"Kişi {i + 1}",
            )
            assert ok is True

        success, msg = etkinlik_rezervasyonu(
            sample_user.id,
            sample_event.id,
            katilimci_adi="Kişi 5",
        )
        assert success is False
        assert "en fazla 4 adet bilet" in msg


def test_etkinlik_dolu(app, sample_user, sample_event):
    with app.app_context():
        ev = db.session.get(Event, sample_event.id)
        ev.capacity = 1
        db.session.commit()

        diger_kullanici = User(email="ikinci@test.com", full_name="İkinci Kullanıcı")
        diger_kullanici.set_password("test1234!")
        db.session.add(diger_kullanici)
        db.session.commit()

        first_ok, _ = etkinlik_rezervasyonu(diger_kullanici.id, ev.id)
        second_ok, msg = etkinlik_rezervasyonu(sample_user.id, ev.id)

        assert first_ok is True
        assert second_ok is False
        assert "kontenjanı dolmuştur" in msg


def test_gecmis_tarihli_ve_eksik_kayit_rezervasyon(app, sample_user, sample_event):
    with app.app_context():
        missing_ok, _ = etkinlik_rezervasyonu(sample_user.id, 99999)
        assert missing_ok is False

        gecmis_etkinlik = Event(
            title="Geçmiş Etkinlik",
            description="Tarihi geçmiş test etkinliği",
            event_date=datetime.now(UTC).replace(tzinfo=None) - timedelta(days=2),
            location="İzmir",
            capacity=20,
            category_id=sample_event.category_id,
        )
        db.session.add(gecmis_etkinlik)
        db.session.commit()

        past_ok, msg = etkinlik_rezervasyonu(sample_user.id, gecmis_etkinlik.id)
        assert past_ok is False
        assert "Tarihi geçmiş" in msg


def test_kayit_iptal_sureci(app, sample_user, sample_event):
    with app.app_context():
        etkinlik_rezervasyonu(
            sample_user.id, sample_event.id, katilimci_adi="Arkadaşım"
        )
        reg = Registration.query.filter_by(
            user_id=sample_user.id,
            event_id=sample_event.id,
        ).first()

        wrong_user_ok, _ = kayit_iptali(reg.id, user_id=99999)
        assert wrong_user_ok is False

        cancel_ok, _ = kayit_iptali(reg.id, sample_user.id)
        assert cancel_ok is True
        assert reg.status == "cancelled"

        again_ok, _ = kayit_iptali(reg.id, sample_user.id)
        assert again_ok is False


def test_gecmis_etkinlik_kaydi_iptal_engel(app, sample_user, sample_event):
    with app.app_context():
        etkinlik_rezervasyonu(sample_user.id, sample_event.id)
        reg = Registration.query.filter_by(
            user_id=sample_user.id,
            event_id=sample_event.id,
        ).first()

        ev = db.session.get(Event, sample_event.id)
        ev.event_date = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=3)
        db.session.commit()

        past_cancel_ok, msg = kayit_iptali(reg.id, sample_user.id)
        assert past_cancel_ok is False
        assert "Tarihi geçmiş" in msg

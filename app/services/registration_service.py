from urllib.parse import quote

from app.extensions import db
from app.models.event import Event
from app.models.registration import Registration
from app.models.user import User

MAKSIMUM_BILET_LIMITI = 4


def bilet_kodu_olusturma(registration_id: int, event_id: int) -> str:
    return f"ETK-{event_id:03d}-{registration_id:05d}"


def bilet_qr_url_al(registration: Registration) -> str:
    bilet_kodu = bilet_kodu_olusturma(registration.id, registration.event.id)
    katilimci = (
        registration.attendee_name
        or registration.user.full_name
        or registration.user.email
    )
    qr_payload = (
        f"BILET:{bilet_kodu}|KATILIMCI:{katilimci}|"
        f"ETKINLIK:{registration.event.title}|DURUM:{registration.status}"
    )
    encoded_data = quote(qr_payload)
    return f"https://api.qrserver.com/v1/create-qr-code/?size=140x140&data={encoded_data}"


def etkinlik_rezervasyonu(
    user_id: int,
    event_id: int,
    katilimci_adi: str | None = None,
) -> tuple[bool, str]:
    etkinlik = db.session.get(Event, event_id)

    if not etkinlik or not etkinlik.is_published:
        return False, "Etkinlik bulunamadı veya yayında değil."

    if etkinlik.is_past:
        return False, "Tarihi geçmiş bir etkinliğe bilet alınamaz."

    if etkinlik.remaining_seats <= 0:
        return False, "Bu etkinliğin kontenjanı dolmuştur"

    aktif_bilet_sayisi = Registration.query.filter_by(
        user_id=user_id,
        event_id=event_id,
        status="confirmed",
    ).count()

    if aktif_bilet_sayisi >= MAKSIMUM_BILET_LIMITI:
        return False, f"Bir etkinlik için en fazla {MAKSIMUM_BILET_LIMITI} adet bilet alabilirsiniz."

    kullanici = db.session.get(User, user_id)
    temiz_isim = (katilimci_adi or "").strip()
    son_katilimci_adi = (
        temiz_isim
        or (kullanici.full_name if kullanici else None)
        or (kullanici.email if kullanici else "")
    )

    new_registration = Registration(
        user_id=user_id,
        event_id=event_id,
        attendee_name=son_katilimci_adi,
        status="confirmed",
    )
    db.session.add(new_registration)
    db.session.commit()

    bilet_kodu = bilet_kodu_olusturma(new_registration.id, event_id)
    return True, f"{son_katilimci_adi} adına biletiniz oluşturuldu! Bilet Kodunuz :{bilet_kodu}"


def kayit_iptali(registration_id: int, user_id: int) -> tuple[bool, str]:
    registration = db.session.get(Registration, registration_id)

    if not registration or registration.user_id != user_id:
        return False, "Geçersiz bilet veya bu işlem için yetkiniz yok."

    if registration.status == "cancelled":
        return False, "Bu bilet zaten iptal edilmiş."

    if registration.event.is_past:
        return False, "Tarihi geçmiş etkinliklerin bileti iptal edilemez."

    registration.status = "cancelled"
    db.session.commit()
    return True, "Biletiniz başarıyla iptal edildi."


def kullanici_kayitlari_al(user_id: int) -> list[Registration]:
    return (
        Registration.query.filter_by(user_id=user_id)
        .order_by(Registration.registered_at.desc())
        .all()
    )
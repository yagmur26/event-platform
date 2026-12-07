from urllib.parse import quote

from app.extensions import db
from app.models.event import Event
from app.models.registration import Registration


def bilet_kodu_olusturma(registration_id:int,event_id:int) ->str:
    return f"ETK-{event_id:03d}-{registration_id:05d}" ##her bilet için benzersiz kod üretir.

def bilet_qr_url_al(registration:Registration) ->str:
    bilet_kodu =bilet_kodu_olusturma(registration.id,registration.event.id) ##bilet kodunu alır.
    qr_payload =(
        f"BILET:{bilet_kodu}|ETKINLIK:{registration.event.title}|"
        f"KULLANICI:{registration.user.email}|DURUM:{registration.status}"
    )  ## QR okutulduğunda görünecek metin bilgisini hazırlar.
    encoded_data = quote(qr_payload)
    return f"https://api.qrserver.com/v1/create-qr-code/?size=140x140&data={encoded_data}"  ##görsel adres döner.

def etkinlik_rezervasyonu(user_id:int,event_id:int) -> tuple [bool,str]:
    etkinlik=db.session.get(Event,event_id)

    if not etkinlik or not etkinlik.is_published:
        return False,"Etkinlik bulunamadı veya yayında değil."

    if etkinlik.is_past:
        return False,"Tarihi geçmiş bir etkinliğe bilet alınamaz."

    if etkinlik.remaining_capacity <= 0:
        return False,"Bu etkinliğin kontenjanı dolmuştur"

    mevcut=Registration.query.filter_by(
        user_id=user_id,
        event_id=event_id,
        status="confirmed",
    ).first()
    if mevcut:
        return False, "Bu etkinlik için zaten aktif bir biletiniz bulunuyor"
    new_registration = Registration(
        user_id=user_id,
        event_id=event_id,
        status="confirmed",
    )
    db.session.add(new_registration)
    db.session.commit()

    bilet_kodu = bilet_kodu_olusturma(new_registration.id,event_id)
    return True, f"Biletiniz başarıyla oluşturuldu! Bilet Kodunuz :{bilet_kodu}"

def kayit_iptali(registration_id:int,user_id:int) -> tuple[bool,str]:
    registration=db.session.get(Registration,registration_id)

    if not registration or registration.user_id !=user_id:
        return False,"Geçersiz bilet veya bu işlem için yetkiniz yok."

    if registration.status=="cancelled":
        return False, " Bu bilet zaten iptal edilmiş."

    if registration.event.is_past:
        return False , "Tarihi geçmiş etkinliklerin bileti iptal edilemez."

    registration.status = "cancelled"
    db.session.commit()
    return True,"Biletiniz başarıyla iptal edildi."

def kullanici_kayitlari_al(user_id:int)->list[Registration]:
    return(
        Registration.query.filter_by(user_id=user_id).order_by(Registration.registered_at.desc()).all()
    )

    


    
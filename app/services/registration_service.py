import base64
import hashlib

from app.extensions import db
from app.models.event import Event
from app.models.registration import Registration
from app.models.user import User

MAKSIMUM_BILET_LIMITI = 4


def bilet_kodu_olusturma(registration_id: int, event_id: int) -> str:
    return f"ETK-{event_id:03d}-{registration_id:05d}"


def bilet_qr_url_al(registration: Registration) -> str:
    bilet_kodu = bilet_kodu_olusturma(registration.id, registration.event_id)
    etkinlik_basligi = registration.event.title if registration.event else "Etkinlik"
    durum = registration.status or "confirmed"
    katilimci = (
        registration.attendee_name
        or (registration.user.full_name if registration.user else None)
        or (registration.user.email if registration.user else "")
    )

    qr_payload = (
        f"BILET:{bilet_kodu}|KATILIMCI:{katilimci}|"
        f"ETKINLIK:{etkinlik_basligi}|DURUM:{durum}"
    )

    grid_size = 21
    cell_size = 6
    digest = hashlib.sha256(qr_payload.encode("utf-8")).digest()

    rects = []
    for row in range(grid_size):
        for col in range(grid_size):
            in_top_left = row < 7 and col < 7
            in_top_right = row < 7 and col >= grid_size - 7
            in_bottom_left = row >= grid_size - 7 and col < 7

            if in_top_left or in_top_right or in_bottom_left:
                r_local = row if row < 7 else row - (grid_size - 7)
                c_local = col if col < 7 else col - (grid_size - 7)
                border = r_local in (0, 6) or c_local in (0, 6)
                center = 2 <= r_local <= 4 and 2 <= c_local <= 4
                is_dark = border or center
            else:
                idx = (row * grid_size + col) % len(digest)
                bit_pos = (row + col) % 8
                is_dark = bool((digest[idx] >> bit_pos) & 1)

            if is_dark:
                x = col * cell_size
                y = row * cell_size
                rects.append(
                    f'<rect x="{x}" y="{y}" width="{cell_size}" height="{cell_size}" fill="#111827"/>'
                )

    total_px = grid_size * cell_size
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total_px} {total_px}" '
        f'width="140" height="140">'
        f'<rect width="{total_px}" height="{total_px}" fill="#ffffff"/>'
        f'{"".join(rects)}'
        f"</svg>"
    )
    encoded_svg = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded_svg}"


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


def coklu_etkinlik_rezervasyonu(
        user_id:int,
        event_id:int,
        katilimci_isimleri:list[str],
        secilen_yerler:list[str] | None=None,
        tahmini_toplam_tutar:float | None=None,  
)->tuple[bool,str,list[str]]:
    etkinlik=db.session.get(Event,event_id)
    if not etkinlik or not etkinlik.is_published:
        return False,"Etkinlik bulunamadı veya yayında değil.",[]
    if etkinlik.is_past:
        return False,"Tarihi geçmiş bir etkinliğe bilet alınamaz.",[]
    
    temiz_isimler=[isim.strip() for isim in  katilimci_isimleri if isim and isim.strip()]
    if not temiz_isimler:
        return False,"En az bir katılımcı adı girilmelidir",[]

    if len(temiz_isimler)>MAKSIMUM_BILET_LIMITI:
        return (
            False,
            f"Tek seferde en fazla {MAKSIMUM_BILET_LIMITI} adet bilet alabilirsiniz",
            [],
        )
    aktif_bilet_sayisi = Registration.query.filter_by(
        user_id=user_id,
        event_id=event_id,
        status="confirmed",
    ).count()

    if aktif_bilet_sayisi + len(temiz_isimler)>MAKSIMUM_BILET_LIMITI:
        kalan_hak = max(0,MAKSIMUM_BILET_LIMITI - aktif_bilet_sayisi)
        return(
            False,
            f"Bu etkinlik için en fazla {MAKSIMUM_BILET_LIMITI} bilet alabilirsiniz (kalan hak: {kalan_hak})",
            [],
        )
    if etkinlik.remaining_seats<len(temiz_isimler):
        return(
            False,
            f"Yeterli boş kontenjan yok (kalan kontenjan:{etkinlik.remaining_seats}).",
            [],
        )
    kullanici =db.session.get(User,user_id)
    varsayilan_ad =(
        (kullanici.full_name if kullanici and kullanici.full_name else None)
        or (kullanici.email if kullanici else "Katılımcı")
    )
    olusturulan_kodlar:list[str]=[]
    for isim in temiz_isimler:
        yeni_kayit = Registration(
            user_id=user_id,
            event_id=event_id,
            attendee_name=isim or varsayilan_ad,
            status="confirmed",
        )
        db.session.add(yeni_kayit)
        db.session.flush()
        olusturulan_kodlar.append(bilet_kodu_olusturma(yeni_kayit.id,event_id))
  
    db.session.commit()

    detay_parcalari =[f"Kodlar: {', '.join(olusturulan_kodlar)}"]
    if secilen_yerler:
        detay_parcalari.append(f"Yerler:{', '.join(secilen_yerler)}")
    if tahmini_toplam_tutar is not None:
        detay_parcalari.appaned(f"Toplam{tahmini_toplam_tutar:.2f} TL")

    return (
        True,
        f"{len(olusturulan_kodlar)} adet biletiniz olusturuldu! ({' | '.join(detay_parcalari)})",
        olusturulan_kodlar,
    )    

        
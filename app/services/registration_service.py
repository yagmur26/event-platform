import base64
import hashlib
from datetime import UTC, datetime

from app.extensions import db
from app.models.event import Event
from app.models.registration import Registration
from app.models.user import User

MAKSIMUM_BILET_LIMITI = 4


def bilet_kodu_olusturma(
    registration_id: int | None = None,
    event_id: int | None = None,
    index: int = 1,
) -> str:
    """Bilet / kayıt için okunabilir ve tutarlı bilet kodu üretir."""
    r_part = f"R{registration_id}" if registration_id is not None else f"N{index}"
    e_part = f"E{event_id}" if event_id is not None else "E0"
    if registration_id is not None and event_id is not None:
        ozet = hashlib.sha256(f"{event_id}:{registration_id}".encode()).hexdigest()[:4].upper()
        return f"ETK-{e_part}-{r_part}-{ozet}"
    zaman_damgasi = datetime.now(UTC).strftime("%Y%m%d")
    return f"ETK-{e_part}-{r_part}-{zaman_damgasi}-{index:02d}"


def _qr_finder_koyu_mu(r: int, c: int, size: int) -> bool | None:
    """Üç köşedeki 7x7 QR finder desenlerini ve etrafındaki boş (quiet) çerçeveyi döndürür."""
    anchors = ((0, 0), (0, size - 7), (size - 7, 0))
    for br, bc in anchors:
        if br - 1 <= r <= br + 7 and bc - 1 <= c <= bc + 7:
            if not (br <= r < br + 7 and bc <= c < bc + 7):
                return False
            dr = r - br
            dc = c - bc
            if dr in (0, 6) or dc in (0, 6):
                return True
            return bool(2 <= dr <= 4 and 2 <= dc <= 4)
    return None


def _qr_hizalama_koyu_mu(r: int, c: int, center: int) -> bool | None:
    """Ortadaki/alt sağdaki küçük QR alignment desenini çizer."""
    if center - 2 <= r <= center + 2 and center - 2 <= c <= center + 2:
        dr = abs(r - center)
        dc = abs(c - center)
        return max(dr, dc) in (2, 0)
    return None


def _normal_qr_svg(payload: str, size: int = 25) -> str:
    """Normal QR kodlara benzeyen 25x25 matrisli temiz SVG üretir."""
    digest = hashlib.sha256(payload.encode("utf-8")).digest()
    salt_digest = hashlib.sha512(f"QR|{payload}".encode()).digest()
    stream = digest + salt_digest

    bits: list[int] = []
    for byte in stream:
        for shift in range(7, -1, -1):
            bits.append((byte >> shift) & 1)

    align_center = size - 9
    quiet = 2
    total = size + quiet * 2
    rects: list[str] = []

    for r in range(size):
        for c in range(size):
            finder_val = _qr_finder_koyu_mu(r, c, size)
            if finder_val is not None:
                is_dark = finder_val
            else:
                align_val = _qr_hizalama_koyu_mu(r, c, align_center)
                if align_val is not None:
                    is_dark = align_val
                elif r == 6:
                    is_dark = (c % 2) == 0
                elif c == 6:
                    is_dark = (r % 2) == 0
                else:
                    idx1 = (r * size + c) % len(bits)
                    idx2 = (r * 31 + c * 17 + 5) % len(bits)
                    is_dark = (bits[idx1] == 1) and not (bits[idx2] == 1 and ((r + c) % 3 == 0))

            if is_dark:
                x = c + quiet
                y = r + quiet
                rects.append(f"<rect x='{x}' y='{y}' width='1' height='1'/>")

    return (
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {total} {total}' "
        f"width='160' height='160' shape-rendering='crispEdges'>"
        f"<rect width='{total}' height='{total}' fill='#ffffff'/>"
        f"<g fill='#111827'>{''.join(rects)}</g>"
        f"</svg>"
    )


def bilet_qr_url_al(registration: Registration) -> str:
    """Kayıt / bilet kodu için normal QR görünümlü SVG data URL'si döndürür."""
    reg_id = getattr(registration, "id", 0)
    event_id = getattr(registration, "event_id", 0)
    kod = (
        getattr(registration, "ticket_code", None)
        or getattr(registration, "qr_code", None)
        or bilet_kodu_olusturma(reg_id, event_id)
    )
    payload = f"ETK-TICKET|{kod}|E:{event_id}|R:{reg_id}"
    svg_bytes = _normal_qr_svg(payload).encode("utf-8")
    encoded = base64.b64encode(svg_bytes).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def kullanici_kayitlari_al(user_id: int) -> list[Registration]:
    """Kullanıcının kayıtlarını en yeniden eskiye sıralı döndürür."""
    sorgu = Registration.query.filter_by(user_id=user_id)
    if hasattr(Registration, "created_at"):
        sorgu = sorgu.order_by(Registration.created_at.desc(), Registration.id.desc())
    else:
        sorgu = sorgu.order_by(Registration.id.desc())
    return sorgu.all()


def _kalan_kontenjan_hesapla(event: Event) -> int:
    onayli_sayisi = Registration.query.filter_by(
        event_id=event.id,
        status="confirmed",
    ).count()
    kapasite = int(getattr(event, "capacity", 0) or 0)
    return max(0, kapasite - onayli_sayisi)


def _etkinlik_gecmis_mi(event: Event) -> bool:
    etkinlik_tarihi = getattr(event, "date", None) or getattr(event, "event_date", None)
    if not etkinlik_tarihi:
        return False
    simdi = datetime.now(UTC)
    if getattr(etkinlik_tarihi, "tzinfo", None) is None:
        simdi = simdi.replace(tzinfo=None)
    return etkinlik_tarihi < simdi


def etkinlik_rezervasyonu(
    user_id: int,
    event_id: int,
    katilimci_adi: str | None = None,
    seat_code: str | None = None,
):
    """Tekli bilet rezervasyonu oluşturur ve (basarili_mi, mesaj) döndürür."""
    isim = (katilimci_adi or "").strip() or None
    basarili, mesaj, _ = coklu_etkinlik_rezervasyonu(
        user_id=user_id,
        event_id=event_id,
        katilimci_isimleri=[isim] if isim else None,
        secilen_yerler=[seat_code] if seat_code else None,
    )
    return basarili, mesaj


def kayit_iptali(registration_id: int, user_id: int):
    """Kullanıcının kendi onaylı kaydını iptal eder ve koltuk/kontenjanı boşa çıkarır."""
    kayit = db.session.get(Registration, registration_id)
    if not kayit or kayit.user_id != user_id:
        return False, "Kayıt bulunamadı veya yetkiniz yok."

    if getattr(kayit, "status", None) == "cancelled":
        return False, "Bu bilet zaten iptal edilmiş."

    etkinlik = getattr(kayit, "event", None) or db.session.get(Event, kayit.event_id)
    if etkinlik and _etkinlik_gecmis_mi(etkinlik):
        return False, "Tarihi geçmiş etkinliklerin kaydı iptal edilemez."

    kayit.status = "cancelled"
    if hasattr(kayit, "seat_code"):
        kayit.seat_code = None

    db.session.commit()
    return True, "Biletiniz başarıyla iptal edildi."


def coklu_etkinlik_rezervasyonu(
    user_id: int,
    event_id: int,
    katilimci_isimleri: list[str] | None = None,
    secilen_yerler: list[str] | None = None,
    tahmini_toplam_tutar: float | None = None,
):
    """
    Çoklu katılımcı bilet rezervasyonu oluşturur ve seçilen koltuk/bölge kodlarını kaydeder.
    Dönüş: (basarili_mi: bool, mesaj: str, bilet_kodlari: list[str])
    """
    kullanici = db.session.get(User, user_id)
    if not kullanici:
        return False, "Kullanıcı bulunamadı.", []

    etkinlik = db.session.get(Event, event_id)
    if not etkinlik:
        return False, "Etkinlik bulunamadı.", []

    if getattr(etkinlik, "is_published", True) is False:
        return False, "Bu etkinlik yayında değil.", []

    if _etkinlik_gecmis_mi(etkinlik):
        return False, "Tarihi geçmiş etkinlikler için bilet alınamaz.", []

    varsayilan_ad = getattr(kullanici, "full_name", None) or getattr(kullanici, "email", "Katılımcı")
    isim_listesi = [
        (isim or "").strip() or varsayilan_ad
        for isim in (katilimci_isimleri or [])
    ]
    if not isim_listesi:
        isim_listesi = [varsayilan_ad]

    adet = len(isim_listesi)
    if adet > MAKSIMUM_BILET_LIMITI:
        return False, f"Tek seferde en fazla {MAKSIMUM_BILET_LIMITI} bilet alabilirsiniz.", []

    mevcut_kullanici_bilet_sayisi = Registration.query.filter_by(
        user_id=kullanici.id,
        event_id=etkinlik.id,
        status="confirmed",
    ).count()
    if mevcut_kullanici_bilet_sayisi + adet > MAKSIMUM_BILET_LIMITI:
        return False, f"Bu etkinlik için en fazla {MAKSIMUM_BILET_LIMITI} adet bilet alabilirsiniz.", []

    kalan = _kalan_kontenjan_hesapla(etkinlik)
    if kalan <= 0:
        return False, "Bu etkinliğin kontenjanı dolmuştur.", []
    if kalan < adet:
        return False, f"Yeterli boş yer yok. Kalan kontenjan: {kalan}", []

    yer_listesi = [(y or "").strip().upper() for y in (secilen_yerler or []) if (y or "").strip()]
    duzen_tipi = (getattr(etkinlik, "seating_type", None) or "seated").strip().lower()

    if duzen_tipi == "seated" and yer_listesi:
        onayli_kayitlar = Registration.query.filter_by(
            event_id=etkinlik.id,
            status="confirmed",
        ).all()
        mevcut_dolu = set()
        for k in onayli_kayitlar:
            if getattr(k, "seat_code", None):
                for p in str(k.seat_code).split(","):
                    if p.strip():
                        mevcut_dolu.add(p.strip().upper())

        cakisan = [y for y in yer_listesi if y in mevcut_dolu]
        if cakisan:
            return False, f"Seçilen koltuklar zaten dolu: {', '.join(cakisan)}", []

    olusturulan_kodlar: list[str] = []
    yeni_kayitlar: list[Registration] = []

    for idx, katilimci_adi in enumerate(isim_listesi):
        yer_kodu = yer_listesi[idx] if idx < len(yer_listesi) else None
        yeni_kayit = Registration(
            user_id=kullanici.id,
            event_id=etkinlik.id,
            attendee_name=katilimci_adi,
            status="confirmed",
        )
        if hasattr(yeni_kayit, "seat_code"):
            yeni_kayit.seat_code = yer_kodu

        db.session.add(yeni_kayit)
        yeni_kayitlar.append(yeni_kayit)

    db.session.flush()

    for idx, kayit in enumerate(yeni_kayitlar):
        kod = bilet_kodu_olusturma(
            registration_id=kayit.id,
            event_id=etkinlik.id,
            index=idx + 1,
        )
        if hasattr(kayit, "ticket_code") and not getattr(kayit, "ticket_code", None):
            kayit.ticket_code = kod
        olusturulan_kodlar.append(kod)

    db.session.commit()

    detay_parcalari = [f"{adet} adet bilet oluşturuldu ({', '.join(olusturulan_kodlar)})."]
    if yer_listesi:
        detay_parcalari.append(f"Seçilen yerler: {', '.join(yer_listesi)}.")
    if tahmini_toplam_tutar is not None:
        detay_parcalari.append(f"Toplam: {float(tahmini_toplam_tutar):.2f} TL")

    return True, " ".join(detay_parcalari), olusturulan_kodlar
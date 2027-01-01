import base64
import hashlib
from datetime import UTC, datetime

from app.models.event import Event
from app.models.registration import Registration
from app.models.user import User
from veritabani import baglan

MAKSIMUM_BILET_LIMITI = 4


def bilet_kodu_olusturma(
    registration_id: int | None = None,
    event_id: int | None = None,
    index: int = 1,
) -> str:
    ##Bilet / kayıt için okunabilir ve tutarlı bilet kodu üretir.
    r_part = f"R{registration_id}" if registration_id is not None else f"N{index}"
    e_part = f"E{event_id}" if event_id is not None else "E0"
    if registration_id is not None and event_id is not None:
        ozet = (
            hashlib.sha256(f"{event_id}:{registration_id}".encode())
            .hexdigest()[:4]
            .upper()
        )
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
    ##Ortadaki/alt sağdaki küçük QR alignment desenini çizer.
    if center - 2 <= r <= center + 2 and center - 2 <= c <= center + 2:
        dr = abs(r - center)
        dc = abs(c - center)
        return max(dr, dc) in (2, 0)
    return None


def _normal_qr_svg(payload: str, size: int = 25) -> str:
    ##Normal QR kodlara benzeyen 25x25 matrisli temiz SVG üretir.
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
                    is_dark = (bits[idx1] == 1) and not (
                        bits[idx2] == 1 and ((r + c) % 3 == 0)
                    )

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
    ##Kayıt / bilet kodu için normal QR görünümlü SVG data URL'si döndürür.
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
    baglanti = baglan()

    try:
        kayitlar = baglanti.execute(
            """
            SELECT * FROM registrations
            WHERE user_id = ?
            ORDER BY registered_at DESC, id DESC
            """,
            (user_id,),
        ).fetchall()

        return [Registration.from_row(kayit) for kayit in kayitlar]

    finally:
        baglanti.close()


def _kalan_kontenjan_hesapla(event: Event) -> int:
    return event.remaining_seats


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
    ##Tekli bilet rezervasyonu oluşturur.
    isim = (katilimci_adi or "").strip() or None
    basarili, mesaj, _ = coklu_etkinlik_rezervasyonu(
        user_id=user_id,
        event_id=event_id,
        katilimci_isimleri=[isim] if isim else None,
        secilen_yerler=[seat_code] if seat_code else None,
    )
    return basarili, mesaj


def kayit_iptali(registration_id: int, user_id: int):
    baglanti = baglan()

    try:
        baglanti.execute("BEGIN IMMEDIATE")

        satir = baglanti.execute(
            """
            SELECT * FROM registrations
            WHERE id = ? AND user_id = ?
            """,
            (registration_id, user_id),
        ).fetchone()

        if satir is None:
            return False, "Kayıt bulunamadı veya yetkiniz yok."

        kayit = Registration.from_row(satir)

        if kayit.status == "cancelled":
            return False, "Bu bilet zaten iptal edilmiş."

        etkinlik_satiri = baglanti.execute(
            "SELECT * FROM events WHERE id = ?",
            (kayit.event_id,),
        ).fetchone()

        etkinlik = Event.from_row(etkinlik_satiri)

        if etkinlik and _etkinlik_gecmis_mi(etkinlik):
            return False, "Tarihi geçmiş etkinliklerin kaydı iptal edilemez."

        baglanti.execute(
            """
            UPDATE registrations
            SET status = 'cancelled', seat_code = NULL
            WHERE id = ? AND user_id = ?
            """,
            (registration_id, user_id),
        )

        baglanti.commit()

        return True, "Biletiniz başarıyla iptal edildi."

    finally:
        baglanti.close()


def coklu_etkinlik_rezervasyonu(
    user_id: int,
    event_id: int,
    katilimci_isimleri: list[str] | None = None,
    secilen_yerler: list[str] | None = None,
    tahmini_toplam_tutar: float | None = None,
):
    baglanti = baglan()

    try:
        baglanti.execute("BEGIN IMMEDIATE")

        kullanici_satiri = baglanti.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()

        kullanici = User.from_row(kullanici_satiri)

        if not kullanici:
            return False, "Kullanıcı bulunamadı.", []

        if not kullanici.is_active:
            return False, "Kullanıcı hesabı pasif.", []

        etkinlik_satiri = baglanti.execute(
            "SELECT * FROM events WHERE id = ?",
            (event_id,),
        ).fetchone()

        etkinlik = Event.from_row(etkinlik_satiri)

        if not etkinlik:
            return False, "Etkinlik bulunamadı.", []

        if not etkinlik.is_published:
            return False, "Bu etkinlik yayında değil.", []

        if _etkinlik_gecmis_mi(etkinlik):
            return False, "Tarihi geçmiş etkinlikler için bilet alınamaz.", []

        varsayilan_ad = kullanici.full_name or kullanici.email or "Katılımcı"

        isim_listesi = [
            (isim or "").strip() or varsayilan_ad for isim in (katilimci_isimleri or [])
        ]

        if not isim_listesi:
            isim_listesi = [varsayilan_ad]

        adet = len(isim_listesi)

        if adet > MAKSIMUM_BILET_LIMITI:
            return (
                False,
                f"Tek seferde en fazla {MAKSIMUM_BILET_LIMITI} bilet alabilirsiniz.",
                [],
            )

        mevcut_bilet_sayisi = baglanti.execute(
            """
            SELECT COUNT(*) FROM registrations
            WHERE user_id = ?
                AND event_id = ?
                AND status = 'confirmed'
            """,
            (user_id, event_id),
        ).fetchone()[0]

        if mevcut_bilet_sayisi + adet > MAKSIMUM_BILET_LIMITI:
            return (
                False,
                f"Bu etkinlik için en fazla {MAKSIMUM_BILET_LIMITI} adet bilet alabilirsiniz.",
                [],
            )

        onayli_sayisi = baglanti.execute(
            """
            SELECT COUNT(*) FROM registrations
            WHERE event_id = ?
                AND status = 'confirmed'
            """,
            (event_id,),
        ).fetchone()[0]

        kalan = max(0, etkinlik.capacity - onayli_sayisi)

        if kalan <= 0:
            return False, "Bu etkinliğin kontenjanı dolmuştur.", []

        if kalan < adet:
            return (
                False,
                f"Yeterli boş yer yok. Kalan kontenjan: {kalan}",
                [],
            )

        yer_listesi = [
            yer.strip().upper() for yer in (secilen_yerler or []) if yer and yer.strip()
        ]

        duzen_tipi = (etkinlik.seating_type or "seated").strip().lower()

        if duzen_tipi == "standing" and len(yer_listesi) == 1 and adet > 1:
            yer_listesi = yer_listesi * adet

        if yer_listesi and len(yer_listesi) != adet:
            return (
                False,
                "Bilet sayısı ile seçilen yer sayısı eşleşmiyor.",
                [],
            )

        if (
            duzen_tipi == "seated"
            and yer_listesi
            and len(set(yer_listesi)) != len(yer_listesi)
        ):
            return (
                False,
                "Aynı koltuk birden fazla kez seçilemez.",
                [],
            )

        if yer_listesi:
            from collections import Counter

            from app.services.seating_service import (
                oturma_plani_olusturma,
            )

            yerler = oturma_plani_olusturma(
                etkinlik,
                layout_type=duzen_tipi,
            )

            yer_haritasi = {yer["code"].upper(): yer for yer in yerler}

            secim_sayilari = Counter(yer_listesi)

            for kod, secim_adedi in secim_sayilari.items():
                yer = yer_haritasi.get(kod)

                if yer is None:
                    return (
                        False,
                        f"Geçersiz koltuk veya bölge: {kod}",
                        [],
                    )

                if secim_adedi > yer["remaining"]:
                    return (
                        False,
                        f"Seçilen yerde yeterli boş alan yok: {kod}",
                        [],
                    )

        olusturulan_kodlar = []

        for idx, katilimci_adi in enumerate(isim_listesi):
            yer_kodu = yer_listesi[idx] if idx < len(yer_listesi) else None

            cursor = baglanti.execute(
                """
                INSERT INTO registrations (
                    user_id,
                    event_id,
                    attendee_name,
                    status,
                    seat_code
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    event_id,
                    katilimci_adi,
                    "confirmed",
                    yer_kodu,
                ),
            )

            registration_id = cursor.lastrowid

            kod = bilet_kodu_olusturma(
                registration_id=registration_id,
                event_id=event_id,
                index=idx + 1,
            )

            olusturulan_kodlar.append(kod)

        baglanti.commit()

        detay_parcalari = [
            (f"{adet} adet bilet oluşturuldu ({', '.join(olusturulan_kodlar)}).")
        ]

        if yer_listesi:
            detay_parcalari.append(f"Seçilen yerler: {', '.join(yer_listesi)}.")

        if tahmini_toplam_tutar is not None:
            detay_parcalari.append(f"Toplam: {float(tahmini_toplam_tutar):.2f} TL")

        return True, " ".join(detay_parcalari), olusturulan_kodlar

    finally:
        baglanti.close()

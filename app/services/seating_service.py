from __future__ import annotations

from veritabani import baglan


def ana_fiyat_al(event) -> float:
    for alan in ("price", "base_price", "ticket_price"):
        deger = getattr(event, alan, None)
        if deger is not None:
            try:
                return float(deger)
            except (TypeError, ValueError):
                return 0.0
    return 0.0


def etkinlik_duzen_tipi_al(event, layout_type: str | None = None) -> str:
    secim = (
        (layout_type or getattr(event, "seating_type", None) or "seated")
        .strip()
        .lower()
    )
    return "standing" if secim == "standing" else "seated"


def dolu_yer_kodlarini_al(event_id: int) -> list[str]:
    if not event_id:
        return []

    baglanti = baglan()
    try:
        kayitlar = baglanti.execute(
            """
            SELECT seat_code FROM registrations
            WHERE event_id = ? AND status = 'confirmed'
            """,
            (event_id,),
        ).fetchall()
    finally:
        baglanti.close()

    kodlar = []

    for kayit in kayitlar:
        ham_kod = kayit["seat_code"]

        if ham_kod:
            for parca in ham_kod.split(","):
                temiz = parca.strip().upper()
                if temiz:
                    kodlar.append(temiz)

    return kodlar


def oturma_plani_olusturma(event, layout_type: str | None = None) -> list[dict]:
    """
    Etkinlik düzenine ('seated' veya 'standing') göre referans sahne blok/koltuk planı üretir.
    """
    duzen = etkinlik_duzen_tipi_al(event, layout_type)
    kapasite = max(int(getattr(event, "capacity", 0) or 0), 1)
    ana_fiyat = ana_fiyat_al(event)

    event_id = getattr(event, "id", None)
    dolu_kodlar = dolu_yer_kodlarini_al(event_id) if event_id else []

    kalan_dolu_sayaci: dict[str, int] = {}
    for kod in dolu_kodlar:
        kalan_dolu_sayaci[kod] = kalan_dolu_sayaci.get(kod, 0) + 1

    if duzen == "standing":
        # (kod, bölge adı, fiyat farkı, kapasite oranı, slot/tier)
        blok_dagilimi = [
            ("VIP-BLOK", "VIP", 260.0, 0.10, "vip"),
            ("B1-BLOK", "B1 BLOK", 210.0, 0.12, "upper"),
            ("B-BLOK", "B BLOK", 200.0, 0.11, "upper"),
            ("A-BLOK", "A BLOK", 200.0, 0.11, "upper"),
            ("A1-BLOK", "A1 BLOK", 210.0, 0.12, "upper"),
            ("F-BLOK", "F BLOK", 150.0, 0.13, "lower"),
            ("E-BLOK", "E BLOK", 120.0, 0.10, "lower"),
            ("D-BLOK", "D BLOK", 120.0, 0.10, "lower"),
            ("C-BLOK", "C BLOK", 150.0, 0.11, "lower"),
        ]

        bolgeler: list[dict] = []
        toplam_atanan = 0

        for idx, (kod, bolge_adi, fiyat_farki, oran, slot) in enumerate(blok_dagilimi):
            if idx == len(blok_dagilimi) - 1:
                adet = max(1, kapasite - toplam_atanan)
            else:
                adet = max(1, round(kapasite * oran))
                if toplam_atanan + adet >= kapasite:
                    adet = max(1, kapasite - toplam_atanan - 1)
                toplam_atanan += adet

            dolu_adet = min(adet, kalan_dolu_sayaci.get(kod, 0))
            kalan_adet = max(0, adet - dolu_adet)

            bolgeler.append(
                {
                    "code": kod,
                    "zone": bolge_adi,
                    "kind": "zone",
                    "slot": slot,
                    "tier": "vip"
                    if slot == "vip"
                    else ("standart" if slot == "upper" else "arka"),
                    "price_diff": float(fiyat_farki),
                    "total_price": round(ana_fiyat + float(fiyat_farki), 2),
                    "occupied": kalan_adet <= 0,
                    "capacity": adet,
                    "remaining": kalan_adet,
                }
            )
        return bolgeler

    vip_sayisi = max(1, round(kapasite * 0.25)) if kapasite >= 4 else 1
    std_sayisi = max(0, round(kapasite * 0.45))
    if vip_sayisi + std_sayisi > kapasite:
        std_sayisi = max(0, kapasite - vip_sayisi)
    arka_sayisi = max(0, kapasite - vip_sayisi - std_sayisi)

    bolgeler_koltuk = [
        ("VIP", "VIP / En Ön", 250.0, vip_sayisi, "vip"),
        ("STD", "B1-B-A-A1 / Ön Sıra", 120.0, std_sayisi, "standart"),
        ("ARK", "F-E-D-C / Arka Sıra", 0.0, arka_sayisi, "arka"),
    ]

    koltuklar: list[dict] = []
    for kod, bolge_adi, fiyat_farki, adet, tier in bolgeler_koltuk:
        for i in range(1, adet + 1):
            yer_kodu = f"{kod}-{i:02d}"
            dolu_mu = False
            if kalan_dolu_sayaci.get(yer_kodu, 0) > 0:
                dolu_mu = True
                kalan_dolu_sayaci[yer_kodu] -= 1

            koltuklar.append(
                {
                    "code": yer_kodu,
                    "zone": bolge_adi,
                    "kind": "seat",
                    "tier": tier,
                    "price_diff": float(fiyat_farki),
                    "total_price": round(ana_fiyat + float(fiyat_farki), 2),
                    "occupied": dolu_mu,
                    "capacity": 1,
                    "remaining": 0 if dolu_mu else 1,
                }
            )

    return koltuklar

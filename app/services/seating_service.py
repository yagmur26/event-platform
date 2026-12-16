from __future__ import annotations

from app.models.registration import Registration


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
    secim = (layout_type or getattr(event, "seating_type", None) or "seated").strip().lower()
    return "standing" if secim == "standing" else "seated"


def dolu_yer_kodlarini_al(event_id: int) -> list[str]:
    """Onaylı kayıtlardaki seçilmiş koltuk veya bölge kodlarını döndürür."""
    if not event_id:
        return []

    kayitlar = Registration.query.filter_by(
        event_id=event_id,
        status="confirmed",
    ).all()

    kodlar: list[str] = []
    for kayit in kayitlar:
        ham_kod = getattr(kayit, "seat_code", None)
        if ham_kod:
            for parca in str(ham_kod).split(","):
                temiz = parca.strip().upper()
                if temiz:
                    kodlar.append(temiz)
    return kodlar


def oturma_plani_olusturma(event, layout_type: str | None = None) -> list[dict]:
    """
    Etkinlik düzenine ('seated' veya 'standing') göre koltuk veya bölge listesi üretir.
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
        blok_dagilimi = [
            ("SAHNE-ON", "Sahne Önü Alan", 200.0, 0.25),
            ("F-BLOK", "F Blok (Sahne Karşısı)", 150.0, 0.25),
            ("A-BLOK", "A-B Blok (Yan Sahne)", 100.0, 0.20),
            ("C-BLOK", "C-D Blok (Orta Alan)", 50.0, 0.15),
            ("GENEL-ALAN", "Genel Ayakta / Arka Alan", 0.0, 0.15),
        ]

        bolgeler: list[dict] = []
        toplam_atanan = 0

        for idx, (kod, bolge_adi, fiyat_farki, oran) in enumerate(blok_dagilimi):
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
        ("VIP", "En Ön / VIP", 250.0, vip_sayisi),
        ("STD", "Sahne Önü / Standart", 100.0, std_sayisi),
        ("ARK", "Arka Sıra / Balkon", 0.0, arka_sayisi),
    ]

    koltuklar: list[dict] = []
    for kod, bolge_adi, fiyat_farki, adet in bolgeler_koltuk:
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
                    "price_diff": float(fiyat_farki),
                    "total_price": round(ana_fiyat + float(fiyat_farki), 2),
                    "occupied": dolu_mu,
                    "capacity": 1,
                    "remaining": 0 if dolu_mu else 1,
                }
            )

    return koltuklar
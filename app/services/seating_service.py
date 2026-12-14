from app.models.event import Event
from app.models.registration import Registration

def ana_fiyat_al(event:Event):
    for alan in ("price"):
        deger = getattr(event,alan,None)
        if deger is not None:
            return float(deger)
        return 0.0


def oturma_plani_olusturma(event:Event,layout_type: str="seated")->list[dict]:
    kapasite = max(int(event.capacity or  0),1)
    ana_fiyat = ana_fiyat_al(event)
    dolu_sayisi=Registration.query.filter_by(
        event_id=event.id,
        status="confirmed",
    ).count()

    if layout_type == "standing":
        on_alan = max(1,round(kapasite*0.40)) if kapasite>=2 else 1
        arka_alan=max(0,kapasite - on_alan)
        bolgeler = [
            ("AYK-ON","Sahne Önü Ayakta",150.0 , on_alan),
            ("AYK-GNL", "Genel Ayakta Alan",0.0,arka_alan),
        ]
    else:
        vip_sayisi=max(1,round(kapasite*0.25)) if kapasite >=4 else 1
        orta_sayisi=max(0,round(kapasite*0.45))
        if vip_sayisi + orta_sayisi > kapasite:
            orta_sayisi = max(0,kapasite - vip_sayisi -orta_sayisi)
        arka_sayisi = max(0,kapasite - vip_sayisi -orta_sayisi)

        bolgeler=[
            ("VIP","En Ön / VIP", 250.0, vip_sayisi),
            ("STD","Sahne Önü / Standart",100.0,orta_sayisi),
            ("ARK", "Arka Sıra / Balkon", 0.0,arka_sayisi)
        ]
    yerler:list[dict] = []
    sira_no = 1

    for kod,bolge_adi,fiyat_farki,adet in bolgeler:
        for i in range(1,adet+1):
            yer_kodu=f"{kod}-{i:02d}"
            yerler.append(
                {
                    "code":yer_kodu,
                    "zone":bolge_adi,
                    "price_diff":fiyat_farki,
                    "total_price":ana_fiyat + fiyat_farki,
                    "occupied":sira_no <= dolu_sayisi,
                }
            )
        sira_no +=1
    return yerler
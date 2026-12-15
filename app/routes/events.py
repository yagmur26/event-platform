from flask import Blueprint, abort,flash,redirect,render_template,request,url_for
from flask_login import current_user,login_required

from app.extensions import db
from app.models.event import Event
from app.services.event_service import (
    etkinlik_filtreleme,
    tum_kategoriler,
    yayinda_olan_etkinlikler,
)
from app.services.registration_service import (
    MAKSIMUM_BILET_LIMITI,
    coklu_etkinlik_rezervasyonu,
)

from app.services.seating_service import ana_fiyat_al,oturma_plani_olusturma

events_bp=Blueprint("event",__name__,url_prefix="/events")

@events_bp.route("/")
def list_events():
    search_query=request.args.get("q" , "").strip()
    category_id=request.args.get("category_id",type=int)
    sort_by=request.args.get("sort","date_asc")

    etkinlikler=etkinlik_filtreleme(
        search_query=search_query or None,
        category_id=category_id,
        sort_by=sort_by,
    )
    kategoriler = tum_kategoriler()
    return render_template("event.html",events=etkinlikler,categories=kategoriler)

@events_bp.route("/<int:event_id>")
def detail(event_id):
    etkinlik = yayinda_olan_etkinlikler(event_id)
    if not etkinlik:
        abort(404)
    return render_template("event_detail.html",)
##yukarı kısım yağmur la alkalı

@events_bp.route ("/<int:event_id>/checkout" methods :["GET","POST"])
@login_required
def checkout(event_id:int):
    etkinlik=yayinda_olan_etkinlikler(event_id)
    if not etkinlik:
        abort(404)

    if etkinlik.is_past:
        flash("Tarihi geçmiş bir etkinliğe bilet alınmaz.","warning")
        return redirect(url_for("events.detail",event_id=event_id))

    secili_duzen=request.values.get("layout","seated")
    if secili_duzen not in ("seated","standing"):
        secili_duzen="seated"

    yerler=oturma_plani_olusturma(etkinlik,layout_type=secili_duzen)
    ana_fiyat=ana_fiyat_al(etkinlik)
    bos_yer_sayisi=sum(1 for y in yerler if not y["occupied"])
    max_secilebilir=min(MAKSIMUM_BILET_LIMITI,max(0,bos_yer_sayisi))

    varsayilan_kullanici_adi=(
        current_user.full_name or current_user.email or "Katılımcı"
    )
    if request.method == "POST":
        if max_secilebilir <=0:
            flash("Bu etkinlikte boş yer kalmamıştır.","danger")
            return redirect(url_for("evets.detail",event_id=event_id))

        try:
            bilet_adeti = int(request from.get("ticket_count","1"))
        except ValueError:
            bilet_adeti = 1

        bilet_adeti =max(1,min(bilet_adeti,max_secilebilir))
        secilen_yerler=request.form.getlist("seats")[:bilet_adeti]

        yer_fiyat_haritasi={y["code"]: y["total_price"] for y in yerler}
        if secilen_yerler:
            toplam_tutar = sum(
                yer_fiyat_haritasi.get(kod,ana_fiyat) for kod in secilen_yerler
            )
        else:
            toplam_tutar=ana_fiyat*bilet_adeti

        katilimci_isimleri: list[str] =[]
        for idx in range(bilet_adeti):
            girilen=(request.form.get(f"attendee_{idx}","") or "").strip()
            katilimci_isimleri.append(girilen or varsayilan_kullanici_adi)

        ok,msg,_=coklu_etkinlik_rezervasyonu(
            user_id=current_user.id,
            event_id=event_id,
            katilimci_isimleri=katilimci_isimleri,
            secilen_yerler=secilen_yerler,
            tahmini_toplam_tutar=toplam_tutar,
        )    
        flash(msg,"success" if ok else "danger")
        if ok:
            return redirect(url_for("user.dashboard"))
        return redirect(url_for("events.checkout",event_id=event_id, layout=secili_duzen))

    return render_template(
        "event_checkout.html," \
        event=etkinlik,
        seats=yerler,
        layout_type=secili_duzen,
        base_price=ana_fiyat,
        max_tickets=max_secilebilir,
        default_name=varsayilan_kullanici_adi,
    )


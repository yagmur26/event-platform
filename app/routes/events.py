from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import current_user, login_required

from app.extensions import db
from app.models.event import Event
from app.services.event_service import (
    etkinlik_filtreleme,
    tum_kategoriler,
    yayinda_olan_etkinlikler,
)
from app.services.registration_service import MAKSIMUM_BILET_LIMITI
from app.services.seating_service import (
    ana_fiyat_al,
    etkinlik_duzen_tipi_al,
    oturma_plani_olusturma,
)

events_bp = Blueprint("events", __name__, url_prefix="/events")


@events_bp.route("/")
def list_events():
    search_query = request.args.get("q", "").strip()
    category_id = request.args.get("category_id", type=int)
    sort_by = request.args.get("sort", "date_asc")

    etkinlikler = etkinlik_filtreleme(
        search_query=search_query or None,
        category_id=category_id,
        sort_by=sort_by,
    )
    kategoriler = tum_kategoriler()
    return render_template("events.html", events=etkinlikler, categories=kategoriler)


@events_bp.route("/<int:event_id>")
def detail(event_id):
    etkinlik = yayinda_olan_etkinlikler(event_id)
    if not etkinlik:
        abort(404)
    return render_template("event_detail.html", event=etkinlik)


@events_bp.route("/<int:event_id>/checkout", methods=["GET", "POST"])
@login_required
def checkout(event_id: int):
    etkinlik = db.session.get(Event, event_id)
    if not etkinlik:
        flash("Etkinlik bulunamadı.", "error")
        return redirect(url_for("events.list_events"))

    duzen_tipi = etkinlik_duzen_tipi_al(etkinlik)
    yerler = oturma_plani_olusturma(etkinlik, layout_type=duzen_tipi)
    ana_fiyat = ana_fiyat_al(etkinlik)

    bos_yer_sayisi = sum(1 for y in yerler if not y["occupied"])
    max_tickets = min(MAKSIMUM_BILET_LIMITI, max(0, bos_yer_sayisi))
    varsayilan_ad = getattr(current_user, "full_name", None) or getattr(
        current_user, "email", "Katılımcı"
    )

    if request.method == "POST":
        if max_tickets <= 0:
            flash("Bu etkinlik için boş koltuk veya alan kalmamıştır.", "error")
            return redirect(url_for("events.checkout", event_id=etkinlik.id))

        try:
            kisi_sayisi = int(request.form.get("ticket_count", "1"))
        except ValueError:
            kisi_sayisi = 1

        kisi_sayisi = max(1, min(max_tickets, kisi_sayisi))

        katilimci_isimleri = [
            request.form.get(f"attendee_{i}", "").strip() or varsayilan_ad
            for i in range(kisi_sayisi)
        ]

        secilen_yerler = [
            y.strip().upper() for y in request.form.getlist("seats") if y.strip()
        ]

        if not secilen_yerler:
            flash(
                "Ödeme aşamasına geçmek için en az bir bölge veya koltuk seçmelisiniz.",
                "error",
            )
            return redirect(url_for("events.checkout", event_id=etkinlik.id))

        if duzen_tipi == "standing" and len(secilen_yerler) == 1 and kisi_sayisi > 1:
            secilen_yerler = [secilen_yerler[0]] * kisi_sayisi

        fiyat_haritasi = {y["code"].upper(): float(y["total_price"]) for y in yerler}
        toplam_tutar = 0.0

        if duzen_tipi == "standing" and len(secilen_yerler) == 1:
            birim_fiyat = fiyat_haritasi.get(secilen_yerler[0], ana_fiyat)
            toplam_tutar = birim_fiyat * kisi_sayisi
        else:
            for i in range(kisi_sayisi):
                if i < len(secilen_yerler) and secilen_yerler[i] in fiyat_haritasi:
                    toplam_tutar += fiyat_haritasi[secilen_yerler[i]]
                else:
                    toplam_tutar += ana_fiyat

        # Ödeme ekranına seçimleri kayıpsız taşı
        pending_payloads = session.get("pending_checkouts", {})
        pending_payloads[str(etkinlik.id)] = {
            "ticket_count": kisi_sayisi,
            "attendees": katilimci_isimleri,
            "seats": secilen_yerler,
            "total_amount": round(float(toplam_tutar), 2),
        }
        session["pending_checkouts"] = pending_payloads
        session.modified = True

        return redirect(
            url_for(
                "payment.checkout",
                event_id=etkinlik.id,
                katilimci_adi=katilimci_isimleri[0],
            )
        )

    etkinlik_tarihi = getattr(etkinlik, "date", None) or getattr(
        etkinlik, "event_date", None
    )

    return render_template(
        "event_checkout.html",
        event=etkinlik,
        event_date=etkinlik_tarihi,
        layout_type=duzen_tipi,
        seats=yerler,
        base_price=ana_fiyat,
        max_tickets=max_tickets,
        default_name=varsayilan_ad,
    )

from datetime import date, datetime, timedelta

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

from app.models.event import TURKIYE_SAATI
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

    return render_template(
        "events.html",
        events=etkinlikler,
        categories=kategoriler,
    )


@events_bp.route("/calendar")
def calendar():
    today = datetime.now(TURKIYE_SAATI).date()
    start_str = request.args.get("start", "").strip()
    end_str = request.args.get("end", "").strip()

    try:
        start_date = (
            datetime.strptime(start_str, "%Y-%m-%d").date() if start_str else today
        )
    except ValueError:
        start_date = today

    try:
        end_date = (
            datetime.strptime(end_str, "%Y-%m-%d").date()
            if end_str
            else start_date + timedelta(days=6)
        )
    except ValueError:
        end_date = start_date + timedelta(days=6)

    end_date = max(end_date, start_date)

    query = (request.args.get("q") or "").strip().lower()
    category_id = request.args.get("category_id", type=int)

    raw_events = etkinlik_filtreleme(
        search_query=request.args.get("q", "").strip() or None,
        category_id=category_id,
        sort_by="date_asc",
    )

    grouped_events: dict[date, list[dict]] = {}

    for event in raw_events:
        title = str(getattr(event, "title", "") or "")
        venue = str(
            getattr(event, "venue", None) or getattr(event, "location", None) or ""
        )

        if query and query not in title.lower() and query not in venue.lower():
            continue

        ev_dt = getattr(event, "date", None) or getattr(event, "event_date", None)

        if isinstance(ev_dt, datetime):
            ev_date = ev_dt.date()
            ev_time = ev_dt.strftime("%H:%M")

        elif isinstance(ev_dt, date):
            ev_date = ev_dt
            ev_time = str(getattr(event, "event_time", None) or "20:00")

        else:
            ev_date = start_date
            ev_time = "20:00"

        if not (start_date <= ev_date <= end_date):
            continue

        grouped_events.setdefault(ev_date, []).append(
            {
                "event": event,
                "time": ev_time,
                "venue": venue,
            }
        )

    days_payload = []

    for d in sorted(grouped_events.keys()):
        items = sorted(grouped_events[d], key=lambda item: item["time"])

        days_payload.append(
            {
                "date": d,
                "items": items,
            }
        )

    return render_template(
        "event_calendar.html",
        days=days_payload,
        categories=tum_kategoriler(),
        start_date=start_date,
        end_date=end_date,
        today=today,
        prev_start=(start_date - timedelta(days=7)).isoformat(),
        prev_end=(end_date - timedelta(days=7)).isoformat(),
        next_start=(start_date + timedelta(days=7)).isoformat(),
        next_end=(end_date + timedelta(days=7)).isoformat(),
        q=request.args.get("q", ""),
        selected_category=category_id,
    )


@events_bp.route("/<int:event_id>")
def detail(event_id):
    etkinlik = yayinda_olan_etkinlikler(event_id)

    if not etkinlik:
        abort(404)

    return render_template("event_detail.html", event=etkinlik)


@events_bp.route("/<int:event_id>/checkout", methods=["GET", "POST"])
@login_required
def checkout(event_id: int):
    etkinlik = yayinda_olan_etkinlikler(event_id)

    if not etkinlik:
        flash("Etkinlik bulunamadı.", "error")
        return redirect(url_for("events.list_events"))

    if etkinlik.is_past:
        flash("Tarihi geçmiş etkinlikler için bilet alınamaz.", "error")
        return redirect(url_for("events.detail", event_id=etkinlik.id))

    duzen_tipi = etkinlik_duzen_tipi_al(etkinlik)
    yerler = oturma_plani_olusturma(etkinlik, layout_type=duzen_tipi)
    ana_fiyat = ana_fiyat_al(etkinlik)

    bos_yer_sayisi = sum(y["remaining"] for y in yerler)

    max_tickets = min(
        MAKSIMUM_BILET_LIMITI,
        etkinlik.available_seats,
        bos_yer_sayisi,
    )

    varsayilan_ad = getattr(current_user, "full_name", None) or getattr(
        current_user,
        "email",
        "Katılımcı",
    )

    if request.method == "POST":
        if max_tickets <= 0:
            flash(
                "Bu etkinlik için boş koltuk veya alan kalmamıştır.",
                "error",
            )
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

        if duzen_tipi == "standing" and len(secilen_yerler) == 1:
            secilen_yerler = secilen_yerler * kisi_sayisi

        if len(secilen_yerler) != kisi_sayisi:
            flash(
                "Bilet sayısı ile seçilen yer sayısı eşleşmiyor.",
                "error",
            )
            return redirect(url_for("events.checkout", event_id=etkinlik.id))

        yer_haritasi = {y["code"].upper(): y for y in yerler}

        for kod in set(secilen_yerler):
            yer = yer_haritasi.get(kod)

            if yer is None:
                flash("Geçersiz koltuk veya bölge seçildi.", "error")
                return redirect(url_for("events.checkout", event_id=etkinlik.id))

            if secilen_yerler.count(kod) > yer["remaining"]:
                flash("Seçilen yerde yeterli boş alan yok.", "error")
                return redirect(url_for("events.checkout", event_id=etkinlik.id))

        toplam_tutar = sum(
            float(yer_haritasi[kod]["total_price"]) for kod in secilen_yerler
        )

        pending_payloads = session.get("pending_checkouts", {})

        pending_payloads[str(etkinlik.id)] = {
            "ticket_count": kisi_sayisi,
            "attendees": katilimci_isimleri,
            "seats": secilen_yerler,
            "total_amount": round(toplam_tutar, 2),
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
        etkinlik,
        "event_date",
        None,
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

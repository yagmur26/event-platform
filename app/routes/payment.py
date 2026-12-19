from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.services.event_service import yayinda_olan_etkinlikler
from app.services.payment_service import odeme_islemi_yap
from app.services.registration_service import etkinlik_rezervasyonu

payment_bp = Blueprint("payment", __name__, url_prefix="/payment")


@payment_bp.route("/checkout/<int:event_id>", methods=["GET", "POST"])
@login_required  ##giriş yapmış kullanıcılar ödeme sayfasına gelebilir
def checkout(event_id: int):
    event = yayinda_olan_etkinlikler(event_id)
    if not event:
        flash("Etkinlik bulunmadı veya yanında değil.", "danger")
        return redirect(url_for("events.list_events"))

    if event.available_seats <= 0:
        flash("Bu etkinliğin kontenjanı dolmuştur.", "danger")
        return redirect(url_for("events.detail", event_id=event.id))

    katilimci_adi = (
        request.values.get("katilimci_adi", "").strip()
        or current_user.full_name
        or current_user.email
    )
    return render_template(
        "payment.html",
        event=event,
        katilimci_adi=katilimci_adi,
    )


@payment_bp.route("/process/<int:event_id>", methods=["POST"])
@login_required
def process(event_id: int):
    event = yayinda_olan_etkinlikler(event_id)
    if not event:
        flash("Etkinlik bulunamadı veya yayında değil.", "danger")
        return redirect(url_for("events.list_events"))

    katilimci_adi = (
        request.form.get("katilimci_adi", "").strip() or current_user.full_name
    )
    card_holder = request.form.get("card_holder", "")
    card_number = request.form.get("card_number", "")
    expiry_month = request.form.get("expiry_month", "")
    expiry_year = request.form.get("expiry_year", "")
    cvv = request.form.get("cvv", "")

    odeme_ok, odeme_mesaj = odeme_islemi_yap(
        amount=float(event.price or 0),
        card_holder=card_holder,
        card_number=card_number,
        expiry_month=expiry_month,
        expiry_year=expiry_year,
        cvv=cvv,
    )
    if not odeme_ok:
        flash(odeme_mesaj, "danger")
        return render_template(
            "payment.html",
            event=event,
            katilimci_adi=katilimci_adi,
            form_data={
                "card_holder": card_holder,
                "card_number": card_number,
                "expiry_month": expiry_month,
                "expiry_year": expiry_year,
            },
        ), 400

    rezervasyon_ok, rezervasyon_mesaj = etkinlik_rezervasyonu(
        current_user.id,
        event.id,
        katilimci_adi=katilimci_adi,
    )
    if not rezervasyon_ok:
        flash(rezervasyon_mesaj, "danger")
        return redirect(url_for("events.detail", event_id=event.id))

    flash(f"{odeme_mesaj} {rezervasyon_mesaj}", "success")
    return redirect(url_for("user.dashboard"))

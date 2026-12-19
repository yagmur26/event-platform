from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required

from app.services.event_service import yayinda_olan_etkinlikler
from app.services.payment_service import odeme_islemi_yap
from app.services.registration_service import (
    coklu_etkinlik_rezervasyonu,
    etkinlik_rezervasyonu,
)

payment_bp = Blueprint("payment", __name__, url_prefix="/payment")


def _bekleyen_secimi_al(event_id: int) -> dict | None:
    pending_payloads = session.get("pending_checkouts") or {}
    veri = pending_payloads.get(str(event_id))
    return veri if isinstance(veri, dict) else None


def _bekleyen_secimi_temizle(event_id: int) -> None:
    pending_payloads = session.get("pending_checkouts")
    if isinstance(pending_payloads, dict) and str(event_id) in pending_payloads:
        pending_payloads.pop(str(event_id), None)
        session["pending_checkouts"] = pending_payloads
        session.modified = True


@payment_bp.route("/checkout/<int:event_id>", methods=["GET", "POST"])
@login_required
def checkout(event_id: int):
    event = yayinda_olan_etkinlikler(event_id)
    if not event:
        flash("Etkinlik bulunamadı veya yayında değil.", "danger")
        return redirect(url_for("events.list_events"))

    if event.available_seats <= 0:
        flash("Bu etkinliğin kontenjanı dolmuştur.", "danger")
        return redirect(url_for("events.detail", event_id=event.id))

    secim = _bekleyen_secimi_al(event.id)
    katilimci_adi = (
        request.values.get("katilimci_adi", "").strip()
        or (secim.get("attendees", [None])[0] if secim else None)
        or current_user.full_name
        or current_user.email
    )
    tutar = (
        float(secim["total_amount"])
        if secim and "total_amount" in secim
        else float(event.price or 0)
    )

    return render_template(
        "payment.html",
        event=event,
        katilimci_adi=katilimci_adi,
        checkout_selection=secim,
        payment_amount=tutar,
    )


@payment_bp.route("/process/<int:event_id>", methods=["POST"])
@login_required
def process(event_id: int):
    event = yayinda_olan_etkinlikler(event_id)
    if not event:
        flash("Etkinlik bulunamadı veya yayında değil.", "danger")
        return redirect(url_for("events.list_events"))

    secim = _bekleyen_secimi_al(event.id)
    katilimci_adi = (
        request.form.get("katilimci_adi", "").strip()
        or (secim.get("attendees", [None])[0] if secim else None)
        or current_user.full_name
    )
    card_holder = request.form.get("card_holder", "")
    card_number = request.form.get("card_number", "")
    expiry_month = request.form.get("expiry_month", "")
    expiry_year = request.form.get("expiry_year", "")
    cvv = request.form.get("cvv", "")

    tutar = (
        float(secim["total_amount"])
        if secim and "total_amount" in secim
        else float(event.price or 0)
    )

    odeme_ok, odeme_mesaj = odeme_islemi_yap(
        amount=tutar,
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
            checkout_selection=secim,
            payment_amount=tutar,
            form_data={
                "card_holder": card_holder,
                "card_number": card_number,
                "expiry_month": expiry_month,
                "expiry_year": expiry_year,
            },
        ), 400

    if secim:
        katilimci_isimleri = secim.get("attendees") or [katilimci_adi]
        secilen_yerler = secim.get("seats") or []
        rezervasyon_ok, rezervasyon_mesaj, _ = coklu_etkinlik_rezervasyonu(
            user_id=current_user.id,
            event_id=event.id,
            katilimci_isimleri=katilimci_isimleri,
            secilen_yerler=secilen_yerler,
            tahmini_toplam_tutar=tutar,
        )
    else:
        rezervasyon_ok, rezervasyon_mesaj = etkinlik_rezervasyonu(
            current_user.id,
            event.id,
            katilimci_adi=katilimci_adi,
        )

    if not rezervasyon_ok:
        flash(rezervasyon_mesaj, "danger")
        return redirect(url_for("events.detail", event_id=event.id))

    _bekleyen_secimi_temizle(event.id)
    flash(f"{odeme_mesaj} {rezervasyon_mesaj}", "success")
    return redirect(url_for("user.dashboard"))

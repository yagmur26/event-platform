from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.services.registration_service import (
    bilet_kodu_olusturma,
    bilet_qr_url_al,
    etkinlik_rezervasyonu,
    kayit_iptali,
    kullanici_kayitlari_al,
)

user_bp = Blueprint("user", __name__, url_prefix="/user")


def _koltuk_etiketi_al(reg) -> str | None:
    for attr in ("seat_label", "seat_code", "seat_number", "koltuk_no"):
        val = getattr(reg, attr, None)
        if val:
            return str(val)

    seat = getattr(reg, "seat", None)
    if seat is not None:
        for attr in ("label", "code", "seat_number", "name"):
            val = getattr(seat, attr, None)
            if val:
                return str(val)

    return None


@user_bp.route("/dashboard")
@login_required
def dashboard():
    registrations = kullanici_kayitlari_al(current_user.id)
    bilet_bilgileri = [
        {
            "registration": reg,
            "code": bilet_kodu_olusturma(reg.id, reg.event_id),
            "qr_url": bilet_qr_url_al(reg),
            "seat_label": _koltuk_etiketi_al(reg),
        }
        for reg in registrations
    ]
    return render_template("user_dashboard.html", bilet_bilgileri=bilet_bilgileri)


@user_bp.route("/book/<int:event_id>", methods=["POST"])
@login_required
def bilet_rezervasyonu(event_id: int):
    katilimci_adi = request.form.get("katilimci_adi")
    success, message = etkinlik_rezervasyonu(
        current_user.id, event_id, katilimci_adi=katilimci_adi
    )
    flash(message, "success" if success else "danger")
    return redirect(url_for("user.dashboard"))


@user_bp.route("/cancel/<int:registration_id>", methods=["POST"])
@login_required
def bilet_iptali(registration_id: int):
    success, message = kayit_iptali(registration_id, current_user.id)
    flash(message, "success" if success else "danger")
    return redirect(url_for("user.dashboard"))

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models.event import Event
from app.models.favorite import Favorite
from app.services.registration_service import (
    bilet_kodu_olusturma,
    bilet_qr_url_al,
    etkinlik_rezervasyonu,
    kayit_iptali,
    kullanici_kayitlari_al,
)

user_bp = Blueprint("user", __name__, url_prefix="/user")


@user_bp.route("/dashboard")
@login_required
def dashboard():
    registrations = kullanici_kayitlari_al(current_user.id)
    bilet_bilgileri = [
        {
            "registration": reg,
            "code": bilet_kodu_olusturma(reg.id, reg.event_id),
            "qr_url": bilet_qr_url_al(reg),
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


@user_bp.route("/favoriler")
@login_required
def favorites():
    kayitlar = (
        Favorite.query.filter_by(user_id=current_user.id)
        .order_by(Favorite.created_at.desc())
        .all()
    )
    events = [item.event for item in kayitlar]
    favorite_ids = {item.event_id for item in kayitlar}
    return render_template("favorites.html", events=events, favorite_ids=favorite_ids)


@user_bp.route("/favori/<int:event_id>", methods=["POST"])
@login_required
def toggle_favorite(event_id: int):
    Event.query.get_or_404(event_id)
    mevcut = Favorite.query.filter_by(
        user_id=current_user.id, event_id=event_id
    ).first()

    if mevcut:
        db.session.delete(mevcut)
        db.session.commit()
        flash("Etkinlik favorilerden çıkarıldı.", "info")
    else:
        db.session.add(Favorite(user_id=current_user.id, event_id=event_id))
        db.session.commit()
        flash("Etkinlik favorilere eklendi.", "success")

    return redirect(request.referrer or url_for("user.favorites"))

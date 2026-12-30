import re

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models.event import Event
from app.models.favorite import Favorite
from app.models.user import User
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


@user_bp.route("/profil", methods=["GET", "POST"])
@login_required
def profil():
    if request.method == "POST":
        form_turu = request.form.get("form_turu", "profil")

        if form_turu == "sifre":
            return _sifre_degistir()

        ad = (request.form.get("ad") or "").strip()
        soyad = (request.form.get("soyad") or "").strip()
        ad_soyad = " ".join(parca for parca in (ad, soyad) if parca)
        telefon_ham = (request.form.get("telefon") or "").strip()
        telefon = "".join(ch for ch in telefon_ham if ch.isdigit())
        email = (request.form.get("email") or "").strip().lower()

        if telefon_ham and len(telefon) != 11:
            flash("Telefon numarası 11 haneli olmalıdır.", "danger")
            return redirect(url_for("user.profil"))

        if not ad_soyad or not email:
            flash("Ad, soyad ve e-posta alanları zorunludur.", "danger")
            return redirect(url_for("user.profil"))

        email_cakisma = User.query.filter(
            User.email == email,
            User.id != current_user.id,
        ).first()
        if email_cakisma:
            flash("Bu e-posta adresi başka bir hesapta kullanılıyor.", "danger")
            return redirect(url_for("user.profil"))

        current_user.full_name = ad_soyad
        current_user.phone = telefon or None
        current_user.email = email

        db.session.commit()
        flash("Profil bilgileriniz güncellendi.", "success")
        return redirect(url_for("user.profil"))

    ad_parcalari = (current_user.full_name or "").strip().split(None, 1)
    ad_degeri = ad_parcalari[0] if len(ad_parcalari) > 0 else ""
    soyad_degeri = ad_parcalari[1] if len(ad_parcalari) > 1 else ""

    return render_template(
        "profile.html",
        ad_degeri=ad_degeri,
        soyad_degeri=soyad_degeri,
    )


def _sifre_degistir():
    mevcut_sifre = request.form.get("mevcut_sifre") or ""
    yeni_sifre = request.form.get("yeni_sifre") or ""
    yeni_sifre_tekrar = request.form.get("yeni_sifre_tekrar") or ""

    sifre_dogru = (
        current_user.check_password(mevcut_sifre)
        if hasattr(current_user, "check_password")
        else current_user.sifre_kontrol(mevcut_sifre)
    )
    if not sifre_dogru:
        flash("Mevcut şifreniz hatalı.", "danger")
        return redirect(url_for("user.profil"))

    if len(yeni_sifre) < 6:
        flash("Yeni şifre en az 6 karakter olmalıdır.", "danger")
        return redirect(url_for("user.profil"))

    if not re.search(r"\d", yeni_sifre):
        flash("Yeni şifre en az bir rakam içermelidir.", "danger")
        return redirect(url_for("user.profil"))

    if not re.search(r"[^A-Za-z0-9]", yeni_sifre):
        flash("Yeni şifre en az bir özel karakter içermelidir.", "danger")
        return redirect(url_for("user.profil"))

    if yeni_sifre != yeni_sifre_tekrar:
        flash("Yeni şifreler birbiriyle eşleşmiyor.", "danger")
        return redirect(url_for("user.profil"))

    if hasattr(current_user, "set_password"):
        current_user.set_password(yeni_sifre)
    else:
        current_user.sifre_ayarla(yeni_sifre)

    db.session.commit()
    flash("Şifreniz başarıyla değiştirildi.", "success")
    return redirect(url_for("user.profil"))

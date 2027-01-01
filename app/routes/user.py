import re
import sqlite3

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required
from werkzeug.security import generate_password_hash

from app.models.event import Event
from app.services.registration_service import (
    bilet_kodu_olusturma,
    bilet_qr_url_al,
    etkinlik_rezervasyonu,
    kayit_iptali,
    kullanici_kayitlari_al,
)
from veritabani import baglan

user_bp = Blueprint("user", __name__, url_prefix="/user")


def _koltuk_etiketi_al(reg):
    return reg.seat_code or None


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

    return render_template(
        "user_dashboard.html",
        bilet_bilgileri=bilet_bilgileri,
    )


@user_bp.route("/book/<int:event_id>", methods=["POST"])
@login_required
def bilet_rezervasyonu(event_id):
    katilimci_adi = request.form.get("katilimci_adi")

    success, message = etkinlik_rezervasyonu(
        current_user.id,
        event_id,
        katilimci_adi=katilimci_adi,
    )

    flash(message, "success" if success else "danger")
    return redirect(url_for("user.dashboard"))


@user_bp.route("/cancel/<int:registration_id>", methods=["POST"])
@login_required
def bilet_iptali(registration_id):
    success, message = kayit_iptali(
        registration_id,
        current_user.id,
    )

    flash(message, "success" if success else "danger")
    return redirect(url_for("user.dashboard"))


@user_bp.route("/favoriler")
@login_required
def favorites():
    baglanti = baglan()

    try:
        kayitlar = baglanti.execute(
            """
            SELECT events.*
            FROM events
            INNER JOIN favorites
                ON events.id = favorites.event_id
            WHERE favorites.user_id = ?
            ORDER BY favorites.created_at DESC
            """,
            (current_user.id,),
        ).fetchall()
    finally:
        baglanti.close()

    events = [Event.from_row(kayit) for kayit in kayitlar]
    favorite_ids = {event.id for event in events}

    return render_template(
        "favorites.html",
        events=events,
        favorite_ids=favorite_ids,
    )


@user_bp.route("/favori/<int:event_id>", methods=["POST"])
@login_required
def toggle_favorite(event_id):
    baglanti = baglan()

    try:
        baglanti.execute("BEGIN IMMEDIATE")

        etkinlik = baglanti.execute(
            "SELECT id FROM events WHERE id = ?",
            (event_id,),
        ).fetchone()

        if etkinlik is None:
            abort(404)

        mevcut = baglanti.execute(
            """
            SELECT id FROM favorites
            WHERE user_id = ? AND event_id = ?
            """,
            (current_user.id, event_id),
        ).fetchone()

        if mevcut:
            baglanti.execute(
                "DELETE FROM favorites WHERE id = ?",
                (mevcut["id"],),
            )
            mesaj = "Etkinlik favorilerden çıkarıldı."
            kategori = "info"

        else:
            baglanti.execute(
                """
                INSERT INTO favorites (user_id, event_id)
                VALUES (?, ?)
                """,
                (current_user.id, event_id),
            )
            mesaj = "Etkinlik favorilere eklendi."
            kategori = "success"

        baglanti.commit()

    finally:
        baglanti.close()

    flash(mesaj, kategori)
    return redirect(url_for("user.favorites"))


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
            flash(
                "Telefon numarası 11 haneli olmalıdır.",
                "danger",
            )
            return redirect(url_for("user.profil"))

        if not ad_soyad or not email:
            flash(
                "Ad, soyad ve e-posta alanları zorunludur.",
                "danger",
            )
            return redirect(url_for("user.profil"))

        baglanti = baglan()

        try:
            email_cakisma = baglanti.execute(
                """
                SELECT id FROM users
                WHERE email = ? AND id != ?
                """,
                (email, current_user.id),
            ).fetchone()

            if email_cakisma:
                flash(
                    "Bu e-posta adresi başka bir hesapta kullanılıyor.",
                    "danger",
                )
                return redirect(url_for("user.profil"))

            baglanti.execute(
                """
                UPDATE users
                SET full_name = ?, phone = ?, email = ?
                WHERE id = ?
                """,
                (
                    ad_soyad,
                    telefon or None,
                    email,
                    current_user.id,
                ),
            )

            baglanti.commit()

        except sqlite3.IntegrityError:
            baglanti.rollback()
            flash("Profil bilgileri güncellenemedi.", "danger")
            return redirect(url_for("user.profil"))

        finally:
            baglanti.close()

        flash("Profil bilgileriniz güncellendi.", "success")
        return redirect(url_for("user.profil"))

    ad_parcalari = (current_user.full_name or "").strip().split(None, 1)

    ad_degeri = ad_parcalari[0] if ad_parcalari else ""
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

    if not current_user.check_password(mevcut_sifre):
        flash("Mevcut şifreniz hatalı.", "danger")
        return redirect(url_for("user.profil"))

    if len(yeni_sifre) < 6:
        flash(
            "Yeni şifre en az 6 karakter olmalıdır.",
            "danger",
        )
        return redirect(url_for("user.profil"))

    if not re.search(r"\d", yeni_sifre):
        flash(
            "Yeni şifre en az bir rakam içermelidir.",
            "danger",
        )
        return redirect(url_for("user.profil"))

    if not re.search(r"[^A-Za-z0-9]", yeni_sifre):
        flash(
            "Yeni şifre en az bir özel karakter içermelidir.",
            "danger",
        )
        return redirect(url_for("user.profil"))

    if yeni_sifre != yeni_sifre_tekrar:
        flash(
            "Yeni şifreler birbiriyle eşleşmiyor.",
            "danger",
        )
        return redirect(url_for("user.profil"))

    password_hash = generate_password_hash(yeni_sifre)

    baglanti = baglan()

    try:
        baglanti.execute(
            """
            UPDATE users
            SET password_hash = ?
            WHERE id = ?
            """,
            (password_hash, current_user.id),
        )

        baglanti.commit()

    finally:
        baglanti.close()

    flash("Şifreniz başarıyla değiştirildi.", "success")
    return redirect(url_for("user.profil"))

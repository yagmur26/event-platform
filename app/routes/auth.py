import sqlite3

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import (
    current_user,
    login_required,
    login_user,
    logout_user,
)

from app.models.user import User
from app.utils.validators import (
    gecerli_email,
    gecerli_sifre,
    gecerli_telefon,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    mode = request.args.get("mode", "login")
    return render_template("auth.html", mode=mode)


@auth_bp.route("/kayit", methods=["POST"])
def kayit():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    full_name = request.form.get("full_name", "").strip()
    phone = request.form.get("phone", "").strip()
    email = request.form.get("email", "").strip().lower()
    sifre = request.form.get("sifre", "")
    sozlesme_onay = request.form.get("sozlesme_onay")

    if not full_name or len(full_name) < 3:
        flash("Ad Soyad en az 3 karakter olmalıdır.", "danger")
        return redirect(url_for("auth.index", mode="kayit"))

    if not gecerli_telefon(phone):
        flash(
            "Telefon numarası 05 ile başlamalı ve 11 haneli olmalıdır.",
            "danger",
        )
        return redirect(url_for("auth.index", mode="kayit"))

    if not gecerli_email(email):
        flash("Geçerli bir e-posta adresi giriniz.", "danger")
        return redirect(url_for("auth.index", mode="kayit"))

    if not gecerli_sifre(sifre):
        flash(
            "Parola en az 8 karakter, bir büyük harf, bir küçük harf, "
            "bir rakam ve bir özel karakter içermelidir.",
            "danger",
        )
        return redirect(url_for("auth.index", mode="kayit"))

    if not sozlesme_onay:
        flash(
            "Kayıt olmak için sözleşme ve politika metinlerini kabul etmelisiniz.",
            "danger",
        )
        return redirect(url_for("auth.index", mode="kayit"))

    if User.email_ile_bul(email):
        flash("Bu e-posta adresi zaten kayıtlı.", "danger")
        return redirect(url_for("auth.index", mode="kayit"))

    try:
        yeni_kullanici = User.olustur(full_name, phone, email, sifre)
    except sqlite3.Error:
        flash("Kayıt sırasında bir hata oluştu.", "danger")
        return redirect(url_for("auth.index", mode="kayit"))

    login_user(yeni_kullanici)
    flash("Kayıt başarılı, hoş geldiniz!", "success")
    return redirect(url_for("main.index"))


@auth_bp.route("/giris", methods=["POST"])
def giris():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    email = request.form.get("email", "").strip().lower()
    sifre = request.form.get("sifre", "")

    kullanici = User.email_ile_bul(email)

    if not kullanici or not kullanici.check_password(sifre):
        flash("E-posta veya parola hatalı.", "danger")
        return redirect(url_for("auth.index", mode="login"))

    if not kullanici.is_active:
        flash("Hesabınız pasif durumdadır. Yönetici ile iletişime geçin.", "danger")
        return redirect(url_for("auth.index", mode="login"))

    login_user(kullanici)
    flash("Başarıyla giriş yaptınız.", "success")
    return redirect(url_for("main.index"))


@auth_bp.route("/cikis")
@login_required
def cikis():
    logout_user()
    flash("Başarıyla çıkış yaptınız.", "info")
    return redirect(url_for("main.index"))

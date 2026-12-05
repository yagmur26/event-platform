from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import (
    current_user,
    login_required,
    login_user,
    logout_user,
)

from app import db
from app.models.user import User
from app.utils.validators import gecerli_email, gecerli_sifre

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/")
def index():
    mevcut_kullanici = current_user
    if mevcut_kullanici.is_authenticated:  # Kullanıcı zaten giriş yaptıysa ana sayfaya yönlendir
        return redirect(url_for("main.index"))

    mode = request.args.get("mode", "login")
    return render_template("auth/auth.html", mode=mode)


@auth_bp.route("/kayit", methods=["POST"])
def kayit():
    mevcut_kullanici = current_user
    if mevcut_kullanici.is_authenticated:
        return redirect(url_for("main.index"))

    kullanici_adi = request.form.get("kullanici_adi", "").strip()
    email = request.form.get("email", "").strip().lower()
    sifre = request.form.get("sifre", "")

    if not kullanici_adi or len(kullanici_adi) < 3:
        flash("Kullanıcı adı en az 3 karakter olmalıdır.", "danger")
        return redirect(url_for("auth.index", mode="kayit"))

    if not gecerli_email(email):
        flash("Geçerli bir e-posta adresi giriniz.", "danger")
        return redirect(url_for("auth.index", mode="kayit"))

    if not gecerli_sifre(sifre):
        flash("Parola en az 6 karakter olmalıdır.", "danger")
        return redirect(url_for("auth.index", mode="kayit"))

    kayitli_kullanici = User.query.filter(
        (User.email == email) | (User.kullanici_adi == kullanici_adi)
    ).first()
    if kayitli_kullanici:
        flash("Bu e-posta adresi veya kullanıcı adı zaten kayıtlı.", "danger")
        return redirect(url_for("auth.index", mode="kayit"))

    yeni_kullanici = User(kullanici_adi=kullanici_adi, email=email)
    yeni_kullanici.set_password(sifre)  # Modelindeki parola hash metoduna göre düzenle

    db.session.add(yeni_kullanici)
    db.session.commit()

    login_user(yeni_kullanici)
    flash("Kayıt başarılı, hoş geldiniz!", "success")
    return redirect(url_for("main.index"))


@auth_bp.route("/giris", methods=["POST"])
def giris():
    mevcut_kullanici = current_user
    if mevcut_kullanici.is_authenticated:
        return redirect(url_for("main.index"))

    email = request.form.get("email", "").strip().lower()
    sifre = request.form.get("sifre", "")

    kullanici = User.query.filter_by(email=email).first()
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
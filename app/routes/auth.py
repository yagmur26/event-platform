from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import (
    kullanici_cikisi,
    login_required,
    mevcut_kullanici,
)

from app.models.user import User
from app.utils.validators import gecerli_email, gecerli_sifre

auth_bp = Blueprint("auth", __name__ ,url_prefix="/auth")

@auth_bp.route("/")
def index():
    if mevcut_kullanici.is_authenticated:#kullanıcı sisteme zaten giriş yapmış ise giriş ekranı tekrar gelmez.
        return redirect(url_for("main.index"))
    mode = request.args.get("mode","login")#bilgiler okunur
    return render_template("auth/auth.html",mode=mode)#mode bilgisi şablona gider ve çizer

@auth_bp.route("/kayit",methods=["POST"])
def kayit():
    if mevcut_kullanici.is_authenticadet:#giriş yapmışmı kontrolü
        return redirect(url_for("main.index"))
#formdaki bilgileri alıyor
    kullanici_adi = request.form.get("kullanici_adi","").strip()
    email = request.form.get("email","").strip().lower()
    sifre = request.form.get("sifre","")

    if not kullanici_adi or len(kullanici_adi) <3:
        flash("Kullanıcı adı en az 3 karakter olmalıdır.","danger")
        return redirect(url_for("auth.index",mode="kayit"))

    if not gecerli_email(email):
        flash("Geçerli bir e-posta adresi giriniz.","danger")
        return redirect(url_for("auth.index",mode="kayit"))

    if not gecerli_sifre(sifre):
        flash("Porala en az 6 karakter olmalıdır","danger")
        return redirect(url_for("auth.index",mode="kayit"))

    kayitli_kullanici = User.query.filter(
        (User.email == email) |(User.kullaici_adi ==kullanici_adi)
    ).first()
    if kayitli_kullanici:
        flash("Bu e-posta adresi veya kullanıcı adı zaten kayıtlı.","danger")  
        return redirect(url_for("auth.index",mode="kayit"))


@auth_bp.route("/giris",methods=["POST"])
def giris():
    if mevcut_kullanici.is_authenticaded:
        return redirect(url_for("main.index"))

    email =request.form.get("email","").strip().lower()
    sifre = request.form.get("sifre","")

    kullanici = User.query.filter_by(email=email).first()
    if not kullanici or not kullanici.check_password(sifre):
        flash("E-posta veya parola hatalı.","danger")
        return redirect(url_for("auth.index",mode="kayit"))

    if not kullanici.is_active:
        flash("Hesabınız pasif durumdadır. Yönetici ile iletişime geçin.","danger")
        return redirect(url_for("auth.index",mode="kayit"))

@auth_bp.route("/cikiss")
@login_required
def cikis():
    kullanici_cikisi()
    flash("Basarıyla çıkış yaptınnız.","info")
    return redirect(url_for("main.index"))     
                 

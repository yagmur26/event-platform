from app.models.user import User


def test_giris_kayit_sayfasi_acilir(client):
    response = client.get("/auth/")
    assert response.status_code == 200


def test_kayit_basarili_ve_ayni_kayit_engellenir(client, app):
    res = client.post(
        "/auth/kayit",
        data={
            "full_name": "Yeni Üye",
            "phone": "05551234567",
            "email": "yeni@example.com",
            "sifre": "Abc12!",
            "sozlesme_onay": "1",
        },
        follow_redirects=True,
    )

    assert res.status_code == 200
    assert "Kayıt başarılı, hoş geldiniz!" in res.get_data(as_text=True)

    with app.app_context():
        kullanici = User.email_ile_bul("yeni@example.com")

        assert kullanici is not None
        assert kullanici.full_name == "Yeni Üye"
        assert kullanici.phone == "05551234567"
        assert kullanici.check_password("Abc12!")

    client.get("/auth/cikis", follow_redirects=True)

    dup_res = client.post(
        "/auth/kayit",
        data={
            "full_name": "Yeni Üye",
            "phone": "05551234567",
            "email": "yeni@example.com",
            "sifre": "Abc12!",
            "sozlesme_onay": "1",
        },
        follow_redirects=True,
    )

    assert "zaten kayıtlı" in dup_res.get_data(as_text=True)


def test_kayit_sozlesme_onaysiz_engellenir(client):
    res = client.post(
        "/auth/kayit",
        data={
            "full_name": "Test Kullanıcı",
            "phone": "05551234567",
            "email": "onaysiz@example.com",
            "sifre": "Secret123!",
        },
        follow_redirects=True,
    )

    assert "sözleşme ve politika metinlerini kabul etmelisiniz" in (
        res.get_data(as_text=True)
    )


def test_kayit_dogrulama_hatalari(client):
    res_name = client.post(
        "/auth/kayit",
        data={
            "full_name": "A",
            "phone": "05551234567",
            "email": "ok@example.com",
            "sifre": "Secret123!",
            "sozlesme_onay": "1",
        },
        follow_redirects=True,
    )

    assert "Ad Soyad en az 3 karakter" in res_name.get_data(as_text=True)

    res_phone = client.post(
        "/auth/kayit",
        data={
            "full_name": "Test Kullanıcı",
            "phone": "0555123456789",
            "email": "ok@example.com",
            "sifre": "Secret123!",
            "sozlesme_onay": "1",
        },
        follow_redirects=True,
    )

    assert "Telefon numarası 05 ile başlamalı" in (res_phone.get_data(as_text=True))

    assert User.email_ile_bul("ok@example.com") is None

    res_email = client.post(
        "/auth/kayit",
        data={
            "full_name": "Test Kullanıcı",
            "phone": "05551234567",
            "email": "gecersiz-email",
            "sifre": "Secret123!",
            "sozlesme_onay": "1",
        },
        follow_redirects=True,
    )

    assert "Geçerli bir e-posta" in res_email.get_data(as_text=True)

    res_pass = client.post(
        "/auth/kayit",
        data={
            "full_name": "Test Kullanıcı",
            "phone": "05551234567",
            "email": "ok@example.com",
            "sifre": "Tes1!",
            "sozlesme_onay": "1",
        },
        follow_redirects=True,
    )

    assert "en az 6 karakter" in res_pass.get_data(as_text=True)
    assert res_pass.request.args.get("sifre_hatasi") == "1"
    assert User.email_ile_bul("ok@example.com") is None

    res_ozel = client.post(
        "/auth/kayit",
        data={
            "full_name": "Test Kullanıcı",
            "phone": "05551234567",
            "email": "ok@example.com",
            "sifre": "Secret123",
            "sozlesme_onay": "1",
        },
        follow_redirects=True,
    )

    assert "özel karakter" in res_ozel.get_data(as_text=True)
    assert res_ozel.request.args.get("sifre_hatasi") == "1"
    assert User.email_ile_bul("ok@example.com") is None


def test_giris_ve_cikis_akisi(client, app):
    client.post(
        "/auth/kayit",
        data={
            "full_name": "Girişçi Kullanıcı",
            "phone": "05559876543",
            "email": "giris@example.com",
            "sifre": "Password123!",
            "sozlesme_onay": "1",
        },
    )

    client.get("/auth/cikis", follow_redirects=True)

    bad_login = client.post(
        "/auth/giris",
        data={
            "email": "giris@example.com",
            "sifre": "yanlis",
        },
        follow_redirects=True,
    )

    assert "hatalı" in bad_login.get_data(as_text=True)

    good_login = client.post(
        "/auth/giris",
        data={
            "email": "giris@example.com",
            "sifre": "Password123!",
        },
        follow_redirects=True,
    )

    assert "Başarıyla giriş yaptınız." in good_login.get_data(as_text=True)

    logout_res = client.get(
        "/auth/cikis",
        follow_redirects=True,
    )

    assert "çıkış yaptınız" in logout_res.get_data(as_text=True)

from app.models.user import User


def test_giris_kayit_sayfasi_acilir(client):
    response = client.get("/auth/")
    assert response.status_code == 200


def test_kayit_basarili_ve_ayni_kayit_engellenir(client, app):
    res = client.post(
        "/auth/kayit",
        data={
            "kullanici_adi": "yeniuye",
            "email": "yeni@example.com",
            "sifre": "secret123",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert "Kayıt başarılı, hoş geldiniz!" in res.get_data(as_text=True)

    with app.app_context():
        kullanici = User.query.filter_by(email="yeni@example.com").first()
        assert kullanici is not None
        assert kullanici.full_name == "yeniuye"

    client.get("/auth/cikis", follow_redirects=True)

    dup_res = client.post(
        "/auth/kayit",
        data={
            "kullanici_adi": "yeniuye",
            "email": "yeni@example.com",
            "sifre": "secret123",
        },
        follow_redirects=True,
    )
    assert "zaten kayıtlı" in dup_res.get_data(as_text=True)


def test_kayit_dogrulama_hatalari(client):
    res_email = client.post(
        "/auth/kayit",
        data={
            "kullanici_adi": "testuser",
            "email": "gecersiz-email",
            "sifre": "secret123",
        },
        follow_redirects=True,
    )
    assert "Geçerli bir e-posta" in res_email.get_data(as_text=True)

    res_pass = client.post(
        "/auth/kayit",
        data={
            "kullanici_adi": "testuser",
            "email": "ok@example.com",
            "sifre": "123",
        },
        follow_redirects=True,
    )
    assert "en az 6 karakter" in res_pass.get_data(as_text=True)


def test_giris_ve_cikis_akisi(client, app):
    client.post(
        "/auth/kayit",
        data={
            "kullanici_adi": "girisci",
            "email": "giris@example.com",
            "sifre": "password123",
        },
    )
    client.get("/auth/cikis", follow_redirects=True)

    bad_login = client.post(
        "/auth/giris",
        data={"email": "giris@example.com", "sifre": "yanlis"},
        follow_redirects=True,
    )
    assert "hatalı" in bad_login.get_data(as_text=True)

    good_login = client.post(
        "/auth/giris",
        data={"email": "giris@example.com", "sifre": "password123"},
        follow_redirects=True,
    )
    assert "Başarıyla giriş yaptınız." in good_login.get_data(as_text=True)

    logout_res = client.get("/auth/cikis", follow_redirects=True)
    assert "çıkış yaptınız" in logout_res.get_data(as_text=True)

from app.models.user import User


def _giris_yap(client, email: str, sifre: str = "Test1234!"):
    resp = client.post(
        "/auth/giris",
        data={"email": email, "sifre": sifre},
        follow_redirects=True,
    )

    assert resp.status_code == 200
    return resp


def test_profil_sayfasi_giris_olmadan_yonlendirir(client):
    resp = client.get(
        "/user/profil",
        follow_redirects=False,
    )

    assert resp.status_code == 302


def test_profil_sayfasi_giris_sonrasi_acilir(client, sample_user):
    _giris_yap(client, email=sample_user.email)

    resp = client.get("/user/profil")

    assert resp.status_code == 200
    assert b"Profilim" in resp.data
    assert "Kullanıcı Adı".encode() not in resp.data


def test_profil_bilgileri_guncellenir(client, sample_user):
    _giris_yap(client, email=sample_user.email)

    resp = client.post(
        "/user/profil",
        data={
            "form_turu": "profil",
            "ad": "YeniAd",
            "soyad": "YeniSoyad",
            "email": "yeni@example.com",
            "telefon": "05551112233",
        },
        follow_redirects=True,
    )

    assert resp.status_code == 200
    assert "Profil bilgileriniz güncellendi.".encode() in resp.data

    guncel = User.id_ile_bul(sample_user.id)

    assert guncel is not None
    assert guncel.full_name == "YeniAd YeniSoyad"
    assert guncel.email == "yeni@example.com"
    assert guncel.phone == "05551112233"


def test_profil_hatali_telefon_engellenir(client, sample_user):
    _giris_yap(client, email=sample_user.email)

    resp = client.post(
        "/user/profil",
        data={
            "form_turu": "profil",
            "ad": "YeniAd",
            "soyad": "YeniSoyad",
            "email": sample_user.email,
            "telefon": "0555123456789",
        },
        follow_redirects=True,
    )

    assert resp.status_code == 200
    assert "Telefon numarası 05 ile başlamalı".encode() in resp.data

    guncel = User.id_ile_bul(sample_user.id)
    assert guncel.phone == sample_user.phone


def test_profil_cakisan_email_engellenir(client, sample_user, admin_user):
    _giris_yap(client, email=sample_user.email)

    resp = client.post(
        "/user/profil",
        data={
            "form_turu": "profil",
            "ad": "Test",
            "soyad": "Kullanici",
            "email": admin_user.email,
            "telefon": "",
        },
        follow_redirects=True,
    )

    assert resp.status_code == 200
    assert "Bu e-posta adresi başka bir hesapta kullanılıyor.".encode() in resp.data


def test_sifre_degistirme_yanlis_mevcut_sifre(client, sample_user):
    _giris_yap(client, email=sample_user.email)

    resp = client.post(
        "/user/profil",
        data={
            "form_turu": "sifre",
            "mevcut_sifre": "yanlis_sifre",
            "yeni_sifre": "YeniSifre123!",
            "yeni_sifre_tekrar": "YeniSifre123!",
        },
        follow_redirects=True,
    )

    assert resp.status_code == 200
    assert "Mevcut şifreniz hatalı.".encode() in resp.data


def test_sifre_degistirme_rakamsiz_engellenir(client, sample_user):
    _giris_yap(client, email=sample_user.email)

    resp = client.post(
        "/user/profil",
        data={
            "form_turu": "sifre",
            "mevcut_sifre": "Test1234!",
            "yeni_sifre": "SadeceHarf!",
            "yeni_sifre_tekrar": "SadeceHarf!",
        },
        follow_redirects=True,
    )

    assert resp.status_code == 200
    assert b"bir rakam" in resp.data
    assert resp.request.args.get("sifre_hatasi") == "1"

    guncel = User.id_ile_bul(sample_user.id)
    assert guncel.check_password("Test1234!")


def test_sifre_degistirme_ozel_karaktersiz_engellenir(client, sample_user):
    _giris_yap(client, email=sample_user.email)

    resp = client.post(
        "/user/profil",
        data={
            "form_turu": "sifre",
            "mevcut_sifre": "Test1234!",
            "yeni_sifre": "Sifre1234",
            "yeni_sifre_tekrar": "Sifre1234",
        },
        follow_redirects=True,
    )

    assert resp.status_code == 200
    assert "özel karakter".encode() in resp.data
    assert resp.request.args.get("sifre_hatasi") == "1"

    guncel = User.id_ile_bul(sample_user.id)
    assert guncel.check_password("Test1234!")


def test_sifre_degistirme_basarili(client, sample_user):
    _giris_yap(client, email=sample_user.email)

    resp = client.post(
        "/user/profil",
        data={
            "form_turu": "sifre",
            "mevcut_sifre": "Test1234!",
            "yeni_sifre": "Yeni1!",
            "yeni_sifre_tekrar": "Yeni1!",
        },
        follow_redirects=True,
    )

    assert resp.status_code == 200
    assert "Şifreniz başarıyla değiştirildi.".encode() in resp.data

    guncel = User.id_ile_bul(sample_user.id)

    assert guncel is not None
    assert guncel.check_password("Yeni1!")
    assert not guncel.check_password("Test1234!")

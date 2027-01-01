from app.models.registration import Registration
from veritabani import baglan


def _kayit_bul(user_id, event_id):
    baglanti = baglan()

    try:
        kayit = baglanti.execute(
            """
            SELECT * FROM registrations
            WHERE user_id = ? AND event_id = ?
            ORDER BY id
            LIMIT 1
            """,
            (user_id, event_id),
        ).fetchone()

        return Registration.from_row(kayit)

    finally:
        baglanti.close()


def test_kullanici_rotalari_giris_zorunlulugu(client, sample_event):
    res_dash = client.get("/user/dashboard")

    assert res_dash.status_code == 302
    assert "/auth" in res_dash.headers["Location"]

    res_book = client.post(
        f"/user/book/{sample_event.id}",
        data={"katilimci_adi": "Zeynep Kaya"},
    )

    assert res_book.status_code == 302
    assert "/auth" in res_book.headers["Location"]


def test_kullanici_paneli_ve_bilet_islemleri(client, sample_user, sample_event):
    giris_res = client.post(
        "/auth/giris",
        data={
            "email": sample_user.email,
            "sifre": "Test1234!",
        },
        follow_redirects=True,
    )

    assert giris_res.status_code == 200

    with client.session_transaction() as sess:
        assert sess.get("_user_id") == str(sample_user.id)

    # Kullanıcının henüz bileti yok.
    bos_panel_res = client.get("/user/dashboard")

    assert bos_panel_res.status_code == 200

    assert "Henüz hiç bilet almadınız" in (bos_panel_res.get_data(as_text=True))

    # Kullanıcı etkinliğe bilet alır.
    bilet_al_res = client.post(
        f"/user/book/{sample_event.id}",
        data={"katilimci_adi": "Zeynep Kaya"},
        follow_redirects=True,
    )

    assert bilet_al_res.status_code == 200

    html = bilet_al_res.get_data(as_text=True)

    assert sample_event.title in html
    assert "Zeynep Kaya" in html
    assert "data:image/svg+xml;base64," in html

    # Biletin veritabanına kaydedildiğini doğrula.
    reg = _kayit_bul(
        sample_user.id,
        sample_event.id,
    )

    assert reg is not None
    assert reg.status == "confirmed"
    assert reg.attendee_name == "Zeynep Kaya"

    # Kullanıcı biletini iptal eder.
    iptal_res = client.post(
        f"/user/cancel/{reg.id}",
        follow_redirects=True,
    )

    assert iptal_res.status_code == 200

    assert "İptal Edildi" in (iptal_res.get_data(as_text=True))

    # İptal işlemini veritabanından doğrula.
    guncel_kayit = Registration.id_ile_bul(reg.id)

    assert guncel_kayit.status == "cancelled"

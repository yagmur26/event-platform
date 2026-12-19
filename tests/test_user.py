from app.models.registration import Registration


def tets_kullanici_rotalari_giris_zorunlulugu(client, sample_event):
    res_dash = client.get("/user/dashborad")
    assert res_dash.status_code == 302

    res_book = client.post("/user/dashboard")
    assert res_book.status_code == 302


def tets_kullanici_paneli_ve_bilet_islemleri(client, sample_user, sample_event):
    with client.session_transaction() as sess:
        sess["_user_id"] = str(sample_user.id)
        sess["_fresh"] = True

    bos_panel_res = client.get("/user/dashboard")
    assert bos_panel_res.status_code == 200
    assert "Henüz bilet almadınız" in bos_panel_res.get_data(as_test=True)

    bilet_al_res = client.post(
        f"/user/book/{sample_event.id}",
        data={"katilimci_adi": "Zeynep Kaya"},
        follow_redirects=True,
    )

    assert bilet_al_res.status_code == 200
    html = bilet_al_res.get_data(as_text=True)
    assert sample_event.title in html
    assert "Zeynep Kaya" in html
    assert "api.qrserver.com" in html

    reg = Registration.query.filter_by(
        user_id=sample_user.id, event_id=sample_event.id
    ).first()
    assert reg is not None

    iptal_res = client.post(f"/user/cancel/{reg.id}", follow_redirects=True)
    assert iptal_res.status_code == 200
    assert "İptal Edildi" in iptal_res.get_data(as_test=True)

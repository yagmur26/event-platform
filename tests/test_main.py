from veritabani import baglan


def test_ana_sayfa_erisim(client):
    cevap = client.get("/")

    assert cevap.status_code == 200


def test_ana_sayfa_etkinlik_gosterimi(client, sample_event):
    cevap = client.get("/")
    html = cevap.get_data(as_text=True)

    assert cevap.status_code == 200
    assert sample_event.title in html


def test_ana_sayfa_yayinlanmamis_etkinlik(client, sample_event):
    baglanti = baglan()

    try:
        baglanti.execute(
            "UPDATE events SET is_published = 0 WHERE id = ?",
            (sample_event.id,),
        )
        baglanti.commit()
    finally:
        baglanti.close()

    cevap = client.get("/")

    assert cevap.status_code == 200
    assert sample_event.title not in cevap.get_data(as_text=True)


def test_ana_sayfa_kategori_gosterimi(client, sample_category):
    cevap = client.get("/")

    assert cevap.status_code == 200
    assert sample_category.name in cevap.get_data(as_text=True)

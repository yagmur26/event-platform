from kategori import (
    kategori_bul,
    kategori_ekle,
    kategori_sil,
    kategori_var_mi,
    tum_kategoriler,
)


def test_bos_kategori_listesi(app):
    kategoriler = tum_kategoriler()

    assert kategoriler == []


def test_kategori_ekleme(app):
    kategori_ekle("Konser")

    assert kategori_var_mi("Konser") is True

    kategoriler = tum_kategoriler()

    assert len(kategoriler) == 1
    assert kategoriler[0]["name"] == "Konser"
    assert kategoriler[0]["icon"] == "calendar"


def test_kategori_bulma(app, sample_category):
    kategori = kategori_bul(sample_category.id)

    assert kategori is not None
    assert kategori["name"] == sample_category.name


def test_olmayan_kategori_bulma(app):
    assert kategori_bul(999999) is None


def test_olmayan_kategori_kontrolu(app):
    assert kategori_var_mi("Olmayan Kategori") is False


def test_kategori_silme(app, sample_category):
    kategori_sil(sample_category.id)

    assert kategori_bul(sample_category.id) is None
    assert kategori_var_mi(sample_category.name) is False


def test_kategorileri_alfabetik_listeleme(app):
    kategori_ekle("Tiyatro")
    kategori_ekle("Konser")
    kategori_ekle("Festival")

    kategoriler = tum_kategoriler()
    adlar = [kategori["name"] for kategori in kategoriler]

    assert adlar == ["Festival", "Konser", "Tiyatro"]


def test_kategori_etkinlik_sayisi(app, sample_category, sample_event):
    kategori = kategori_bul(sample_category.id)

    assert kategori["etkinlik_sayisi"] == 1


def test_etkinligi_olmayan_kategori(app, sample_category):
    kategori = kategori_bul(sample_category.id)

    assert kategori["etkinlik_sayisi"] == 0

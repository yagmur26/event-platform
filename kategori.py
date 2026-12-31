"""Kategori tablosu icin SQL islemleri."""

from veritabani import baglan


def tum_kategoriler():
    """Kategorileri etkinlik sayilariyla birlikte ada gore listeler."""
    baglanti = baglan()
    satirlar = baglanti.execute(
        """
        SELECT categories.*, COUNT(events.id) AS etkinlik_sayisi
        FROM categories
        LEFT JOIN events ON events.category_id = categories.id
        GROUP BY categories.id
        ORDER BY categories.name
        """
    ).fetchall()
    baglanti.close()
    return satirlar


def kategori_bul(kategori_id):
    """Numarasi verilen kategoriyi etkinlik sayisiyla dondurur."""
    for kategori in tum_kategoriler():
        if kategori["id"] == kategori_id:
            return kategori
    return None


def kategori_var_mi(ad):
    """Ayni adda bir kategori olup olmadigini soyler."""
    baglanti = baglan()
    satir = baglanti.execute(
        "SELECT id FROM categories WHERE name = ?", (ad,)
    ).fetchone()
    baglanti.close()
    return satir is not None


def kategori_ekle(ad):
    """Yeni kategori kaydeder."""
    baglanti = baglan()
    baglanti.execute(
        "INSERT INTO categories (name, icon, created_at) "
        "VALUES (?, 'calendar', CURRENT_TIMESTAMP)",
        (ad,),
    )
    baglanti.commit()
    baglanti.close()


def kategori_sil(kategori_id):
    """Numarasi verilen kategoriyi siler."""
    baglanti = baglan()
    baglanti.execute("DELETE FROM categories WHERE id = ?", (kategori_id,))
    baglanti.commit()
    baglanti.close()

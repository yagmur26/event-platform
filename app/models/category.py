from veritabani import baglan


class Category:
    def __init__(self, id, name, description, icon, created_at):
        self.id = id
        self.name = name
        self.description = description
        self.icon = icon
        self.created_at = created_at

    @classmethod
    def id_ile_bul(cls, category_id):
        baglanti = baglan()

        try:
            satir = baglanti.execute(
                "SELECT * FROM categories WHERE id = ?",
                (category_id,),
            ).fetchone()
        finally:
            baglanti.close()

        if satir is None:
            return None

        return cls(
            id=satir["id"],
            name=satir["name"],
            description=satir["description"],
            icon=satir["icon"],
            created_at=satir["created_at"],
        )

    @property
    def has_events(self):
        baglanti = baglan()

        try:
            sonuc = baglanti.execute(
                "SELECT COUNT(*) FROM events WHERE category_id = ?",
                (self.id,),
            ).fetchone()

            return sonuc[0] > 0
        finally:
            baglanti.close()

    def __repr__(self):
        return f"<Category {self.name}>"

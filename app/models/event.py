from datetime import datetime, timedelta, timezone

from app.models.category import Category
from veritabani import baglan

TURKIYE_SAATI = timezone(timedelta(hours=3))


class Event:
    def __init__(self, row):
        self.id = row["id"]
        self.title = row["title"]
        self.description = row["description"]
        self.event_date = datetime.fromisoformat(row["event_date"])
        self.location = row["location"]
        self.capacity = row["capacity"]
        self.price = row["price"]
        self.image_filename = row["image_filename"]
        self.is_published = bool(row["is_published"])
        self.is_featured = bool(row["is_featured"])
        self.created_at = row["created_at"]
        self.seating_type = row["seating_type"]
        self.category_id = row["category_id"]

    @classmethod
    def from_row(cls, row):
        return cls(row) if row is not None else None

    @classmethod
    def id_ile_bul(cls, event_id):
        baglanti = baglan()
        try:
            row = baglanti.execute(
                "SELECT * FROM events WHERE id = ?",
                (event_id,),
            ).fetchone()
            return cls.from_row(row)
        finally:
            baglanti.close()

    @property
    def category(self):
        return Category.id_ile_bul(self.category_id)

    @property
    def registrations(self):
        from app.models.registration import Registration

        baglanti = baglan()
        try:
            rows = baglanti.execute(
                "SELECT * FROM registrations WHERE event_id = ?",
                (self.id,),
            ).fetchall()
            return [Registration.from_row(row) for row in rows]
        finally:
            baglanti.close()

    @property
    def image_url(self):
        raw = (self.image_filename or "").strip()

        if not raw or raw == "default_event.jpg":
            return "/static/images/default-event.jpg"

        if raw.startswith(("http://", "https://", "/")):
            return raw

        return f"/static/{raw.lstrip('/')}"

    @property
    def is_free(self):
        return self.price == 0 or self.price is None

    @property
    def confirmed_count(self):
        baglanti = baglan()
        try:
            sonuc = baglanti.execute(
                """
                SELECT COUNT(*) FROM registrations
                WHERE event_id = ? AND status = 'confirmed'
                """,
                (self.id,),
            ).fetchone()

            return sonuc[0]
        finally:
            baglanti.close()

    @property
    def remaining_seats(self):
        return max(0, self.capacity - self.confirmed_count)

    @property
    def is_full(self):
        return self.remaining_seats <= 0

    @property
    def is_past(self):
        simdi = datetime.now(TURKIYE_SAATI)

        if self.event_date.tzinfo is None:
            simdi = simdi.replace(tzinfo=None)

        return self.event_date <= simdi

    @property
    def date(self):
        return self.event_date

    @property
    def available_seats(self):
        return self.remaining_seats

    def __repr__(self):
        return f"<Event {self.title}>"

from datetime import datetime

from veritabani import baglan


class Registration:
    def __init__(self, row):
        self.id = row["id"]
        self.user_id = row["user_id"]
        self.event_id = row["event_id"]
        self.attendee_name = row["attendee_name"]
        self.status = row["status"]
        self.seat_code = row["seat_code"]

        self.registered_at = (
            datetime.fromisoformat(row["registered_at"])
            if row["registered_at"]
            else None
        )

    @classmethod
    def from_row(cls, row):
        return cls(row) if row is not None else None

    @classmethod
    def id_ile_bul(cls, registration_id):
        baglanti = baglan()

        try:
            row = baglanti.execute(
                "SELECT * FROM registrations WHERE id = ?",
                (registration_id,),
            ).fetchone()

            return cls.from_row(row)
        finally:
            baglanti.close()

    @property
    def user(self):
        from app.models.user import User

        return User.id_ile_bul(self.user_id)

    @property
    def event(self):
        from app.models.event import Event

        return Event.id_ile_bul(self.event_id)

    def __repr__(self):
        return (
            f"<Registration user={self.user_id} "
            f"event={self.event_id} status={self.status}>"
        )

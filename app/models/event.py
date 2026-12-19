from datetime import UTC, datetime

from app.extensions import db


class Event(db.Model):
    __tablename__ = "events"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    event_date = db.Column(db.DateTime, nullable=False, index=True)
    location = db.Column(db.String(200), nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False, default=0.0)
    image_filename = db.Column(
        db.String(255), nullable=True, default="default_event.jpg"
    )
    is_published = db.Column(db.Boolean, nullable=False, default=True)
    is_featured = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC))
    seating_type = db.Column(db.String(20), nullable=False, default="seated")

    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False)
    category = db.relationship("Category", back_populates="events")

    registrations = db.relationship(
        "Registration",
        back_populates="event",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    @property
    def image_url(self) -> str:
        raw = (self.image_filename or "").strip()
        if not raw or raw == "default_event.jpg":
            return "/static/images/default-event.jpg"
        if raw.startswith(("http://", "https://", "/")):
            return raw
        return f"/static/{raw.lstrip('/')}"

    @property
    def is_free(self) -> bool:
        return self.price == 0 or self.price is None

    @property
    def confirmed_count(self) -> int:
        return self.registrations.filter_by(status="confirmed").count()

    @property
    def remaining_seats(self) -> int:
        return max(0, self.capacity - self.confirmed_count)

    @property
    def is_full(self) -> bool:
        return self.remaining_seats <= 0

    @property
    def is_past(self) -> bool:
        now = datetime.now(UTC).replace(tzinfo=None)
        event_dt = (
            self.event_date.replace(tzinfo=None)
            if self.event_date.tzinfo
            else self.event_date
        )
        return event_dt < now

    @property
    def date(self):
        return self.event_date

    @property
    def available_seats(self) -> int:
        confirmed_count = sum(1 for r in self.registrations if r.status == "confirmed")
        return max(0, self.capacity - confirmed_count)

    def __repr__(self) -> str:
        return f"<Event {self.title}>"

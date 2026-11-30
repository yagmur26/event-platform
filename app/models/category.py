from datetime import datetime, timezone
from app.extensions import db


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    description = db.Column(db.String(255), nullable=True)
    icon = db.Column(db.String(50), nullable=True, default="calendar")
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    events = db.relationship(
        "Event",
        back_populates="category",
        lazy="dynamic",
    )

    @property
    def has_events(self) -> bool:
        return self.events.count() > 0

    def __repr__(self) -> str:
        return f"<Category {self.name}>"
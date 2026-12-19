from datetime import UTC, datetime

from app.extensions import db


class Favorite(db.Model):
    __tablename__ = "favorites"
    __table_args__ = (
        db.UniqueConstraint("user_id", "event_id", name="uq_favorite_user_event"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    event_id = db.Column(
        db.Integer, db.ForeignKey("events.id"), nullable=False, index=True
    )
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(UTC), nullable=False
    )

    user = db.relationship(
        "User",
        backref=db.backref("favorites", lazy="dynamic", cascade="all, delete-orphan"),
    )
    event = db.relationship(
        "Event",
        backref=db.backref(
            "favorited_by", lazy="dynamic", cascade="all, delete-orphan"
        ),
    )

    def __repr__(self) -> str:
        return f"<Favorite user={self.user_id} event={self.event_id}>"

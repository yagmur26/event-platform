from datetime import UTC, datetime

from app.extensions import db


class Registration(db.Model):
    __tablename__ = "registrations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id"), nullable=False)
    attendee_name = db.Column(db.String(120), nullable=True)
    status = db.Column(
        db.String(20), nullable=False, default="confirmed"
    )  # 'confirmed' veya 'cancelled'
    registered_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC))

    seat_code = db.Column(db.String(32), nullable=True, index=True)
    user = db.relationship("User", back_populates="registrations")
    event = db.relationship("Event", back_populates="registrations")

    def __repr__(self) -> str:
        return f"<Registration user={self.user_id} event={self.event_id} status={self.status}>"

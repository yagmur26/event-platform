from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from veritabani import baglan


class User(UserMixin):
    def __init__(self, id, full_name, phone, email, password_hash, role, is_active):
        self.id = id
        self.full_name = full_name
        self.phone = phone
        self.email = email
        self.password_hash = password_hash
        self.role = role
        self._is_active = bool(is_active)

    @classmethod
    def from_row(cls, row):
        if row is None:
            return None

        return cls(
            id=row["id"],
            full_name=row["full_name"],
            phone=row["phone"],
            email=row["email"],
            password_hash=row["password_hash"],
            role=row["role"],
            is_active=row["is_active"],
        )

    @classmethod
    def email_ile_bul(cls, email):
        baglanti = baglan()
        try:
            row = baglanti.execute(
                "SELECT * FROM users WHERE email = ?", (email,)
            ).fetchone()
            return cls.from_row(row)
        finally:
            baglanti.close()

    @classmethod
    def id_ile_bul(cls, user_id):
        baglanti = baglan()
        try:
            row = baglanti.execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            return cls.from_row(row)
        finally:
            baglanti.close()

    @classmethod
    def olustur(cls, full_name, phone, email, password):
        password_hash = generate_password_hash(password)

        baglanti = baglan()
        try:
            cursor = baglanti.execute(
                """
                INSERT INTO users (full_name, phone, email, password_hash)
                VALUES (?, ?, ?, ?)
                """,
                (full_name, phone, email, password_hash),
            )
            baglanti.commit()
            user_id = cursor.lastrowid
        finally:
            baglanti.close()

        return cls.id_ile_bul(user_id)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_active(self):
        return self._is_active

    @property
    def is_admin(self):
        return self.role == "admin"

    def __repr__(self):
        return f"<User {self.email} ({self.role})>"

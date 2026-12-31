"""SQLite veritabani baglantisi ve tablolari."""

import sqlite3

from flask import current_app

TABLOLAR = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        full_name TEXT NOT NULL,
        phone TEXT,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'user',
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS categories (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        description TEXT,
        icon TEXT DEFAULT 'calendar',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY,
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        event_date TEXT NOT NULL,
        location TEXT NOT NULL,
        capacity INTEGER NOT NULL,
        price REAL NOT NULL DEFAULT 0,
        image_filename TEXT DEFAULT 'default_event.jpg',
        is_published INTEGER NOT NULL DEFAULT 1,
        is_featured INTEGER NOT NULL DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        seating_type TEXT NOT NULL DEFAULT 'seated',
        category_id INTEGER NOT NULL REFERENCES categories (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS registrations (
        id INTEGER PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users (id),
        event_id INTEGER NOT NULL REFERENCES events (id),
        attendee_name TEXT,
        status TEXT NOT NULL DEFAULT 'confirmed',
        registered_at TEXT DEFAULT CURRENT_TIMESTAMP,
        seat_code TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS favorites (
        id INTEGER PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users (id),
        event_id INTEGER NOT NULL REFERENCES events (id),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (user_id, event_id)
    )
    """,
]


def baglan():
    """Veritabanina yeni bir baglanti acar."""
    baglanti = sqlite3.connect(current_app.config["VERITABANI"])
    baglanti.row_factory = sqlite3.Row
    return baglanti


def tablolari_olustur():
    """Eksik tablolari olusturur, var olan verileri silmez."""
    baglanti = baglan()
    for sorgu in TABLOLAR:
        baglanti.execute(sorgu)
    baglanti.commit()
    baglanti.close()

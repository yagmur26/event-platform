import sqlite3

import pytest

import veritabani
from veritabani import baglan, tablolari_olustur


def test_sqlite_baglantisi(app):
    baglanti = baglan()

    try:
        assert isinstance(baglanti, sqlite3.Connection)
        assert baglanti.row_factory == sqlite3.Row
    finally:
        baglanti.close()


def test_foreign_keys_aktif_mi(app):
    baglanti = baglan()

    try:
        sonuc = baglanti.execute("PRAGMA foreign_keys").fetchone()

        assert sonuc[0] == 1
    finally:
        baglanti.close()


def test_tablolar_olusturuldu_mu(app):
    baglanti = baglan()

    try:
        satirlar = baglanti.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table'
            """
        ).fetchall()

        tablolar = {satir["name"] for satir in satirlar}

        beklenen_tablolar = {
            "users",
            "categories",
            "events",
            "registrations",
            "favorites",
        }

        assert tablolar == beklenen_tablolar
    finally:
        baglanti.close()


def test_tablolari_olustur_verileri_silmez(app, sample_user):
    tablolari_olustur()

    baglanti = baglan()

    try:
        kullanici = baglanti.execute(
            "SELECT * FROM users WHERE id = ?",
            (sample_user.id,),
        ).fetchone()

        assert kullanici is not None
        assert kullanici["email"] == sample_user.email
    finally:
        baglanti.close()


def test_veritabani_butunlugu(app):
    baglanti = baglan()

    try:
        sonuc = baglanti.execute("PRAGMA integrity_check").fetchone()

        assert sonuc[0] == "ok"

        hatalar = baglanti.execute("PRAGMA foreign_key_check").fetchall()

        assert hatalar == []
    finally:
        baglanti.close()


def test_gecersiz_foreign_key_engellenir(app):
    baglanti = baglan()

    try:
        with pytest.raises(sqlite3.IntegrityError):
            baglanti.execute(
                """
                INSERT INTO registrations (
                    user_id, event_id
                )
                VALUES (?, ?)
                """,
                (999999, 999999),
            )
    finally:
        baglanti.close()


def test_tablo_olusturma_hatasinda_rollback(app, monkeypatch):
    monkeypatch.setattr(
        veritabani,
        "TABLOLAR",
        [
            "CREATE TABLE gecici_tablo (id INTEGER PRIMARY KEY)",
            "GECERSIZ SQL KOMUTU",
        ],
    )

    with pytest.raises(sqlite3.Error):
        tablolari_olustur()

    baglanti = baglan()

    try:
        sonuc = baglanti.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table' AND name = ?
            """,
            ("gecici_tablo",),
        ).fetchone()

        assert sonuc is None
    finally:
        baglanti.close()

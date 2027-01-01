from app.models.event import Event
from kategori import tum_kategoriler
from veritabani import baglan

__all__ = [
    "etkinlik_filtreleme",
    "tum_kategoriler",
    "yakin_etkinlikler",
    "yayinda_olan_etkinlikler",
]


def yakin_etkinlikler(limit=6):
    baglanti = baglan()

    try:
        rows = baglanti.execute(
            """
            SELECT * FROM events
            WHERE is_published = 1 AND is_featured = 1
            ORDER BY event_date ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

        if not rows:
            rows = baglanti.execute(
                """
                SELECT * FROM events
                WHERE is_published = 1
                ORDER BY event_date ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return [Event.from_row(row) for row in rows]

    finally:
        baglanti.close()


def etkinlik_filtreleme(
    search_query=None,
    category_id=None,
    sort_by="date_asc",
    limit=None,
):
    sorgu = """
        SELECT events.*
        FROM events
        LEFT JOIN categories
            ON events.category_id = categories.id
        WHERE events.is_published = 1
    """

    parametreler = []

    if search_query:
        aranan = f"%{search_query.strip()}%"

        sorgu += """
            AND (
                events.title LIKE ?
                OR events.location LIKE ?
                OR events.description LIKE ?
                OR categories.name LIKE ?
            )
        """

        parametreler.extend([aranan] * 4)

    if category_id:
        sorgu += " AND events.category_id = ?"
        parametreler.append(category_id)

    if sort_by == "price_asc":
        sorgu += " ORDER BY events.price ASC"

    elif sort_by == "price_desc":
        sorgu += " ORDER BY events.price DESC"

    else:
        sorgu += " ORDER BY events.event_date ASC"

    if limit is not None:
        sorgu += " LIMIT ?"
        parametreler.append(limit)

    baglanti = baglan()

    try:
        rows = baglanti.execute(
            sorgu,
            parametreler,
        ).fetchall()

        return [Event.from_row(row) for row in rows]

    finally:
        baglanti.close()


def yayinda_olan_etkinlikler(event_id):
    baglanti = baglan()

    try:
        row = baglanti.execute(
            """
            SELECT * FROM events
            WHERE id = ? AND is_published = 1
            """,
            (event_id,),
        ).fetchone()

        return Event.from_row(row)

    finally:
        baglanti.close()

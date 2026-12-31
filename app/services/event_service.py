from sqlalchemy import or_

from app.extensions import db
from app.models.category import Category
from app.models.event import Event
from kategori import tum_kategoriler

__all__ = [
    "etkinlik_filtreleme",
    "tum_kategoriler",
    "yakin_etkinlikler",
    "yayinda_olan_etkinlikler",
]


def yakin_etkinlikler(limit=6):
    featured = (
        Event.query.filter_by(is_published=True, is_featured=True)
        .order_by(Event.event_date.asc())
        .limit(limit)
        .all()
    )
    if featured:
        return featured

    return (
        Event.query.filter_by(is_published=True)
        .order_by(Event.event_date.asc())
        .limit(limit)
        .all()
    )


def etkinlik_filtreleme(
    search_query=None, category_id=None, sort_by="date_asc", limit=None
):
    query = Event.query.outerjoin(Category).filter(Event.is_published.is_(True))

    if search_query:
        pattern = f"%{search_query.strip()}%"
        query = query.filter(
            or_(
                Event.title.ilike(pattern),
                Event.location.ilike(pattern),
                Event.description.ilike(pattern),
                Category.name.ilike(pattern),
            )
        )
    if category_id:
        query = query.filter(Event.category_id == category_id)

    if sort_by == "price_asc":
        query = query.order_by(Event.price.asc())
    elif sort_by == "price_desc":
        query = query.order_by(Event.price.desc())
    else:
        query = query.order_by(Event.event_date.asc())

    if limit:
        query = query.limit(limit)

    return query.all()


def yayinda_olan_etkinlikler(event_id):
    return db.session.query(Event).filter_by(id=event_id, is_published=True).first()
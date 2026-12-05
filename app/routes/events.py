from flask import Blueprint, abort, render_template, request

from app.services.event_service import (
    etkinlik_filtreleme,
    tum_kategoriler,
    yayinda_olan_etkinlikler,
)

events_bp=Blueprint("events", __name__, url_prefix="/events")

@events_bp.route("/")
def list_events():
    search_query=request.args.get("q", "").strip()
    category_id=request.args.get("category_id", type=int)
    sort_by=request.args.get("sort","date_asc")

    etkinlikler=etkinlik_filtreleme(
        search_query=search_query or None,
        category_id=category_id,
        sort_by=sort_by,
    )
    kategoriler=tum_kategoriler()
    return render_template("events.html", events=etkinlikler, categories=kategoriler)

@events_bp.route("/<int:event_id>")
def detail(event_id):
    etkinlik=yayinda_olan_etkinlikler(event_id)
    if not etkinlik:
        abort(404)
    return render_template("event_detail.html", event=etkinlik)

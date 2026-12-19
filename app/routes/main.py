from flask import Blueprint, render_template

from app.services.event_service import etkinlik_filtreleme, tum_kategoriler

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    etkinlikler = etkinlik_filtreleme()[:6]
    kategoriler = tum_kategoriler()
    return render_template(
        "index.html",
        events=etkinlikler,
        categories=kategoriler,
        etkinlikler=etkinlikler,
        kategoriler=kategoriler,
    )

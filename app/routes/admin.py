import uuid
from datetime import datetime
from pathlib import Path

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models.category import Category
from app.models.event import Event
from app.models.registration import Registration
from app.models.user import User
from app.utils.decorators import admin_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

VALID_SEATING_TYPES = {"seated", "standing"}
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}


def _parse_seating_type(raw_value: str | None) -> str:
    value = (raw_value or "seated").strip().lower()
    return value if value in VALID_SEATING_TYPES else "seated"


def _save_uploaded_poster(file_storage) -> str | None:
    """Bilgisayardan seçilen görseli güvenli adla static/uploads/events altına kaydeder."""
    if not file_storage or not file_storage.filename:
        return None

    safe_name = secure_filename(file_storage.filename)
    ext = Path(safe_name).suffix.lower().lstrip(".")
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError("Yalnızca PNG, JPG, JPEG veya WEBP görselleri yüklenebilir.")

    upload_dir = Path(current_app.root_path) / "static" / "uploads" / "events"
    upload_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{uuid.uuid4().hex}.{ext}"
    file_storage.save(upload_dir / filename)
    return f"uploads/events/{filename}"


@admin_bp.route("/")
@admin_required
def dashboard():
    """Yönetici genel bakış ekranını gösterir."""
    stats = {
        "total_events": Event.query.count(),
        "total_categories": Category.query.count(),
        "total_users": User.query.count(),
        "total_registrations": Registration.query.filter_by(status="confirmed").count(),
    }
    recent_events = Event.query.order_by(Event.id.desc()).limit(5).all()
    return render_template(
        "admin_dashboard.html", stats=stats, recent_events=recent_events
    )


@admin_bp.route("/events", methods=["GET", "POST"])
@admin_required
def events():
    """Etkinlikleri listeler ve yeni etkinlik oluşturur."""
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        location = request.form.get("location", "").strip()
        date_str = request.form.get("date", "").strip()
        description = request.form.get("description", "").strip()
        image_url = request.form.get("image_url", "").strip()
        image_file = request.files.get("image_file")
        price = request.form.get("price", type=float) or 0.0
        capacity = request.form.get("capacity", type=int) or 100
        category_id = request.form.get("category_id", type=int)
        seating_type = _parse_seating_type(request.form.get("seating_type"))

        if not title or not location or not date_str:
            flash("Başlık, mekan ve tarih alanları zorunludur.", "danger")
            return redirect(url_for("admin.events"))

        try:
            uploaded_path = _save_uploaded_poster(image_file)
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("admin.events"))

        resolved_image = uploaded_path or image_url or "default_event.jpg"

        new_event = Event(
            title=title,
            description=description,
            location=location,
            event_date=datetime.fromisoformat(date_str),
            price=price,
            capacity=capacity,
            category_id=category_id,
            seating_type=seating_type,
            image_filename=resolved_image,
            is_published=True,
        )
        db.session.add(new_event)
        db.session.commit()
        flash("Etkinlik başarıyla yayınlandı.", "success")
        return redirect(url_for("admin.events"))

    all_events = Event.query.order_by(Event.event_date.desc()).all()
    all_categories = Category.query.order_by(Category.name.asc()).all()
    return render_template(
        "admin_events.html", events=all_events, categories=all_categories
    )


@admin_bp.route("/events/edit/<int:event_id>", methods=["GET", "POST"])
@admin_required
def edit_event(event_id):
    """Mevcut bir etkinliğin bilgilerini düzenler ve günceller."""
    event = db.session.get(Event, event_id)
    if not event:
        flash("Etkinlik bulunamadı.", "danger")
        return redirect(url_for("admin.events"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        location = request.form.get("location", "").strip()
        date_str = request.form.get("date", "").strip()

        if not title or not location or not date_str:
            flash("Başlık, mekan ve tarih alanları zorunludur.", "danger")
            return redirect(url_for("admin.edit_event", event_id=event.id))

        image_file = request.files.get("image_file")
        try:
            uploaded_path = _save_uploaded_poster(image_file)
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("admin.edit_event", event_id=event.id))

        event.title = title
        event.location = location
        event.event_date = datetime.fromisoformat(date_str)
        event.description = request.form.get("description", "").strip()
        image_url = request.form.get("image_url", "").strip()
        if uploaded_path:
            event.image_filename = uploaded_path
        elif image_url:
            event.image_filename = image_url
        event.price = request.form.get("price", type=float) or 0.0
        event.capacity = request.form.get("capacity", type=int) or event.capacity
        event.category_id = (
            request.form.get("category_id", type=int) or event.category_id
        )
        event.seating_type = _parse_seating_type(request.form.get("seating_type"))
        event.is_published = bool(request.form.get("is_published"))

        db.session.commit()
        flash("Etkinlik başarıyla güncellendi.", "success")
        return redirect(url_for("admin.events"))

    all_categories = Category.query.order_by(Category.name.asc()).all()
    return render_template(
        "admin_edit_event.html", event=event, categories=all_categories
    )


@admin_bp.route("/events/toggle-publish/<int:event_id>", methods=["POST"])
@admin_required
def toggle_publish_event(event_id):
    """Etkinliği silmeden Yayında / Taslak durumları arasında geçiş yaptırır."""
    event = db.session.get(Event, event_id)
    if event:
        event.is_published = not event.is_published
        db.session.commit()
        flash("Etkinlik yayın durumu güncellendi.", "info")
    return redirect(url_for("admin.events"))


@admin_bp.route("/events/delete/<int:event_id>", methods=["POST"])
@admin_required
def delete_event(event_id):
    """Belirtilen ID'ye sahip etkinliği siler."""
    event = db.session.get(Event, event_id)
    if event:
        db.session.delete(event)
        db.session.commit()
        flash("Etkinlik silindi.", "info")
    return redirect(url_for("admin.events"))


@admin_bp.route("/categories", methods=["GET", "POST"])
@admin_required
def categories():
    """Kategorileri listeler ve yeni kategori ekler."""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Kategori adı boş olamaz.", "danger")
        elif Category.query.filter_by(name=name).first():
            flash("Bu kategori zaten mevcut.", "warning")
        else:
            db.session.add(Category(name=name))
            db.session.commit()
            flash("Kategori eklendi.", "success")
        return redirect(url_for("admin.categories"))

    all_categories = Category.query.order_by(Category.name.asc()).all()
    return render_template("admin_categories.html", categories=all_categories)


@admin_bp.route("/categories/delete/<int:category_id>", methods=["POST"])
@admin_required
def delete_category(category_id):
    """Altında etkinlik yoksa kategoriyi siler; varsa uyarı verip korur."""
    category = db.session.get(Category, category_id)
    if category:
        if category.events.count() > 0:
            flash("Bu kategoriye ait etkinlikler olduğu için silinemez.", "danger")
        else:
            db.session.delete(category)
            db.session.commit()
            flash("Kategori silindi.", "info")
    return redirect(url_for("admin.categories"))


@admin_bp.route("/users")
@admin_required
def users():
    """Sistemdeki tüm kullanıcıları listeler."""
    all_users = User.query.order_by(User.id.asc()).all()
    return render_template("admin_users.html", users=all_users)


@admin_bp.route("/users/toggle/<int:user_id>", methods=["POST"])
@admin_required
def toggle_user(user_id):
    """Kullanıcının aktif/pasif durumunu değiştirir (admin kendini pasif yapamaz)."""
    user = db.session.get(User, user_id)
    if user and user.id != current_user.id:
        user.is_active = not user.is_active
        db.session.commit()
        flash("Kullanıcı durumu güncellendi.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/participants")
@admin_required
def participants():
    """Tüm bilet rezervasyonlarını ve katılımcıları listeler."""
    registrations = Registration.query.order_by(Registration.id.desc()).all()
    return render_template("admin_participants.html", registrations=registrations)


@admin_bp.route("/participants/cancel/<int:registration_id>", methods=["POST"])
@admin_required
def cancel_participant(registration_id):
    """Admin yetkisiyle bir bilet rezervasyonunu iptal eder."""
    reg = db.session.get(Registration, registration_id)
    if reg and reg.status != "cancelled":
        reg.status = "cancelled"
        db.session.commit()
        flash("Bilet rezervasyonu iptal edildi.", "info")
    return redirect(url_for("admin.participants"))

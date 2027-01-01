import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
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

from app.models.event import Event
from app.models.registration import Registration
from app.models.user import User
from app.utils.decorators import admin_required
from kategori import (
    kategori_bul,
    kategori_ekle,
    kategori_sil,
    kategori_var_mi,
    tum_kategoriler,
)
from veritabani import baglan

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

VALID_SEATING_TYPES = {"seated", "standing"}
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

TURKIYE_SAATI = timezone(timedelta(hours=3))


def _simdiki_zaman():
    return datetime.now(TURKIYE_SAATI).replace(tzinfo=None)


def _minimum_etkinlik_tarihi():
    simdi = _simdiki_zaman()
    sonraki_dakika = simdi.replace(second=0, microsecond=0) + timedelta(minutes=1)
    return sonraki_dakika.isoformat(timespec="minutes")


def _etkinlik_tarihi_dogrula(date_str):
    try:
        tarih = datetime.fromisoformat(date_str)
    except ValueError as exc:
        raise ValueError("Geçerli bir tarih ve saat giriniz.") from exc

    if tarih.tzinfo is not None or ("T" not in date_str and " " not in date_str):
        raise ValueError("Geçerli bir yerel tarih ve saat giriniz.")

    if tarih <= _simdiki_zaman():
        raise ValueError("Etkinlik tarihi ve saati gelecekte olmalıdır.")

    return tarih


def _parse_seating_type(raw_value: str | None) -> str:
    value = (raw_value or "seated").strip().lower()
    return value if value in VALID_SEATING_TYPES else "seated"


def _save_uploaded_poster(file_storage) -> str | None:
    """Seçilen görseli güvenli dosya adıyla kaydeder."""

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

    baglanti = baglan()

    try:
        stats = {
            "total_events": baglanti.execute("SELECT COUNT(*) FROM events").fetchone()[
                0
            ],
            "total_categories": baglanti.execute(
                "SELECT COUNT(*) FROM categories"
            ).fetchone()[0],
            "total_users": baglanti.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "total_registrations": baglanti.execute(
                """
                SELECT COUNT(*) FROM registrations
                WHERE status = 'confirmed'
                """
            ).fetchone()[0],
        }

        kayitlar = baglanti.execute(
            """
            SELECT * FROM events
            ORDER BY id DESC
            LIMIT 5
            """
        ).fetchall()

        recent_events = [Event.from_row(kayit) for kayit in kayitlar]

    finally:
        baglanti.close()

    return render_template(
        "admin_dashboard.html",
        stats=stats,
        recent_events=recent_events,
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

        price = request.form.get("price", type=float, default=0.0)
        capacity = request.form.get("capacity", type=int, default=100)
        category_id = request.form.get("category_id", type=int)

        seating_type = _parse_seating_type(request.form.get("seating_type"))

        if not title or not location or not date_str:
            flash(
                "Başlık, mekan ve tarih alanları zorunludur.",
                "danger",
            )
            return redirect(url_for("admin.events"))

        if price < 0 or capacity <= 0:
            flash("Fiyat veya kapasite geçersiz.", "danger")
            return redirect(url_for("admin.events"))

        if not category_id or not kategori_bul(category_id):
            flash("Geçerli bir kategori seçiniz.", "danger")
            return redirect(url_for("admin.events"))

        try:
            event_date = _etkinlik_tarihi_dogrula(date_str)
            uploaded_path = _save_uploaded_poster(image_file)

        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("admin.events"))

        resolved_image = uploaded_path or image_url or "default_event.jpg"

        baglanti = baglan()

        try:
            baglanti.execute(
                """
                INSERT INTO events (
                    title,
                    description,
                    location,
                    event_date,
                    price,
                    capacity,
                    category_id,
                    seating_type,
                    image_filename,
                    is_published,
                    is_featured
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0)
                """,
                (
                    title,
                    description,
                    location,
                    event_date.isoformat(sep=" "),
                    price,
                    capacity,
                    category_id,
                    seating_type,
                    resolved_image,
                ),
            )

            baglanti.commit()

        except sqlite3.IntegrityError:
            baglanti.rollback()
            flash("Etkinlik oluşturulamadı.", "danger")
            return redirect(url_for("admin.events"))

        finally:
            baglanti.close()

        flash("Etkinlik başarıyla yayınlandı.", "success")
        return redirect(url_for("admin.events"))

    baglanti = baglan()

    try:
        kayitlar = baglanti.execute(
            """
            SELECT * FROM events
            ORDER BY event_date DESC
            """
        ).fetchall()

        all_events = [Event.from_row(kayit) for kayit in kayitlar]

    finally:
        baglanti.close()

    all_categories = tum_kategoriler()

    return render_template(
        "admin_events.html",
        events=all_events,
        categories=all_categories,
        minimum_tarih=_minimum_etkinlik_tarihi(),
    )


@admin_bp.route("/events/edit/<int:event_id>", methods=["GET", "POST"])
@admin_required
def edit_event(event_id):
    """Mevcut etkinliği düzenler."""

    event = Event.id_ile_bul(event_id)

    if not event:
        flash("Etkinlik bulunamadı.", "danger")
        return redirect(url_for("admin.events"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        location = request.form.get("location", "").strip()
        date_str = request.form.get("date", "").strip()
        description = request.form.get("description", "").strip()
        image_url = request.form.get("image_url", "").strip()
        image_file = request.files.get("image_file")

        price = request.form.get("price", type=float, default=0.0)

        capacity = request.form.get("capacity", type=int, default=event.capacity)

        category_id = request.form.get(
            "category_id",
            type=int,
            default=event.category_id,
        )

        seating_type = _parse_seating_type(request.form.get("seating_type"))

        is_published = int(bool(request.form.get("is_published")))

        if not title or not location or not date_str:
            flash(
                "Başlık, mekan ve tarih alanları zorunludur.",
                "danger",
            )
            return redirect(url_for("admin.edit_event", event_id=event_id))

        if price < 0 or capacity <= 0:
            flash("Fiyat veya kapasite geçersiz.", "danger")
            return redirect(url_for("admin.edit_event", event_id=event_id))

        if not kategori_bul(category_id):
            flash("Geçerli bir kategori seçiniz.", "danger")
            return redirect(url_for("admin.edit_event", event_id=event_id))

        try:
            event_date = _etkinlik_tarihi_dogrula(date_str)
            uploaded_path = _save_uploaded_poster(image_file)

        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("admin.edit_event", event_id=event_id))

        resolved_image = uploaded_path or image_url or event.image_filename

        baglanti = baglan()

        try:
            baglanti.execute("BEGIN IMMEDIATE")

            onayli_bilet_sayisi = baglanti.execute(
                """
                SELECT COUNT(*) FROM registrations
                WHERE event_id = ? AND status = 'confirmed'
                """,
                (event_id,),
            ).fetchone()[0]

            if capacity < onayli_bilet_sayisi:
                flash(
                    "Kapasite, satılan bilet sayısından az olamaz.",
                    "danger",
                )
                return redirect(url_for("admin.edit_event", event_id=event_id))

            if onayli_bilet_sayisi and (
                seating_type != event.seating_type or capacity != event.capacity
            ):
                flash(
                    "Bilet satılmış etkinliğin kapasitesi veya "
                    "oturma düzeni değiştirilemez.",
                    "danger",
                )
                return redirect(url_for("admin.edit_event", event_id=event_id))

            baglanti.execute(
                """
                UPDATE events
                SET title = ?,
                    location = ?,
                    event_date = ?,
                    description = ?,
                    image_filename = ?,
                    price = ?,
                    capacity = ?,
                    category_id = ?,
                    seating_type = ?,
                    is_published = ?
                WHERE id = ?
                """,
                (
                    title,
                    location,
                    event_date.isoformat(sep=" "),
                    description,
                    resolved_image,
                    price,
                    capacity,
                    category_id,
                    seating_type,
                    is_published,
                    event_id,
                ),
            )

            baglanti.commit()

        except sqlite3.IntegrityError:
            baglanti.rollback()
            flash("Etkinlik güncellenemedi.", "danger")
            return redirect(url_for("admin.edit_event", event_id=event_id))

        finally:
            baglanti.close()

        flash("Etkinlik başarıyla güncellendi.", "success")
        return redirect(url_for("admin.events"))

    return render_template(
        "admin_edit_event.html",
        event=event,
        categories=tum_kategoriler(),
        minimum_tarih=_minimum_etkinlik_tarihi(),
    )


@admin_bp.route(
    "/events/toggle-publish/<int:event_id>",
    methods=["POST"],
)
@admin_required
def toggle_publish_event(event_id):
    """Etkinliğin yayın durumunu değiştirir."""

    baglanti = baglan()

    try:
        cursor = baglanti.execute(
            """
            UPDATE events
            SET is_published = CASE
                WHEN is_published = 1 THEN 0
                ELSE 1
            END
            WHERE id = ?
            """,
            (event_id,),
        )

        baglanti.commit()

        if cursor.rowcount:
            flash("Etkinlik yayın durumu güncellendi.", "info")

    finally:
        baglanti.close()

    return redirect(url_for("admin.events"))


@admin_bp.route(
    "/events/delete/<int:event_id>",
    methods=["POST"],
)
@admin_required
def delete_event(event_id):
    """Etkinliği ve ona bağlı kayıtları siler."""

    baglanti = baglan()

    try:
        baglanti.execute("BEGIN IMMEDIATE")

        baglanti.execute(
            "DELETE FROM favorites WHERE event_id = ?",
            (event_id,),
        )

        baglanti.execute(
            "DELETE FROM registrations WHERE event_id = ?",
            (event_id,),
        )

        cursor = baglanti.execute(
            "DELETE FROM events WHERE id = ?",
            (event_id,),
        )

        baglanti.commit()

        if cursor.rowcount:
            flash("Etkinlik silindi.", "info")

    finally:
        baglanti.close()

    return redirect(url_for("admin.events"))


@admin_bp.route("/categories", methods=["GET", "POST"])
@admin_required
def categories():
    """Kategorileri listeler ve yeni kategori ekler."""

    if request.method == "POST":
        name = request.form.get("name", "").strip()

        if not name:
            flash("Kategori adı boş olamaz.", "danger")

        elif kategori_var_mi(name):
            flash("Bu kategori zaten mevcut.", "warning")

        else:
            try:
                kategori_ekle(name)
                flash("Kategori eklendi.", "success")

            except sqlite3.IntegrityError:
                flash("Bu kategori zaten mevcut.", "warning")

        return redirect(url_for("admin.categories"))

    return render_template(
        "admin_categories.html",
        categories=tum_kategoriler(),
    )


@admin_bp.route(
    "/categories/delete/<int:category_id>",
    methods=["POST"],
)
@admin_required
def delete_category(category_id):
    """Etkinliği bulunmayan kategoriyi siler."""

    category = kategori_bul(category_id)

    if category:
        if category["etkinlik_sayisi"] > 0:
            flash(
                "Bu kategoriye ait etkinlikler olduğu için silinemez.",
                "danger",
            )

        else:
            try:
                kategori_sil(category_id)
                flash("Kategori silindi.", "info")

            except sqlite3.IntegrityError:
                flash("Kategori silinemedi.", "danger")

    return redirect(url_for("admin.categories"))


@admin_bp.route("/users")
@admin_required
def users():
    """Sistemdeki kullanıcıları listeler."""

    baglanti = baglan()

    try:
        kayitlar = baglanti.execute("SELECT * FROM users ORDER BY id ASC").fetchall()

        all_users = [User.from_row(kayit) for kayit in kayitlar]

    finally:
        baglanti.close()

    return render_template(
        "admin_users.html",
        users=all_users,
    )


@admin_bp.route(
    "/users/toggle/<int:user_id>",
    methods=["POST"],
)
@admin_required
def toggle_user(user_id):
    """Kullanıcının aktif veya pasif durumunu değiştirir."""

    if user_id == current_user.id:
        flash("Kendi hesabınızı pasif yapamazsınız.", "danger")
        return redirect(url_for("admin.users"))

    baglanti = baglan()

    try:
        cursor = baglanti.execute(
            """
            UPDATE users
            SET is_active = CASE
                WHEN is_active = 1 THEN 0
                ELSE 1
            END
            WHERE id = ?
            """,
            (user_id,),
        )

        baglanti.commit()

        if cursor.rowcount:
            flash("Kullanıcı durumu güncellendi.", "success")

    finally:
        baglanti.close()

    return redirect(url_for("admin.users"))


@admin_bp.route("/participants")
@admin_required
def participants():
    """Tüm bilet rezervasyonlarını listeler."""

    baglanti = baglan()

    try:
        kayitlar = baglanti.execute(
            """
            SELECT * FROM registrations
            ORDER BY id DESC
            """
        ).fetchall()

        registrations = [Registration.from_row(kayit) for kayit in kayitlar]

    finally:
        baglanti.close()

    return render_template(
        "admin_participants.html",
        registrations=registrations,
    )


@admin_bp.route(
    "/participants/cancel/<int:registration_id>",
    methods=["POST"],
)
@admin_required
def cancel_participant(registration_id):
    """Yönetici yetkisiyle rezervasyonu iptal eder."""

    baglanti = baglan()

    try:
        cursor = baglanti.execute(
            """
            UPDATE registrations
            SET status = 'cancelled',
                seat_code = NULL
            WHERE id = ? AND status != 'cancelled'
            """,
            (registration_id,),
        )

        baglanti.commit()

        if cursor.rowcount:
            flash("Bilet rezervasyonu iptal edildi.", "info")

    finally:
        baglanti.close()

    return redirect(url_for("admin.participants"))

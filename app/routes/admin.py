from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user  ##admin kendi hesabını pasife almamalı

from app.extensions import db
from app.models.category import Category
from app.models.event import Event
from app.models.registration import Registration
from app.models.user import User
from app.utils.decorators import admin_required

admin_bp=Blueprint("admin", __name__, url_prefix="/admin")

@admin_bp.route("/")
@admin_required
def dashboard():
    stats={
        "total_events": Event.query.count(), ##toplam etkinlik sayısı
        "total_categories": Category.query.count(), ## toplam kategori sayısı
        "total_users": User.query.count(), ##kayıtlı toplam kullanıcı sayısı
        "total_registrations": Registration.query.filter_by(status="confirmed").count(), ##onaylı bilet sayısı
    }

    recent_events=Event.query.order_by(Event.id.desc()).limit(5).all()
    return render_template("admin/dashboard.html", stats=stats, recent_events=recent_events)

@admin_bp.route("/events", methods=["GET", "POST"])
@admin_required
def manage_events():
    if request.method == "POST": ##yeni etkinlik ekliyoruz
        title=request.form.get("title","").strip()
        description=request.form.get("description","").strip()
        location=request.form.get("location", "").strip()
        date_str=request.form.get("event_date", "").strip()
        price=request.form.get("price",type=float) or 0.0
        capacity=request.form.gte("capacity", type=int) or 50
        category_id=request.form.get("category_id",type=int)
        is_published=bool(request.form.get("is_published"))
        is_featured=bool(request.form.get("is_featured"))

        if not title or not location or not date_str:
            flash("Başlık, mekan ve tarih alanlarının doldurulması zorunludur.","danger")
            return redirect(url_for("admin.manage_events"))

        event_date=datetime.fromisoformat(date_str)
        new_event=Event(
            title=title,
            description=description,
            location=location,
            event_date=event_date,
            price=price,
            capacity=capacity,
            category_id=category_id,
            is_published=is_published,
            is_featured=is_featured,
        )
        db.session.add(new_event) ##yeni etkinliği oturuma ekliyoruz
        db.session.commit() ##veritabanına kaydediyoruz
        flash("Etkinlik başarıyla oluşturuldu.","success")
        return redirect(url_for("admin.manage_events"))
    
    events= Event.query.order_by(Event.event_date.desc()).all()
    categories= Category.query.order_by(Category.name.asc()).all()
    return render_template("admin/events.html", events=events, categories=categories)

@admin_bp.route("/events/delete/<int:event_id>",methods=["POST"])
@admin_required
def delete_event(event_id):
    event=db.session.get(Event,event_id)
    if event:
        db.session.delete(event)
        db.session.commit()
        flash("Etkinlik silindi.","info")
    return redirect(url_for("admin.manage_events"))


@admin_bp.route("/categories", methods=["GET","POST"])
@admin_required
def manage_categories():
    if request.method=="POST":
        name=request.form.get("name","").strip()
        if not name:
            flash("Kategori adı boş olamaz","danger")
        elif Category.query.filter_by(name=name).first():
            flash("Bu kategori sistemde ekli.","warning")
        else:
            db.session.add(Category(name=name))
            db.session.commit()
            flash("Yeni kategori sisteme eklendi.","success")
        return redirect(url_for("admin.manage_categories"))
    
    categories = Category.query.order_by(Category.name.asc()).all()
    return render_template("admin/categories.html", categories=categories)

@admin_bp.route("/categories/delete/<int:category_id>", methods=["POST"])
@admin_required
def delete_category(category_id):
    category=db.session.get(Category, category_id)
    if category:
        db.session.delete(category)
        db.session.commit()
        flash("Kategori silindi.","info")
    else:
        flash("Aranan kategori bulunamadı.","warning")
    return redirect(url_for("admin.manage_categories"))


@admin_bp.route("/users")
@admin_required
def manage_users(): ##sistemdeki tüm kullanıcıları listeler.
    users=User.query.order_by(User.id.asc()).all()
    return render_template("admin/users.html", users=users)

@admin_bp.route("/users/toggle/<int:user_id>", methods=["POST"])
@admin_required
def toggle_user(user_id):
    user=db.session.get(User,user_id)
    if user and user_id != current_user.id:
        user.is_active=not user.is_active
        db.session.commit()
        flash("Kullanıcının durumu güncellendi.","success")
    else:
        flash("Aradığınız kullanıcı sistemde bulunamadı.","warning")
    return redirect(url_for("admin.manage_users"))
    
    


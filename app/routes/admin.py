from flask import Blueprint

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

@admin_bp.route('/')
def dashboard():
    return "Admin Paneli"

@admin_bp.route('/events', methods=['GET', 'POST'])
def events():
    return "Admin Etkinlikler"

@admin_bp.route('/events/delete/<int:event_id>', methods=['POST'])
def delete_event(event_id):
    return "Etkinlik Sil"

@admin_bp.route('/categories', methods=['GET', 'POST'])
def categories():
    return "Admin Kategoriler"

@admin_bp.route('/categories/delete/<int:category_id>', methods=['POST'])
def delete_category(category_id):
    return "Kategori Sil"

@admin_bp.route('/users')
def users():
    return "Admin Kullanıcılar"

@admin_bp.route('/users/toggle/<int:user_id>', methods=['POST'])
def toggle_user_status(user_id):
    return "Kullanıcı Durum Değiştir"
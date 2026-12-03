from flask import Blueprint

user_bp = Blueprint('user', __name__, url_prefix='/user')

@user_bp.route('/dashboard')
def dashboard():
    return "Kullanıcı Paneli"

@user_bp.route('/book/<int:event_id>', methods=['POST'])
def book_ticket(event_id):
    return "Bilet Al"

@user_bp.route('/cancel/<int:registration_id>', methods=['POST'])
def cancel_ticket(registration_id):
    return "Bilet İptal"
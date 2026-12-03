from flask import Blueprint

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')

@auth_bp.route('/')
def auth_page():
    return "Giriş / Kayıt Sayfası"

@auth_bp.route('/login', methods=['POST'])
def login():
    return "Login"

@auth_bp.route('/register', methods=['POST'])
def register():
    return "Register"

@auth_bp.route('/logout')
def logout():
    return "Logout"
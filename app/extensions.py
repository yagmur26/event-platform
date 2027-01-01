from flask_login import LoginManager

login_manager = LoginManager()

login_manager.login_view = "auth.index"
login_manager.login_message = "Lütfen önce giriş yapınız."
login_manager.login_message_category = "warning"
login_manager.session_protection = "strong"

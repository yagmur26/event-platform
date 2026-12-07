from functools import wraps

from flask import abort  ##yetkisiz erişimlerde 403 döndürücek
from flask_login import (
    current_user,  ## o anki oturumu açık kullanıcının nesnesini getiricek
)


def admin_required(f):

    @wraps(f) ##hazır fonksiyon
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not getattr(current_user, "is_admin", False):
            abort(403) ##yetkisiz giriş varsa 403 hatası
        return f(*args, **kwargs)
        
    return decorated_function

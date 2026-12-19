from functools import wraps

from flask import abort
from flask_login import current_user


def admin_required(f):
    """Sadece oturum açmış ve admin yetkisine sahip kullanıcıların erişimine izin verir."""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            abort(403)

        is_admin_flag = bool(getattr(current_user, "is_admin", False))
        is_admin_role = str(getattr(current_user, "role", "")).lower() == "admin"

        if not (is_admin_flag or is_admin_role):
            abort(403)

        return f(*args, **kwargs)

    return decorated_function

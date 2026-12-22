from flask_jwt_extended import get_jwt_identity,verify_jwt_in_request
from functools import wraps
from backend.utils.db import db
from backend.models.models import Users


GONE=({'message':'account not found, please log in again'},401)


def current_user():
    """The account behind the request's token, or None if it has since been deleted."""
    return db.session.get(Users,int(get_jwt_identity()))


def _role_required(role,denied):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args,**kwargs):
            verify_jwt_in_request()
            user=current_user()
            if user is None:
                return GONE
            if user.role!=role:
                return {'message':denied},403
            if user.is_blocked:
                return {'message':'This account is blocked. Please contact the library.'},403
            return fn(*args,**kwargs)
        return wrapper
    return decorator


admin_required=_role_required('admin','admins only')
user_required=_role_required('user','users only')

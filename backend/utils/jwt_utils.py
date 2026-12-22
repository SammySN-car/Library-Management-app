from flask_jwt_extended import get_jwt_identity,verify_jwt_in_request
from functools import wraps
from backend.utils.db import db
from backend.models.models import Users


def _role_required(role,denied):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args,**kwargs):
            verify_jwt_in_request()
            user=db.session.get(Users,int(get_jwt_identity()))
            if user is None:
                return {'message':'account not found, please log in again'},401
            if user.role!=role:
                return {'message':denied},403
            if user.is_blocked:
                return {'message':'This account is blocked. Please contact the library.'},403
            return fn(*args,**kwargs)
        return wrapper
    return decorator


admin_required=_role_required('admin','admins only')
user_required=_role_required('user','users only')

from flask_restful import Resource
from flask_jwt_extended import jwt_required
from backend.utils.db import db
from backend.models.models import Hold,Users
from backend.utils.jwt_utils import admin_required

class ViewMembers(Resource):
    @jwt_required()
    @admin_required
    def get(self):
        users=Users.query.filter_by(role='user').all()
        all_users=[]
        for u in users:
            all_users.append({
                'id':u.id,'full_name':u.full_name,'email_id':u.email_id,
                'address':u.address,'pincode':u.pincode,'is_blocked':u.is_blocked
            })
        return {'message':'here are the details','all_users':all_users},200


class BlockMember(Resource):
    """POST blocks a member (no logins, borrowing or holds); DELETE unblocks. Returns stay open."""

    @staticmethod
    def _member(user_id):
        user=db.session.get(Users,user_id)
        return user if user and user.role=='user' else None

    @jwt_required()
    @admin_required
    def post(self,user_id):
        user=self._member(user_id)
        if not user:
            return {'message':'member not found'},404
        user.is_blocked=True
        # A blocked member should not hold up the queue for anyone else.
        Hold.query.filter_by(user_id=user.id,status='waiting').update({'status':'cancelled'})
        db.session.commit()
        return {'message':'member blocked','is_blocked':True},200

    @jwt_required()
    @admin_required
    def delete(self,user_id):
        user=self._member(user_id)
        if not user:
            return {'message':'member not found'},404
        user.is_blocked=False
        db.session.commit()
        return {'message':'member unblocked','is_blocked':False},200

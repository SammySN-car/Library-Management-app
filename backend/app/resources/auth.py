from backend.utils.db import db
from backend.utils.http import json_body
from flask_restful import Resource
from werkzeug.security import generate_password_hash,check_password_hash
import datetime
from flask_jwt_extended import create_access_token
from backend.models.models import Users
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError


def clean_email(value):
    return value.strip() if isinstance(value,str) else ''


def find_user(email):
    """The account for an email, matched case-insensitively. An exact match wins, so a database
    that already holds case-variant duplicates from before this rule still logs each one in."""
    return (Users.query.filter_by(email_id=email).first()
            or Users.query.filter(func.lower(Users.email_id)==email.lower()).order_by(Users.id).first())

class Register(Resource):
    """Register a member account; the password is stored hashed."""
    def post(self):
        data=json_body()
        full_name,address=(str(data.get(k) or '').strip() for k in ('full_name','address'))
        email_id=clean_email(data.get('email_id')).lower()
        password=data.get('password')
        pincode=data.get('pincode')

        if not all([full_name,email_id,password,address,pincode]):
            return {'message':'Require all details'},400
        try:
            pincode=int(pincode)
        except (TypeError,ValueError):
            return {'message':'Pincode must be a number'},400

        userd=find_user(email_id)
        if userd:
            return {"message":'User already exist'},409
        
        hashed_password=generate_password_hash(password)
        uses=Users(
            full_name=full_name,email_id=email_id,password=hashed_password,address=address,pincode=pincode
        )
        db.session.add(uses)
        try:
            db.session.commit()
        except IntegrityError:  # a concurrent registration with the same email won the race
            db.session.rollback()
            return {"message":'User already exist'},409

        return {'message':'registered successfully'},201
    
class Login(Resource):
    def post(self):
        data=json_body()
        email_id=clean_email(data.get('email_id'))
        password=data.get('password')

        if not all([email_id,password]):
            return {'message':'require all details'},400
        
        user=find_user(email_id)
        if not user:
            return {"message":'wrong details'},401
        
        if not check_password_hash(user.password,password):
            return {"message":'wrong details'},401

        if user.is_blocked:
            return {'message':'This account is blocked. Please contact the library.'},403
        
        access_token=create_access_token(identity=str(user.id),expires_delta=datetime.timedelta(days=1))
        
        return {'message':'logged in','token':access_token,'role':user.role,'id':user.id},200

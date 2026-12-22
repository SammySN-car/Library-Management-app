from backend.utils.db import db
from backend.utils.http import json_body
from flask_restful import Resource
from werkzeug.security import generate_password_hash,check_password_hash
import datetime
from flask_jwt_extended import create_access_token
from backend.models.models import Users

class Register(Resource):
    """Register a member account; the password is stored hashed."""
    def post(self):
        data=json_body()
        full_name=data.get('full_name')
        email_id=data.get('email_id')
        password=data.get('password')
        address=data.get('address')
        pincode=data.get('pincode')

        if not all([full_name,email_id,password,address,pincode]):
            return {'message':'Require all details'},400
        
        userd=Users.query.filter_by(email_id=email_id).first()
        if userd:
            return {"message":'User already exist'},409
        
        hashed_password=generate_password_hash(password)
        uses=Users(
            full_name=full_name,email_id=email_id,password=hashed_password,address=address,pincode=pincode
        )
        db.session.add(uses)
        db.session.commit()

        return {'message':'registered successfully'},201
    
class Login(Resource):
    def post(self):
        data=json_body()
        email_id=data.get('email_id')
        password=data.get('password')

        if not all([email_id,password]):
            return {'message':'require all details'},400
        
        user=Users.query.filter_by(email_id=email_id).first()
        if not user:
            return {"message":'wrong details'},401
        
        if not check_password_hash(user.password,password):
            return {"message":'wrong details'},401

        if user.is_blocked:
            return {'message':'This account is blocked. Please contact the library.'},403
        
        access_token=create_access_token(identity=str(user.id),expires_delta=datetime.timedelta(days=1))
        
        return {'message':'logged in','token':access_token,'role':user.role,'id':user.id},200

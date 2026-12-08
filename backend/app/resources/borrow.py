from flask_restful import Resource
from flask import request
from flask_jwt_extended import jwt_required,get_jwt_identity
from backend.utils.db import db
from backend.models.models import Book,BorrowRecord,Users
from backend.utils.jwt_utils import admin_required,user_required
import datetime

LOAN_DAYS=14
FINE_PER_DAY=1


def _lend(book, user_id):
    """Create a loan, or return an error response. One active copy of a title per member."""
    if book.available_copies<=0:
        return None,({'message':'no copies available'},409)
    if BorrowRecord.query.filter_by(book_id=book.id,user_id=int(user_id),status='issued').first():
        return None,({'message':'This member already has a copy of this book'},409)
    now=datetime.datetime.now()
    record=BorrowRecord(book_id=book.id,user_id=int(user_id),issue_date=now.strftime('%Y-%m-%d'),
                        due_date=(now+datetime.timedelta(days=LOAN_DAYS)).strftime('%Y-%m-%d'))
    book.available_copies-=1
    db.session.add(record)
    db.session.commit()
    return record,None

class IssueBook(Resource):
    @jwt_required()
    @admin_required
    def post(self):
        data=request.get_json()
        book_id=data.get('book_id')
        user_id=data.get('user_id')

        if not all([book_id,user_id]):
            return {'message':'require all details'},400

        book=Book.query.get(book_id)
        if not book:
            return {'message':'book not found'},404
        
        user=Users.query.get(user_id)
        if not user or user.role!='user':
            return {'message':'member not found'},404

        record,error=_lend(book,user_id)
        if error:
            return error

        return {'message':'book issued successfully','record_id':record.id},201

class ReturnBook(Resource):
    @jwt_required()
    def put(self,record_id):
        record=BorrowRecord.query.get(record_id)
        caller=Users.query.get(int(get_jwt_identity()))
        # Only the desk (admin) or the borrower may return a loan.
        if not record or not caller or (caller.role!='admin' and caller.id!=record.user_id):
            return {'message':'record not found'},404
        
        if record.status=='returned':
            return {'message':'book already returned'},409

        return_date=datetime.datetime.now().strftime('%Y-%m-%d')
        due=datetime.datetime.strptime(record.due_date,'%Y-%m-%d')
        today=datetime.datetime.now()

        fine=0
        if today>due:
            days_late=(today-due).days
            fine=days_late*FINE_PER_DAY

        record.return_date=return_date
        record.fine_amount=fine
        record.status='returned'

        book=Book.query.get(record.book_id)
        if book:
            book.available_copies+=1

        db.session.commit()

        return {'message':'book returned successfully','fine_amount':fine},200

class ViewBorrows(Resource):
    @jwt_required()
    def get(self):
        user_id=get_jwt_identity()
        user=Users.query.get(int(user_id))

        if user.role=='admin':
            records=BorrowRecord.query.order_by(BorrowRecord.id.desc()).all()
        else:
            records=BorrowRecord.query.filter_by(user_id=int(user_id)).order_by(BorrowRecord.id.desc()).all()
        today=datetime.date.today().isoformat()
        
        all_records=[]
        for r in records:
            book=Book.query.get(r.book_id)
            all_records.append({
                'id':r.id,'book_id':r.book_id,'book_title':book.title if book else 'Unknown',
                'user_id':r.user_id,'issue_date':r.issue_date,'due_date':r.due_date,
                'return_date':r.return_date,'fine_amount':r.fine_amount,'status':r.status,
                'book_author':book.author if book else '','user_name':r.user.full_name if r.user else '',
                # Overdue is derived: a loan past its due date that is still out.
                'overdue':r.status=='issued' and r.due_date<today,
                'fine_so_far':(datetime.date.today()-datetime.date.fromisoformat(r.due_date)).days*FINE_PER_DAY if r.status=='issued' and r.due_date<today else 0
            })

        return {'message':'here are the details','all_records':all_records},200

class UserBorrowBook(Resource):
    @jwt_required()
    @user_required
    def post(self):
        user_id=get_jwt_identity()
        data=request.get_json() or {}
        book_id=data.get('book_id')

        if not book_id:
            return {'message':'require book_id'},400

        book=Book.query.get(book_id)
        if not book:
            return {'message':'book not found'},404

        record,error=_lend(book,user_id)
        if error:
            return error

        return {'message':'book borrowed successfully','record_id':record.id},201

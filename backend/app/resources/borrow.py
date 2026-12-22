from flask_restful import Resource
from backend.utils.http import json_body
from flask_jwt_extended import jwt_required,get_jwt_identity
from backend.utils.db import db
from backend.models.models import Book,BorrowRecord,Hold,Users
from backend.utils.jwt_utils import GONE,admin_required,current_user,user_required
from sqlalchemy.orm import joinedload
import datetime
import os

LOAN_DAYS=int(os.getenv('LIBRARY_LOAN_DAYS',14))
FINE_PER_DAY=int(os.getenv('LIBRARY_FINE_PER_DAY',1))


def today():
    """The library's calendar date (server local time). Every due-date comparison goes through
    here; SQLite's date('now') is UTC and disagrees with it for part of each day."""
    return datetime.date.today()


def days_overdue(due_date,on=None):
    """Whole days past due_date (ISO string) as of `on` (default today); 0 if not late."""
    return max(((on or today())-datetime.date.fromisoformat(due_date)).days,0)


def fine_for(due_date,on=None):
    """Fine for a loan due on due_date if settled on `on` (default today)."""
    return days_overdue(due_date,on)*FINE_PER_DAY


def _lend(book, user_id):
    """Create a loan, or return an error response. One active copy of a title per member."""
    if book.available_copies<=0:
        return None,({'message':'no copies available'},409)
    if BorrowRecord.query.filter_by(book_id=book.id,user_id=int(user_id),status='issued').first():
        return None,({'message':'This member already has a copy of this book'},409)
    # Copies on the shelf go to the front of the hold queue first.
    queue=Hold.query.filter_by(book_id=book.id,status='waiting').order_by(Hold.id).all()
    mine=next((h for h in queue if h.user_id==int(user_id)),None)
    if queue and (mine is None or queue.index(mine)>=book.available_copies):
        return None,({'message':'This book is reserved for members on the hold list'},409)
    # Decrement in SQL, guarded on stock: two requests that both read the last copy as available
    # would otherwise both write available_copies=0 and lend one copy twice.
    taken=(Book.query.filter(Book.id==book.id,Book.available_copies>0)
           .update({Book.available_copies:Book.available_copies-1},synchronize_session=False))
    db.session.expire(book,['available_copies'])
    if not taken:
        db.session.rollback()
        return None,({'message':'no copies available'},409)
    if mine:
        mine.status='fulfilled'
    now=datetime.datetime.now()
    record=BorrowRecord(book_id=book.id,user_id=int(user_id),issue_date=now.strftime('%Y-%m-%d'),
                        due_date=(now+datetime.timedelta(days=LOAN_DAYS)).strftime('%Y-%m-%d'))
    db.session.add(record)
    db.session.commit()
    return record,None

class IssueBook(Resource):
    @jwt_required()
    @admin_required
    def post(self):
        data=json_body()
        book_id=data.get('book_id')
        user_id=data.get('user_id')

        if not all([book_id,user_id]):
            return {'message':'require all details'},400

        book=db.session.get(Book,book_id)
        if not book:
            return {'message':'book not found'},404
        
        user=db.session.get(Users,user_id)
        if not user or user.role!='user':
            return {'message':'member not found'},404
        if user.is_blocked:
            return {'message':'This member is blocked'},403

        record,error=_lend(book,user_id)
        if error:
            return error

        return {'message':'book issued successfully','record_id':record.id},201

class ReturnBook(Resource):
    @jwt_required()
    def put(self,record_id):
        record=db.session.get(BorrowRecord,record_id)
        caller=current_user()
        # Only the desk (admin) or the borrower may return a loan.
        if not record or not caller or (caller.role!='admin' and caller.id!=record.user_id):
            return {'message':'record not found'},404
        
        if record.status=='returned':
            return {'message':'book already returned'},409

        fine=fine_for(record.due_date)
        # Close the loan only if it is still open, and restock in SQL: two concurrent returns of
        # the same loan would otherwise both pass the check above and add two copies back.
        closed=(BorrowRecord.query.filter(BorrowRecord.id==record.id,BorrowRecord.status!='returned')
                .update({BorrowRecord.status:'returned',BorrowRecord.fine_amount:fine,
                         BorrowRecord.return_date:today().isoformat()},
                        synchronize_session=False))
        if not closed:
            db.session.rollback()
            return {'message':'book already returned'},409
        (Book.query.filter(Book.id==record.book_id)
         .update({Book.available_copies:Book.available_copies+1},synchronize_session=False))
        db.session.commit()

        return {'message':'book returned successfully','fine_amount':fine},200

class ViewBorrows(Resource):
    @jwt_required()
    def get(self):
        user=current_user()
        if user is None:
            return GONE

        query=BorrowRecord.query.options(joinedload(BorrowRecord.book),joinedload(BorrowRecord.user))
        if user.role!='admin':
            query=query.filter_by(user_id=user.id)
        records=query.order_by(BorrowRecord.id.desc()).all()
        all_records=[]
        for r in records:
            book=r.book
            # Overdue is derived: a loan past its due date that is still out.
            late=days_overdue(r.due_date) if r.status=='issued' else 0
            all_records.append({
                'id':r.id,'book_id':r.book_id,'book_title':book.title if book else 'Unknown',
                'user_id':r.user_id,'issue_date':r.issue_date,'due_date':r.due_date,
                'return_date':r.return_date,'fine_amount':r.fine_amount,'status':r.status,
                'book_author':book.author if book else '','user_name':r.user.full_name if r.user else '',
                'overdue':late>0,
                'fine_so_far':late*FINE_PER_DAY
            })

        return {'message':'here are the details','all_records':all_records},200

class UserBorrowBook(Resource):
    @jwt_required()
    @user_required
    def post(self):
        user_id=get_jwt_identity()
        data=json_body()
        book_id=data.get('book_id')

        if not book_id:
            return {'message':'require book_id'},400

        book=db.session.get(Book,book_id)
        if not book:
            return {'message':'book not found'},404

        record,error=_lend(book,user_id)
        if error:
            return error

        return {'message':'book borrowed successfully','record_id':record.id},201


class OverdueLoans(Resource):
    """Loans still out past their due date, most overdue first, with the fine accrued so far."""
    @jwt_required()
    @admin_required
    def get(self):
        records=(BorrowRecord.query.options(joinedload(BorrowRecord.book),joinedload(BorrowRecord.user))
                 .filter(BorrowRecord.status=='issued',BorrowRecord.due_date<today().isoformat())
                 .order_by(BorrowRecord.due_date,BorrowRecord.id).all())
        overdue=[]
        for r in records:
            late=days_overdue(r.due_date)
            overdue.append({
                'id':r.id,'book_id':r.book_id,'book_title':r.book.title,'user_id':r.user_id,
                'user_name':r.user.full_name,'email_id':r.user.email_id,'issue_date':r.issue_date,
                'due_date':r.due_date,'days_late':late,'fine_so_far':late*FINE_PER_DAY
            })
        return {'message':'here are the details','overdue':overdue,
                'total_outstanding':sum(o['fine_so_far'] for o in overdue)},200

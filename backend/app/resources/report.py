from flask import send_file
from flask_restful import Resource
from flask_jwt_extended import jwt_required,get_jwt_identity
from backend.utils.db import db
from backend.models.models import BorrowRecord
from backend.app.resources import borrow
from backend.app.resources.borrow import days_overdue,FINE_PER_DAY
from backend.utils.jwt_utils import admin_required
from sqlalchemy import text
import csv
import os

class AdminReport(Resource):
    @jwt_required()
    @admin_required
    def get(self):
        genre_sql=text("""
            SELECT genre,COUNT(*) as count FROM BOOK GROUP BY genre
        """)
        genre_result=db.session.execute(genre_sql)
        genre_data=[dict(row._mapping) for row in genre_result]

        # Compare against the server's local date, as /admin/overdue does, not SQLite's UTC date('now').
        overdue_sql=text("""
            SELECT br.*,b.title,u.full_name AS user_name
            FROM BORROW_RECORD br
            JOIN BOOK b ON br.book_id=b.id
            JOIN USERS u ON br.user_id=u.id
            WHERE br.status='issued' AND br.due_date<:today
            ORDER BY br.due_date,br.id
        """)
        rows=db.session.execute(overdue_sql,{"today":borrow.today().isoformat()})
        overdue_list=[dict(row._mapping) for row in rows]
        for row in overdue_list:
            row['days_late']=days_overdue(row['due_date'])

        fine_sql=text("""
            SELECT SUM(fine_amount) as total_fine FROM BORROW_RECORD WHERE status='returned'
        """)
        fine_result=db.session.execute(fine_sql)
        total_fine=dict(fine_result.fetchone()._mapping)['total_fine'] or 0

        popular_sql=text("""
            SELECT b.title,COUNT(br.id) as borrow_count FROM BORROW_RECORD br
            JOIN BOOK b ON br.book_id=b.id
            GROUP BY br.book_id ORDER BY borrow_count DESC LIMIT 10
        """)
        popular_result=db.session.execute(popular_sql)
        popular_books=[dict(row._mapping) for row in popular_result]

        return {'message':'here are the reports','genre_data':genre_data,'overdue_list':overdue_list,
                'total_fine':total_fine,'popular_books':popular_books},200

class UserReport(Resource):
    @jwt_required()
    def get(self):
        user_id=get_jwt_identity()
        records=BorrowRecord.query.filter_by(user_id=int(user_id)).all()
        total_borrowed=len(records)
        total_fine=sum(r.fine_amount or 0 for r in records)
        active=[r for r in records if r.status=='issued']
        late=[days_overdue(r.due_date) for r in active]

        return {'message':'here are the reports','total_borrowed':total_borrowed,'total_fine':total_fine,
                'active_borrows':len(active),
                'overdue_count':sum(1 for d in late if d>0),'pending_fine':sum(late)*FINE_PER_DAY},200

EXPORTS_DIR=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..','exports'))


def write_export(user_id):
    """Write the member's loan history to exports/user_<id>_export.csv."""
    os.makedirs(EXPORTS_DIR,exist_ok=True)
    path=os.path.join(EXPORTS_DIR,f"user_{user_id}_export.csv")
    with open(path,'w',newline='',encoding='utf-8') as fh:
        out=csv.writer(fh)
        out.writerow(['title','author','isbn','issued','due','returned','fine','status'])
        for r in BorrowRecord.query.filter_by(user_id=int(user_id)).order_by(BorrowRecord.id).all():
            b=r.book
            out.writerow([b.title if b else '',b.author if b else '',b.isbn if b else '',r.issue_date,
                          r.due_date,r.return_date or '',r.fine_amount or 0,r.status])
    return path


class CSVExport(Resource):
    @jwt_required()
    def get(self):
        user_id = get_jwt_identity()
        write_export(user_id)
        return {'message': 'CSV export ready', 'file_name': f"user_{user_id}_export.csv"}, 202

class CSVDownload(Resource):
    @jwt_required()
    def get(self, file_name):
        user_id = get_jwt_identity()
        expected_file = f"user_{user_id}_export.csv"

        if file_name != expected_file:
            return {"message": "You are not authenticated for this file"}, 403

        file_path = os.path.join(EXPORTS_DIR, expected_file)
        if os.path.exists(file_path):
            return send_file(file_path, as_attachment=True)
        return {"message": "Either file has not been completed yet or you have not exported the file"}, 404


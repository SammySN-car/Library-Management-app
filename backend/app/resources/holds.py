from flask_restful import Resource
from backend.utils.http import json_body
from flask_jwt_extended import jwt_required,get_jwt_identity
from backend.utils.db import db
from backend.models.models import Book,BorrowRecord,Hold
from backend.utils.jwt_utils import GONE,current_user,user_required
from sqlalchemy.orm import joinedload
import datetime


def _position(hold):
    """1-based place in the queue for this hold's book."""
    return Hold.query.filter(Hold.book_id==hold.book_id,Hold.status=='waiting',Hold.id<=hold.id).count()


def _hold_json(h,position):
    return {'id':h.id,'book_id':h.book_id,'book_title':h.book.title,'user_id':h.user_id,
            'user_name':h.user.full_name,'placed_at':h.placed_at,'status':h.status,'position':position}


def _queue_positions(book_ids):
    """{hold id: 1-based queue position} for every waiting hold on these books, in one query."""
    positions,seen={},{}
    rows=(db.session.query(Hold.id,Hold.book_id)
          .filter(Hold.book_id.in_(book_ids),Hold.status=='waiting').order_by(Hold.id))
    for hold_id,book_id in rows:
        seen[book_id]=seen.get(book_id,0)+1
        positions[hold_id]=seen[book_id]
    return positions


class Holds(Resource):
    @jwt_required()
    def get(self):
        """Waiting holds: the caller's own, or every member's for the desk."""
        caller=current_user()
        if caller is None:
            return GONE
        query=Hold.query.filter_by(status='waiting')
        if caller.role!='admin':
            query=query.filter_by(user_id=caller.id)
        holds=query.options(joinedload(Hold.book),joinedload(Hold.user)).order_by(Hold.id).all()
        positions=_queue_positions({h.book_id for h in holds})
        return {'message':'here are the details','holds':[_hold_json(h,positions[h.id]) for h in holds]},200

    @jwt_required()
    @user_required
    def post(self):
        """Join the queue for a book with no copies on the shelf."""
        user_id=int(get_jwt_identity())
        book_id=json_body().get('book_id')
        if not book_id:
            return {'message':'require book_id'},400
        book=db.session.get(Book,book_id)
        if not book:
            return {'message':'book not found'},404
        if book.available_copies>0:
            return {'message':'Copies are on the shelf; borrow it instead'},409
        if BorrowRecord.query.filter_by(book_id=book.id,user_id=user_id,status='issued').first():
            return {'message':'You already have a copy of this book'},409
        if Hold.query.filter_by(book_id=book.id,user_id=user_id,status='waiting').first():
            return {'message':'You are already on the hold list for this book'},409
        hold=Hold(book_id=book.id,user_id=user_id,placed_at=datetime.date.today().isoformat())
        db.session.add(hold)
        db.session.commit()
        return {'message':'hold placed','hold_id':hold.id,'position':_position(hold)},201


class CancelHold(Resource):
    @jwt_required()
    def delete(self,hold_id):
        hold=db.session.get(Hold,hold_id)
        caller=current_user()
        if caller is None:
            return GONE
        if not hold or (caller.role!='admin' and caller.id!=hold.user_id):
            return {'message':'hold not found'},404
        if hold.status!='waiting':
            return {'message':'This hold is no longer active'},409
        hold.status='cancelled'
        db.session.commit()
        return {'message':'hold cancelled'},200

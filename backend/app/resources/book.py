from flask_restful import Resource
from flask import request
from backend.utils.http import json_body
from flask_jwt_extended import jwt_required
from backend.utils.db import db
from backend.models.models import Book,BorrowRecord
from backend.utils.jwt_utils import admin_required
from sqlalchemy import text


def _book_fields(data):
    """Clean book fields, or (None, error response)."""
    f={k:(data.get(k).strip() if isinstance(data.get(k),str) else data.get(k)) for k in ('title','author','isbn','genre','total_copies','price')}
    if not all([f['title'],f['author'],f['isbn'],f['genre'],f['total_copies']]):
        return None,({'message':'require all details'},400)
    try:
        f['total_copies']=int(f['total_copies'])
        f['price']=int(f['price'] or 0)
    except (TypeError,ValueError):
        return None,({'message':'Copies and price must be whole numbers'},400)
    if f['total_copies']<1 or f['price']<0:
        return None,({'message':'Copies must be at least 1 and price cannot be negative'},400)
    return f,None

class AddBook(Resource):
    @jwt_required()
    @admin_required
    def post(self):
        f,error=_book_fields(json_body())
        if error:
            return error
        title,author,isbn,genre,total_copies,price=(f[k] for k in ('title','author','isbn','genre','total_copies','price'))

        existing=Book.query.filter_by(isbn=isbn).first()
        if existing:
            return {'message':'Book with this ISBN already exists'},409

        book=Book(
            title=title,
            author=author,
            isbn=isbn,
            genre=genre,
            total_copies=total_copies,
            available_copies=total_copies,
            price=price
        )
        db.session.add(book)
        db.session.commit()

        return {'message':'book added successfully'},201

class EditBook(Resource):
    @jwt_required()
    @admin_required
    def put(self,book_id):
        f,error=_book_fields(json_body())
        if error:
            return error
        title,author,isbn,genre,total_copies,price=(f[k] for k in ('title','author','isbn','genre','total_copies','price'))

        book=db.session.get(Book,book_id)
        if not book:
            return {'message':'book not found'},404

        old_total=book.total_copies
        issued=old_total - book.available_copies

        if total_copies<issued:
            return {'message':'Cannot reduce below currently issued count'},409
        clash=Book.query.filter(Book.isbn==isbn,Book.id!=book_id).first()
        if clash:
            return {'message':'Another book already has this ISBN'},409

        book.title=title
        book.author=author
        book.isbn=isbn
        book.genre=genre
        book.total_copies=total_copies
        book.available_copies=total_copies - issued
        book.price=price

        db.session.commit()
        return {'message':'book updated successfully'},200

    @jwt_required()
    @admin_required
    def get(self,book_id):
        book=db.session.get(Book,book_id)
        if not book:
            return {'message':'book not found'},404
        book_details={'id':book.id,'title':book.title,'author':book.author,'isbn':book.isbn,'genre':book.genre,'total_copies':book.total_copies,'available_copies':book.available_copies,'price':book.price}
        return {'message':'here are the details','book_details':book_details},200

class DeleteBook(Resource):
    @jwt_required()
    @admin_required
    def delete(self,book_id):
        count=BorrowRecord.query.filter_by(book_id=book_id,status='issued').count()
        if count>0:
            return {'message':'Cannot delete because book has active borrows'},409
        obj=Book.query.filter_by(id=book_id).first()
        if not obj:
            return {'message':'book not found'},404
        db.session.delete(obj)
        db.session.commit()
        return {'message':'book deleted successfully'},200

# Case-insensitive, and every order ends on the id so equal keys cannot swap between pages.
_TITLE='b.title COLLATE NOCASE, b.id'
SORTS={'title':_TITLE,'author':f'b.author COLLATE NOCASE, {_TITLE}','genre':f'b.genre COLLATE NOCASE, {_TITLE}',
       'available':f'b.available_copies DESC, {_TITLE}'}
MAX_PER_PAGE=100


def _positive_int(value,name):
    try:
        number=int(value)
    except (TypeError,ValueError):
        raise ValueError(f'{name} must be a whole number')
    if number<1:
        raise ValueError(f'{name} must be at least 1')
    return number


class ViewBooks(Resource):
    """The catalogue. Optional query params: q (title/author/ISBN/genre contains), genre (exact),
    available=1 (copies on the shelf), sort (title|author|genre|available), page and per_page.
    Without page every match is returned, as before."""
    @jwt_required()
    def get(self):
        args=request.args
        where,params=[],{}
        q=(args.get('q') or '').strip()
        if q:
            where.append("(b.title LIKE :q ESCAPE '\\' OR b.author LIKE :q ESCAPE '\\'"
                         " OR b.isbn LIKE :q ESCAPE '\\' OR b.genre LIKE :q ESCAPE '\\')")
            literal=q.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')
            params['q']=f'%{literal}%'
        genre=(args.get('genre') or '').strip()
        if genre:
            where.append("LOWER(b.genre)=LOWER(:genre)")
            params['genre']=genre
        if args.get('available','').lower() in ('1','true','yes'):
            where.append("b.available_copies>0")
        sort=args.get('sort','title')
        if sort not in SORTS:
            return {'message':f"sort must be one of: {', '.join(SORTS)}"},400
        where_sql=f"WHERE {' AND '.join(where)}" if where else ''

        try:
            page=_positive_int(args['page'],'page') if 'page' in args else None
            per_page=min(_positive_int(args.get('per_page',20),'per_page'),MAX_PER_PAGE)
        except ValueError as e:
            return {'message':str(e)},400

        total=db.session.execute(text(f"SELECT COUNT(*) FROM BOOK b {where_sql}"),params).scalar()
        limit_sql=''
        if page:
            limit_sql='LIMIT :limit OFFSET :offset'
            params.update(limit=per_page,offset=(page-1)*per_page)
        sql=text(f"""
            SELECT b.*,
                (SELECT COUNT(*) FROM BORROW_RECORD br WHERE br.book_id = b.id AND br.status = 'issued') AS currently_issued
            FROM BOOK b
            {where_sql}
            ORDER BY {SORTS[sort]}
            {limit_sql}
        """)
        books=[dict(row._mapping) for row in db.session.execute(sql,params)]
        body={'message':'here are the details','all_books':books,'total':total}
        if page:
            body.update(page=page,per_page=per_page,pages=-(-total//per_page))
        return body,200

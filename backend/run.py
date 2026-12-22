from flask import Flask
from flask_cors import CORS
from flask_restful import Api
from flask_jwt_extended import JWTManager
from sqlalchemy import text
from backend.utils.db import db
from backend.utils.schema import upgrade_schema
import os
from werkzeug.security import generate_password_hash

app = Flask(__name__)
cors_origins = [o.strip() for o in os.getenv('LIBRARY_CORS_ORIGINS', 'http://localhost:5173').split(',')
                if o.strip()]
CORS(app, resources={r"/*": {"origins": cors_origins}}, supports_credentials=True)

app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET_KEY', 'dev-only-change-me')
app.config['JWT_TOKEN_LOCATION'] = ['headers']
app.config['JWT_HEADER_NAME'] = 'Authorization'
app.config['JWT_HEADER_TYPE'] = 'Bearer'
jwt = JWTManager(app)

# LIBRARY_DB_PATH lets tests use a throwaway database.
db_path = os.getenv('LIBRARY_DB_PATH') or os.path.join(os.path.dirname(__file__), 'data', 'library.db')
os.makedirs(os.path.dirname(db_path), exist_ok=True)
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
db.init_app(app)

from backend.models.models import Users, Book, BorrowRecord, Hold  # noqa: E402,F401  (registers the tables)

with app.app_context():
    db.create_all()
    with db.engine.begin() as conn:
        upgrade_schema(conn)
    if not Users.query.filter_by(role='admin').first():
        adm = Users(
            full_name='ADMIN',
            email_id="ADMIN@gmail.com",
            password=generate_password_hash(os.getenv('ADMIN_PASSWORD', 'admin')),
            address="ADMINS HOME",
            pincode=110001,
            role='admin'
        )
        db.session.add(adm)
        db.session.commit()

from backend.app.resources.auth import Register, Login
from backend.app.resources.book import AddBook, EditBook, DeleteBook, ViewBooks
from backend.app.resources.borrow import IssueBook, ReturnBook, ViewBorrows, UserBorrowBook, OverdueLoans
from backend.app.resources.holds import Holds, CancelHold
from backend.app.resources.member import ViewMembers, BlockMember
from backend.app.resources.report import AdminReport, UserReport, CSVExport, CSVDownload

api = Api(app)

api.add_resource(Register, '/register')
api.add_resource(Login, '/login')
api.add_resource(AddBook, '/admin/book')
api.add_resource(EditBook, '/admin/book/<int:book_id>')
api.add_resource(DeleteBook, '/admin/book/<int:book_id>')
api.add_resource(ViewBooks, '/books')
api.add_resource(IssueBook, '/admin/issue')
api.add_resource(ReturnBook, '/admin/return/<int:record_id>')
api.add_resource(ViewBorrows, '/borrows')
api.add_resource(UserBorrowBook, '/borrow')
api.add_resource(ViewMembers, '/admin/members')
api.add_resource(BlockMember, '/admin/members/<int:user_id>/block')
api.add_resource(OverdueLoans, '/admin/overdue')
api.add_resource(Holds, '/holds')
api.add_resource(CancelHold, '/holds/<int:hold_id>')
api.add_resource(AdminReport, '/admin/reports')
api.add_resource(UserReport, '/user/reports')
api.add_resource(CSVExport, '/user/export_csv')
api.add_resource(CSVDownload, '/user/export_csv/<string:file_name>')


@app.get('/health')
def health():
    """Liveness and database check for monitors; no auth."""
    try:
        db.session.execute(text('SELECT 1'))
    except Exception:  # any DB failure means unhealthy; details go to the log, not the response
        app.logger.exception('health check: database unavailable')
        return {'status': 'error', 'database': 'unavailable'}, 503
    return {'status': 'ok', 'database': 'ok'}, 200


if __name__ == '__main__':
    app.run(debug=True, port=5000)

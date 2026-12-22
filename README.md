# Library Management System

[![CI](https://github.com/SammySN-car/Library-Management-app/actions/workflows/ci.yml/badge.svg)](https://github.com/SammySN-car/Library-Management-app/actions/workflows/ci.yml)

A premium full-stack web application designed for digital library cataloging and book issuing. Built using a light academic ivory and gold theme, this system provides role-based access for librarians (admins) and members (users) to perform cataloging, search, track issuance status, and export reports.

---

## Features

### 1. User Roles & Authentication
*   **Librarian (Admin)**: Pre-seeded in the database (email `ADMIN@gmail.com`, password `admin` or `ADMIN_PASSWORD`). Manages the catalog, issues/returns books, and tracks active readers.
*   **Member (User)**: Register via signup (emails are matched case-insensitively). Allows search and discovery of books, viewing currently issued items, and downloading personal reading history.
*   **JWT Security**: Secure endpoints using Flask-JWT-Extended token headers.

### 2. Catalog Management (Admin)
*   **CRUD Operations**: Full create, read, update, and delete access for books.
*   **Stock Tracking**: Automatic tracking of copies available in real time.

### 3. Issue & Return Desk (Admin)
*   **Interactive Controls**: Easy issuance of books to specific user IDs, and handling returns or cancellations with a single click.

### 4. Reading Feed (User)
*   **Book Search**: Dynamically search library items by title, author, or genre.
*   **Reading Log**: Review currently borrowed books, return dates, and history.

### 5. Analytics & Exports
*   **Reports**: Clean Chart.js visualization of popular genres, active members, and overall book count stats.
*   **CSV Exports**: Members export their reading history to CSV and download it (generated on request, no worker needed).

---

## Tech Stack
*   **Backend**: Flask, Flask-SQLAlchemy, Flask-RESTful, Flask-JWT-Extended
*   **Frontend**: Vue 3 (Composition API), Axios, no CSS framework, Chart.js
*   **Database**: SQLite

---

## Installation & Setup

### 1. Backend Setup
1.  From the repository root, install Python dependencies:
    ```bash
    pip install -r backend/requirements.txt
    ```
2.  Start the Flask server (also from the repository root, since `backend` is imported as a package):
    ```bash
    python -m backend.run
    ```
    *The server runs at `http://localhost:5000` and automatically initializes the SQLite database with the default Librarian account.*

### 2. Frontend Setup
1.  Navigate to the frontend directory:
    ```bash
    cd frontend
    ```
2.  Install Node dependencies:
    ```bash
    npm install
    ```
3.  Start the Vite dev server:
    ```bash
    npm run dev
    ```
    *The frontend will run at `http://localhost:5173`.*

---

## API Documentation

### Authentication
*   `POST /register` - Registers a new user.
*   `POST /login` - Log in and receive a JWT access token, user role, and ID.

### Catalogue, desk and reports
*   `POST /admin/book` - Add a book. `GET`/`PUT`/`DELETE /admin/book/<id>` - Read, edit or remove one (not while copies are out).
*   `POST /admin/issue` `{"book_id", "user_id"}` - Issue a book to a member.
*   `PUT /admin/return/<record_id>` - Return a loan (the librarian or the borrower); responds with any fine.
*   `POST /borrow` `{"book_id"}` - A member borrows a book.
*   `GET /borrows` - Loans with `overdue` and `fine_so_far`: your own, or every loan for the librarian.
*   `GET /admin/members` - Members.
*   `GET /admin/reports` - Genre counts, overdue loans, fines collected and the ten most borrowed books.
*   `GET /user/reports` - The member's totals.
*   `GET /user/export_csv` - Write the member's loan history to CSV; responds with `file_name`.
*   `GET /user/export_csv/<file_name>` - Download that CSV (your own file only).

### Catalogue search, holds, fines and members
*   `GET /books?q=&genre=&available=1&sort=title|author|genre|available&page=&per_page=` - All parameters optional. `q` matches title, author, ISBN or genre; without `page` every match is returned. The response adds `total`, and `page`/`per_page`/`pages` when paged (`per_page` max 100).
*   `GET /holds` - Waiting holds with queue position: your own, or everyone's for the librarian.
*   `POST /holds` `{"book_id"}` - Join the queue for a book with no copies on the shelf. Returned copies go to the front of the queue first.
*   `DELETE /holds/<id>` - Cancel a hold (its member or the librarian).
*   `GET /admin/overdue` - Loans past due, most overdue first, with days late, fine so far and `total_outstanding`.
*   `POST` / `DELETE /admin/members/<id>/block` - Block or unblock a member. Blocked members cannot log in, borrow or place holds (their waiting holds are cancelled) but can still return books. `GET /admin/members` includes `is_blocked`.
*   `GET /user/reports` also returns `overdue_count` and `pending_fine`.
*   `GET /health` - `{"status": "ok"}` when the API and database respond; 503 otherwise. No auth.

### Configuration
Environment variables (see `backend/.env.example`): `JWT_SECRET_KEY`, `ADMIN_PASSWORD` (seeded librarian, default `admin`), `LIBRARY_CORS_ORIGINS` (comma-separated, default `http://localhost:5173`), `LIBRARY_LOAN_DAYS` (14), `LIBRARY_FINE_PER_DAY` (1), `LIBRARY_DB_PATH`. Existing databases are upgraded in place on start-up (new `is_blocked` column and lookup indexes).

---

## Tests

```bash
pip install -r backend/requirements-dev.txt
python -m pytest      # from the repository root
ruff check .
```

The tests use a throwaway SQLite file (`LIBRARY_DB_PATH`). They cover who may return a loan, one active copy per member, issuing only to members, ISBN conflicts on edit, input validation, the CSV export, blocking, catalogue search and paging, overdue fines, the hold queue, the health check, the schema upgrade, and regressions for malformed bodies, stale tokens, double lending or returning under concurrency, report dates, catalogue ordering and query counts. CI (`.github/workflows/ci.yml`) runs ruff and the tests on Python 3.13 and builds the frontend on every push and pull request.

## Interface

A reading room: banker's-lamp green for actions, brass for anything due and red only for overdue loans. The catalogue is a shelf of book spines (colour by genre, size from the ISBN); loans are date-due slips with stamped dates. Type is Young Serif for headings, Karla for text and IBM Plex Mono for ISBNs and dates. Set `VITE_API_URL` if the API is not on `http://localhost:5000`, and `JWT_SECRET_KEY` for anything beyond local use.

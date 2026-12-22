"""Additive schema upgrades for databases created before a column or index existed.

db.create_all() only creates missing tables, so new columns on existing tables
and indexes on hot lookup columns are applied here. Every step is idempotent.
"""
from sqlalchemy import inspect,text

COLUMNS={
    'USERS':{'is_blocked':'BOOLEAN NOT NULL DEFAULT 0'},
}

INDEXES=[
    ('ix_borrow_user_status','BORROW_RECORD','user_id, status'),
    ('ix_borrow_book_status','BORROW_RECORD','book_id, status'),
    ('ix_book_genre','BOOK','genre'),
    ('ix_hold_book_status','HOLD','book_id, status'),
]


def upgrade_schema(conn):
    insp=inspect(conn)
    for table,columns in COLUMNS.items():
        present={c['name'] for c in insp.get_columns(table)}
        for name,ddl in columns.items():
            if name not in present:
                conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN {name} {ddl}'))
    for name,table,columns in INDEXES:
        conn.execute(text(f'CREATE INDEX IF NOT EXISTS {name} ON "{table}" ({columns})'))

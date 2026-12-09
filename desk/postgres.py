"""Small DB-API adapter for the desk's parameterized queries on PostgreSQL."""
from contextlib import contextmanager
from pathlib import Path

import psycopg


class Record(dict):
    def __getitem__(self, key):
        if isinstance(key, int):
            return tuple(self.values())[key]
        return super().__getitem__(key)


def records(cursor):
    names = [column.name for column in cursor.description or ()]
    return lambda values: Record(zip(names, values))


class Connection:
    def __init__(self, raw):
        self.raw = raw

    def execute(self, sql, params=()):
        if sql == "BEGIN IMMEDIATE":
            # Take a transaction-scoped lock before reading quotas, cash or order state.
            return self.raw.execute("SELECT pg_advisory_xact_lock(178503, 1)")
        return self.raw.execute(sql.replace("?", "%s"), params)


@contextmanager
def connect(url):
    with psycopg.connect(url, connect_timeout=5, row_factory=records,
                         options="-c client_encoding=UTF8 -c statement_timeout=10000 -c lock_timeout=5000") as conn:
        yield Connection(conn)


def migrate(url):
    directory = Path(__file__).resolve().parents[1] / "migrations/postgres"
    with connect(url) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS schema_versions (version INTEGER PRIMARY KEY)")
        applied = {row[0] for row in db.execute("SELECT version FROM schema_versions")}
        for file in sorted(directory.glob("*.sql")):
            version = int(file.stem)
            if version not in applied:
                db.raw.execute(file.read_text())
                db.execute("INSERT INTO schema_versions VALUES (?)", (version,))

"""SQLite tables named after the workshop's physical books and receipt tray."""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3

from ..library import BenchError


SCHEMA = '''
CREATE TABLE IF NOT EXISTS catalog (name TEXT PRIMARY KEY, digest TEXT NOT NULL UNIQUE, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS scene (name TEXT PRIMARY KEY, catalog TEXT NOT NULL REFERENCES catalog(name), payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS envelope (name TEXT PRIMARY KEY, scene TEXT NOT NULL REFERENCES scene(name), payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS pull (
    ordinal INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, envelope TEXT NOT NULL REFERENCES envelope(name),
    card TEXT NOT NULL, accepted INTEGER NOT NULL CHECK (accepted IN (0,1)), sheet TEXT NOT NULL, outcome TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS one_accepted_pull ON pull(envelope, card) WHERE accepted=1;
CREATE INDEX IF NOT EXISTS envelope_pull_order ON pull(envelope, ordinal);
'''


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


class Filing:
    def __init__(self, filename):
        self.filename = Path(filename)
        self.filename.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.executescript(SCHEMA)
            db.execute('PRAGMA journal_mode=WAL')

    @contextmanager
    def connection(self, write=False):
        db = sqlite3.connect(self.filename, isolation_level=None, timeout=5)
        try:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield db
            if db.in_transaction:
                db.commit()
        finally:
            if db.in_transaction:
                db.rollback()
            db.close()


def archive_payload(prior, payload, tag):
    expected = encode(payload)
    if prior is not None and prior[0] != expected:
        raise BenchError(f'{tag} was already filed with different content')
    return expected


def unpack_prior(row, what, key):
    if row is None:
        raise BenchError(f'{what} {key} is absent')
    return json.loads(row[0])

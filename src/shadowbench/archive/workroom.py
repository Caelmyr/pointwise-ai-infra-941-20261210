"""Transactions joining issued cards to independent press receipts."""
import json

from .filing import Filing, archive_payload, encode, unpack_prior
from ..dispatch import Envelope, pack
from ..library import Catalog
from ..library import BenchError, identifier
from ..numbers import approved_lamps, scene_verification
from ..press import Pull
from ..press import all_pockets, inspect
from ..readings import Review, Sheet


class Workroom:
    def __init__(self, filename):
        self.filing = Filing(filename)

    def save_book(self, catalog):
        with self.filing.connection(write=True) as db:
            existing = db.execute('SELECT payload FROM catalog WHERE name=?', (catalog.key,)).fetchone()
            payload = archive_payload(existing, catalog.wire(), 'sample book')
            if existing is None:
                db.execute('INSERT INTO catalog VALUES (?,?,?)', (catalog.key, catalog.digest(), payload))
        return catalog.wire()

    def book(self, key):
        with self.filing.connection() as db:
            row = db.execute('SELECT payload FROM catalog WHERE name=?', (identifier(key),)).fetchone()
        return Catalog.read(unpack_prior(row, 'sample book', key))

    def save_scene(self, sheet):
        catalog = self.book(sheet.catalog_key)
        sheet = Sheet.read(sheet.wire(), catalog)
        with self.filing.connection(write=True) as db:
            current = db.execute('SELECT payload FROM scene WHERE name=?', (sheet.name,)).fetchone()
            payload = archive_payload(current, sheet.wire(), 'scene')
            if current is None:
                db.execute('INSERT INTO scene VALUES (?,?,?)', (sheet.name, sheet.catalog_key, payload))
        return {'scene': sheet.name, 'slips': len(sheet.reads), 'edition': sheet.catalog_digest}

    def scene(self, key):
        with self.filing.connection() as db:
            row = db.execute('SELECT scene.payload, catalog.payload FROM scene JOIN catalog ON catalog.name=scene.catalog '
                             'WHERE scene.name=?', (identifier(key),)).fetchone()
        raw = unpack_prior(row, 'scene', key)
        catalog = Catalog.read(json.loads(row[1]))
        return Sheet.read(raw, catalog), catalog

    def file_order(self, order):
        if not isinstance(order, dict) or 'scene' not in order:
            raise BenchError('the order requires a scene')
        sheet, catalog = self.scene(order['scene'])
        self.require_approval(order, sheet, catalog)
        envelope = pack(order, catalog, sheet)
        with self.filing.connection(write=True) as db:
            existing = db.execute('SELECT payload FROM envelope WHERE name=?', (envelope.name,)).fetchone()
            payload = archive_payload(existing, envelope.wire(), 'envelope')
            if existing is None:
                db.execute('INSERT INTO envelope VALUES (?,?,?)', (envelope.name, envelope.scene, payload))
        return envelope

    def envelope(self, key):
        with self.filing.connection() as db:
            return self._envelope(db, key)

    def require_approval(self, order, sheet, catalog):
        """Refuse sample release until the card's own lamp is verified."""
        cards = order.get('cards')
        if not isinstance(cards, list):
            raise BenchError('the order must contain 1–64 cards')
        verification = scene_verification(Review.build(sheet, catalog), catalog)
        by_lamp = approved_lamps(verification)
        blocked = []
        for row in cards:
            lamp = identifier(row['lamp']) if isinstance(row, dict) and isinstance(row.get('lamp'), str) else ''
            if lamp not in by_lamp:
                detail = next((item for item in verification if item['lamp'] == lamp), None)
                blocked.append({'lamp': lamp, 'reasons': detail['reasons'] if detail else ['unknown-lamp']})
        if blocked:
            raise BenchError('the envelope stays pending until its lamps are verified: '
                             + ', '.join(f"{row['lamp']} ({'|'.join(row['reasons'])})" for row in blocked))

    def _envelope(self, db, key):
        row = db.execute('SELECT payload FROM envelope WHERE name=?', (identifier(key),)).fetchone()
        return Envelope.unpack(unpack_prior(row, 'envelope', key))

    def submit(self, wire):
        if not isinstance(wire, dict) or not {'envelope', 'card'} <= wire.keys():
            raise BenchError('a pull requires a reference to an issued card')
        with self.filing.connection(write=True) as db:
            envelope = self._envelope(db, wire['envelope'])
            card = envelope.card(wire['card'])
            pull = Pull.read(wire, card)
            seen = db.execute('SELECT sheet, outcome FROM pull WHERE name=?', (pull.receipt,)).fetchone()
            submitted = archive_payload(seen, pull.wire(), 'press receipt')
            if seen is not None:
                return json.loads(seen[1])
            done = db.execute('SELECT 1 FROM pull WHERE envelope=? AND card=? AND accepted=1',
                              (envelope.name, card.number)).fetchone()
            if done is not None:
                raise BenchError('the accepted card has already left the bench')
            outcome = inspect(pull, card)
            db.execute('INSERT INTO pull(name,envelope,card,accepted,sheet,outcome) VALUES (?,?,?,?,?,?)',
                       (pull.receipt, envelope.name, card.number, outcome['status'] == 'pressed',
                        submitted, encode(outcome)))
            return outcome

    def inventory(self, key):
        with self.filing.connection() as db:
            envelope = self._envelope(db, key)
            cursor = db.execute('SELECT outcome FROM pull WHERE envelope=? ORDER BY ordinal', (envelope.name,))
            outcomes = [json.loads(row[0]) for row in cursor]
        return {'envelope': envelope.wire(), 'checksums': envelope.checksums(), 'pulls': outcomes,
                'pockets': all_pockets(outcomes, envelope)}

    def pull_record(self, key):
        with self.filing.connection() as db:
            row = db.execute('SELECT sheet, outcome FROM pull WHERE name=?', (identifier(key),)).fetchone()
        return {'submitted': unpack_prior(row, 'press receipt', key), 'outcome': json.loads(row[1])}

    def desk_index(self, book):
        catalog = self.book(book)
        with self.filing.connection() as db:
            cursor = db.execute('SELECT scene.name, COUNT(envelope.name) FROM scene LEFT JOIN envelope '
                                'ON envelope.scene=scene.name WHERE scene.catalog=? GROUP BY scene.name ORDER BY scene.name',
                                (catalog.key,))
            scenes = [{'scene': name, 'envelopes': count} for name, count in cursor]
        return {'book': catalog.key, 'edition': catalog.digest(), 'scenes': scenes}

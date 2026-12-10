"""Blinded shadow calls recorded one backing at a time."""
from dataclasses import dataclass
import json

from ..library import BenchError, identifier, object_fields


@dataclass(frozen=True, order=True)
class Read:
    slip: str
    trial: str
    lamp: str
    backing: str
    truth: str
    call: str | None

    @classmethod
    def from_wire(cls, raw, catalog):
        object_fields(raw, ('slip', 'trial', 'lamp', 'backing', 'truth', 'call'))
        slip, trial = identifier(raw['slip']), identifier(raw['trial'])
        lamp = catalog.lamp(raw['lamp'])
        backing = identifier(raw['backing'])
        lamp.position(backing)
        truth = catalog.glyph(raw['truth']).key
        call = None if raw['call'] is None else catalog.glyph(raw['call']).key
        return cls(slip, trial, lamp.key, backing, truth, call)

    def wire(self):
        return {'slip': self.slip, 'trial': self.trial, 'lamp': self.lamp, 'backing': self.backing,
                'truth': self.truth, 'call': self.call}


@dataclass(frozen=True)
class Sheet:
    name: str
    catalog_key: str
    catalog_digest: str
    reads: tuple[Read, ...]

    def wire(self):
        return {'scene': self.name, 'book': self.catalog_key, 'edition': self.catalog_digest,
                'reads': [row.wire() for row in self.reads]}

    @classmethod
    def read(cls, raw, catalog):
        object_fields(raw, ('scene', 'book', 'reads'), ('edition',))
        if raw['book'] != catalog.key or raw.get('edition', catalog.digest()) != catalog.digest():
            raise BenchError('the scene belongs to another sample book')
        rows = raw['reads']
        if not isinstance(rows, list) or not rows or len(rows) > 4096:
            raise BenchError('a scene must record 1–4096 slips')
        distinct = {}
        for wire in rows:
            entry = Read.from_wire(wire, catalog)
            stored = distinct.setdefault(entry.slip, entry)
            if stored != entry:
                raise BenchError(f'conflicting record for slip {entry.slip}')
        return cls(identifier(raw['scene']), catalog.key, catalog.digest(), tuple(sorted(distinct.values())))


def decode_stream(lines, catalog):
    """Read a header and per-slip JSON from a clerk's backing ledger."""
    records = iter(enumerate(lines, 1))
    try:
        _, header = next(records)
    except StopIteration as err:
        raise BenchError('the clerk ledger is empty') from err
    try:
        document = json.loads(header)
        object_fields(document, ('scene', 'book'), ('edition',))
        document['reads'] = []
        for rownum, line in records:
            if len(line) > 1024:
                raise BenchError(f'clerk ledger line {rownum} is too long')
            if line.strip():
                document['reads'].append(json.loads(line))
                if len(document['reads']) > 4096:
                    raise BenchError('too many entries in a clerk ledger')
    except json.JSONDecodeError as err:
        raise BenchError('invalid JSON in clerk ledger') from err
    return Sheet.read(document, catalog)

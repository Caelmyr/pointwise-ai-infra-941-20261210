"""Small native fixtures for tests in each workshop module."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from dataclasses import replace
from functools import cache
from io import StringIO
from json import loads
from pathlib import Path
import tempfile

from shadowbench.__main__ import main
from shadowbench.archive.workroom import Workroom
from shadowbench.dispatch.folder import pack
from shadowbench.library.catalog import Catalog
from shadowbench.press.impression import matching_pull
from shadowbench.readings.pairs import Review
from shadowbench.readings.sheet import decode_stream


SAMPLES = Path(__file__).resolve().parents[1] / 'sample_data'


@cache
def sample_text(name):
    return (SAMPLES / name).read_text(encoding='utf-8')


def source(name):
    return loads(sample_text(name))


@cache
def _book_template():
    return Catalog.read(source('book.json'))


def sample_book():
    book = _book_template()
    return replace(book, glyphs=book.glyphs.copy(), lamps=book.lamps.copy())


@cache
def _scene_template(name):
    return sample_scene(name, _book_template())


def sample_scene(name='loop', catalog=None):
    if catalog is None:
        return _scene_template(name)
    return decode_stream(StringIO(sample_text(f'{name}.ndjson')), catalog)


@cache
def sample_review(name='loop'):
    return Review.build(sample_scene(name), _book_template())


@cache
def sample_folder(style='solo'):
    return pack(source(f'{style}-order.json'), _book_template(), sample_scene())


def sample_pull(style='solo', number=0, key='return'):
    envelope = sample_folder(style)
    card = envelope.cards[number]
    return matching_pull(envelope, card, key), card


@cache
def _workshop_snapshot(orders):
    """Store the initial database bytes after all loader connections have closed."""
    with tempfile.TemporaryDirectory(prefix='shadow-fixture-') as directory:
        path = Path(directory) / 'master.sqlite'
        room = Workroom(path)
        room.save_book(sample_book())
        room.save_scene(sample_scene())
        if orders:
            for style in ('solo', 'flip'):
                room.file_order(source(f'{style}-order.json'))
        else:
            room.save_scene(sample_scene('quiet'))
        if any(path.with_suffix(f'.sqlite-{suffix}').exists() for suffix in ('wal', 'shm')):
            raise RuntimeError('fixture archive still has a WAL sidecar')
        return path.read_bytes()


def copy_workshop(path, *, orders=False):
    path.write_bytes(_workshop_snapshot(orders))


@contextmanager
def prepared():
    with tempfile.TemporaryDirectory(prefix='shadow-sample-') as scratch:
        path = Path(scratch) / 'workshop.sqlite'
        copy_workshop(path, orders=True)
        yield path, Workroom(path)


def run_cli(*args):
    stdout, stderr = StringIO(), StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        status = main(list(map(str, args)))
    return status, stdout.getvalue(), stderr.getvalue()

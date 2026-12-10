"""Workroom operations shared by the clerk and the local HTTP station."""
import json
from pathlib import Path

from ..archive import Workroom
from ..dispatch import order_proof
from ..library import Catalog
from ..library import proof_page
from ..numbers import truth_panel
from ..library import BenchError
from ..numbers import direction_ledger, readout
from ..numbers import call_table, summarize
from ..press import Pull, matching_pull
from ..press import overlay_draft, print_receipt
from ..readings import Review
from ..readings import exception_sheet
from ..readings import Sheet, decode_stream


def file_json(path):
    with open(path, encoding='utf-8') as source:
        return json.load(source)


class Operator:
    def __init__(self, filename):
        self.room = Workroom(filename)

    def adopt(self, source):
        return self.room.save_book(Catalog.read(source))

    def record(self, book, source):
        catalog = self.room.book(book)
        return self.room.save_scene(Sheet.read(source, catalog))

    def record_lines(self, book, source):
        return self.room.save_scene(decode_stream(source, self.room.book(book)))

    def report(self, scene):
        sheet, catalog = self.room.scene(scene)
        return summarize(Review.build(sheet, catalog), catalog)

    def materials(self, scene, lamp=None):
        sheet, catalog = self.room.scene(scene)
        review = Review.build(sheet, catalog)
        if lamp is not None:
            return {'scene': scene, 'direction_notes': readout(review, catalog, lamp),
                    'calls': call_table(review, lamp), 'by_truth': truth_panel(review, catalog, lamp),
                    'exceptions': exception_sheet(review, lamp), 'review': review.wire()}
        return {'scene': scene, 'direction_notes': direction_ledger(review, catalog), 'review': review.wire()}

    def proof(self, book, prefix=""):
        return proof_page(self.room.book(book), prefix)

    def dispatch_labels(self, envelope):
        folder = self.room.envelope(envelope)
        return order_proof(folder)

    def alignment(self, receipt):
        submitted = self.room.pull_record(receipt)["submitted"]
        card = self.room.envelope(submitted["envelope"]).card(submitted["card"])
        return overlay_draft(Pull.read(submitted, card), card)

    def print_copy(self, receipt):
        row = self.room.pull_record(receipt)
        outcome = row["outcome"]
        card = self.room.envelope(outcome["envelope"]).card(outcome["card"])
        return print_receipt(outcome, card)

    def prepare(self, order):
        envelope = self.room.file_order(order)
        return {'bundle': envelope.wire(), 'previews': {card.number: card.preview() for card in envelope.cards}}

    def preview_pull(self, envelope, card, receipt):
        folder = self.room.envelope(envelope)
        return matching_pull(folder, folder.card(card), receipt).wire()

    def press(self, payload):
        return self.room.submit(payload)

    def tray(self, envelope):
        return self.room.inventory(envelope)


def stock_examples(operator, folder):
    folder = Path(folder)
    book = operator.adopt(file_json(folder / 'book.json'))['book']
    scenes = []
    for label in ('quiet', 'loop'):
        with (folder / f'{label}.ndjson').open(encoding='utf-8') as source:
            scene = operator.record_lines(book, source)
        scenes.append(scene['scene'])
    return scenes


def demonstrate(operator, folder):
    scenes = stock_examples(operator, folder)
    reports = {key: operator.report(key) for key in scenes}
    trays = {}
    for style in ('solo', 'flip'):
        ordered = operator.prepare(file_json(Path(folder) / f'{style}-order.json'))['bundle']
        name = ordered['envelope']
        for card in ordered['cards']:
            number = card['number']
            operator.press(operator.preview_pull(name, number, f'{style}-{number}'))
        trays[style] = operator.tray(name)
    if reports['quiet']['accuracy_changes'] != reports['loop']['accuracy_changes']:
        raise BenchError('workshop samples were expected to have the same correct-call changes')
    return {'reports': reports, 'trays': trays}

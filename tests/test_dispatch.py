from dataclasses import replace
import unittest

from shadowbench.dispatch.card import Card
from shadowbench.dispatch.folder import Envelope, pack
from shadowbench.dispatch.picking import label_text, order_proof, pick_list
from shadowbench.library.glyphs import BenchError

from tests.support import sample_book, sample_folder, sample_scene, source


class TestDispatch(unittest.TestCase):
    def test_envelope_roundtrips_pinned_source_material(self):
        envelope = sample_folder('flip')
        restored = Envelope.unpack(envelope.wire())
        self.assertEqual(envelope, restored)
        self.assertEqual(envelope.edition, sample_book().digest())
        self.assertEqual(envelope.checksums(), restored.checksums())
        self.assertEqual(restored.card('fish-leaf').preview().count('#'), 6)

    def test_two_routes_really_use_different_cutout_counts(self):
        solo, flip = sample_folder(), sample_folder('flip')
        single_stock, flip_stock = order_proof(solo), order_proof(flip)
        self.assertEqual(single_stock['cutouts'], 3)
        self.assertEqual(flip_stock['cutouts'], 6)
        self.assertEqual([entry['backing'] for entry in flip_stock['stock']], ['linen', 'white'])
        self.assertEqual([use['position'] for use in flip_stock['stock'][0]['pockets']], [2, 2, 2])
        self.assertEqual(single_stock['styles'], ['solo'])

    def test_order_dimensions_and_orientation_follow_lamp(self):
        order = source('flip-order.json')
        order['cards'][0]['lamp'] = 'fixed'
        catalog = sample_book()
        folder = pack(order, catalog, sample_scene(catalog=catalog))
        card = folder.cards[0]
        self.assertEqual(card.backing, ('red', 'linen'))
        self.assertEqual((card.width, card.height), (6, 5))
        self.assertIn('red/鱼 → linen/叶', label_text(folder, 'fixed'))
        self.assertNotIn('leaf-bird', label_text(folder, 'fixed'))

    def test_conflicting_card_numbers_and_blank_notes_fail(self):
        order = source('solo-order.json')
        order['cards'][1]['number'] = order['cards'][0]['number']
        with self.assertRaisesRegex(BenchError, 'repeat'):
            pack(order, sample_book(), sample_scene())
        raw = sample_folder().cards[0].wire()
        raw['note'] = ' '
        with self.assertRaisesRegex(BenchError, 'packing note'):
            Card.read(raw)

    def test_repeat_face_and_wrong_count_are_rejected(self):
        order = source('flip-order.json')
        order['cards'][0]['glyphs'] = ['bird', 'bird']
        with self.assertRaisesRegex(BenchError, 'distinct'):
            pack(order, sample_book(), sample_scene())
        order['cards'][0]['glyphs'].pop()
        with self.assertRaisesRegex(BenchError, 'differs'):
            pack(order, sample_book(), sample_scene())

    def test_pack_is_rejected_if_master_book_is_different(self):
        book = sample_book()
        old_scene = replace(sample_scene(), catalog_digest='old-book')
        with self.assertRaisesRegex(BenchError, 'pinned scene'):
            pack(source('solo-order.json'), book, old_scene)

    def test_mixed_envelope_filter_and_missing_lamp_labels(self):
        solo, flip = sample_folder(), sample_folder('flip')
        union = replace(solo, cards=solo.cards + flip.cards)
        self.assertEqual(pick_list(union, ('flip',))['cutouts'], 6)
        self.assertEqual(pick_list(union, ('solo',))['cutouts'], 3)
        with self.assertRaisesRegex(BenchError, 'no packing slots'):
            label_text(union, 'fixed')

    def test_empty_envelopes_do_not_reach_the_supply_bench(self):
        raw = sample_folder().wire()
        raw['cards'].clear()
        with self.assertRaisesRegex(BenchError, '1–64 cards'):
            Envelope.unpack(raw)

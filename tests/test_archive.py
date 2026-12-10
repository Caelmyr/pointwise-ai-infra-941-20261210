from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import sqlite3
import unittest

from shadowbench.archive.workroom import Workroom
from shadowbench.library.glyphs import BenchError

from tests.support import prepared, sample_book, sample_pull, sample_scene, source

class TestArchive(unittest.TestCase):
    def test_restart_loads_original_edition_and_attempt_order(self):
        with prepared() as (path, room):
            hold = room.submit(source('fish-short.json'))
            receipt, _ = sample_pull()
            accepted = room.submit(receipt.wire())
            restored = Workroom(path)
            result = restored.inventory('demo-solo')
            self.assertEqual(result['pulls'], [hold, accepted])
            self.assertEqual(result['pockets'][0]['receipt'], 'return')
            self.assertEqual(restored.desk_index('autumn')['scenes'], [{'scene': 'loop', 'envelopes': 2}])
            self.assertEqual(restored.book('autumn').digest(), sample_book().digest())

    def test_same_receipt_can_be_retried_concurrently(self):
        with prepared() as (_, room):
            receipt, card = sample_pull()
            with ThreadPoolExecutor(3) as clients:
                outcomes = list(clients.map(room.submit, [receipt.wire()] * 9))
            self.assertTrue(all(result == outcomes[0] for result in outcomes))
            self.assertEqual(len(room.inventory(receipt.envelope)['pulls']), 1)
            self.assertEqual(room.pull_record(receipt.receipt)['submitted']['card'], card.number)

    def test_more_than_one_accepted_receipt_cannot_consume_the_same_card(self):
        with prepared() as (_, room):
            receipt, _ = sample_pull()
            room.submit(receipt.wire())
            with self.assertRaisesRegex(BenchError, 'already left'):
                room.submit(replace(receipt, receipt='again').wire())
            with self.assertRaisesRegex(BenchError, 'absent'):
                room.pull_record('again')

    def test_failed_press_cannot_create_an_archive_entry(self):
        with prepared() as (_, room):
            receipt, _ = sample_pull()
            bad_pull = replace(receipt, bench='changeover')
            with self.assertRaisesRegex(BenchError, 'only takes flip'):
                room.submit(bad_pull.wire())
            self.assertEqual(room.inventory(receipt.envelope)['pulls'], [])
            self.assertEqual(room.submit(receipt.wire())['status'], 'pressed')

    def test_changing_a_known_book_or_scene_is_not_a_plain_reimport(self):
        with prepared() as (_, room):
            book, scene = sample_book(), sample_scene()
            self.assertEqual(room.save_book(book)['book'], 'autumn')
            self.assertEqual(room.save_scene(scene)['scene'], 'loop')
            with self.assertRaisesRegex(BenchError, 'different content'):
                room.save_book(replace(book, width=10))
            with self.assertRaisesRegex(BenchError, 'different content'):
                room.save_scene(replace(scene, reads=scene.reads[1:]))

    def test_receipt_key_with_new_evidence_has_no_side_effect(self):
        with prepared() as (_, room):
            first, _ = sample_pull()
            second, _ = sample_pull('flip', key=first.receipt)
            room.submit(first.wire())
            with self.assertRaisesRegex(BenchError, 'different content'):
                room.submit(second.wire())
            self.assertEqual(room.inventory('demo-flip')['pulls'], [])

    def test_unverified_lamp_blocks_the_order_without_archiving_it(self):
        with prepared() as (_, room):
            room.save_scene(sample_scene('quiet'))
            order = source('solo-order.json')
            order['envelope'] = 'blocked-solo'
            order['scene'] = 'quiet'
            with self.assertRaisesRegex(BenchError, 'direction-not-rare'):
                room.file_order(order)
            with self.assertRaisesRegex(BenchError, 'absent'):
                room.envelope('blocked-solo')
            # a fixed-lamp order is refused even when its scene has swappable approval
            fixed = source('flip-order.json')
            fixed['cards'][0]['lamp'] = 'fixed'
            with self.assertRaisesRegex(BenchError, 'fixed-lamp'):
                room.file_order(fixed)

    def test_store_has_relational_foreign_keys_and_uses_wal(self):
        with prepared() as (_, room):
            with room.filing.connection() as db:
                self.assertEqual(db.execute('PRAGMA journal_mode').fetchone(), ('wal',))
            with self.assertRaises(sqlite3.IntegrityError):
                with room.filing.connection(write=True) as db:
                    db.execute("INSERT INTO envelope VALUES ('orphan','missing','{}')")
            self.assertEqual(len(room.inventory('demo-solo')['pockets']), 3)

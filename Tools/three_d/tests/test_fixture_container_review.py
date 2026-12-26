from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixture_container_review import classify


class FixtureContainerReviewTests(unittest.TestCase):
    def test_hidden_descendants_and_visible_container_contents(self):
        rows = [dict(id='Gear', placements=3, route='placed items and equipment')]
        capture = {'maps': {'a.yml': dict(sha256='a', stored=[dict(uid=2)], released=[dict(uid=4)])}}
        records = {
            1: dict(prototype='Locker', components={'ContainerContainer': {'containers': {
                'entity_storage': {'ents': [2]}, 'display': {'ent': 4, 'showEnts': True}}}}),
            2: dict(prototype='Gear', components={}),
            3: dict(prototype='Gear', components={'Transform': {'parent': 2}}),
            4: dict(prototype='Gear', components={'Transform': {'parent': 1}}),
        }
        report = classify(rows, capture, lambda path, sample: records)
        gear, = report['records']
        self.assertEqual((gear['exposed'], gear['contained']), (1, 2))
        direct, nested, released = gear['sites']['a.yml']
        self.assertEqual((direct['host'], direct['roundStart']), (1, 'stored'))
        self.assertEqual((nested['host'], nested['hiddenAncestor']), (1, 2))
        self.assertEqual(released, {'uid': 4, 'roundStart': 'released'})

    def test_migrated_alias_does_not_consume_a_direct_inventory_slot(self):
        rows = [dict(id='Gear', placements=1, route='placed items and equipment')]
        capture = {'maps': {'a.yml': dict(sha256='a', stored=[], released=[])}}
        records = {1: dict(prototype='Gear', components={}),
                   2: dict(prototype='Gear', savedPrototype='OldGear', components={})}
        gear, = classify(rows, capture, lambda path, sample: records)['records']
        self.assertEqual((gear['exposed'], gear['migrated']), (2, 1))
        self.assertEqual(gear['sites']['a.yml'][1]['savedPrototype'], 'OldGear')

    def test_mismatched_inventory_stops_report(self):
        with self.assertRaisesRegex(ValueError, 'inventory expected 1'):
            classify([dict(id='Gear', placements=1)], {'maps': {}}, lambda path, sample: {})

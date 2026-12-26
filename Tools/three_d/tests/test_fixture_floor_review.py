# CMU14 - saved fixture artwork and contact validation.
import unittest

from fixture_floor_review import reconcile, review


class FloorReviewTest(unittest.TestCase):
    def test_only_fully_concealed_are_removed(self):
        class Visibility:
            def check(self, uid, *, always_visible_layers):
                return {1: False, 2: False, 3: True, 4: None}[uid], 'tile test', 'Floor'

        defaults = {'Fixture': dict(SubFloorHide={}, Sprite=dict(layers=[{'map': ['first']}]))}
        records = {i: dict(prototype='Fixture', components={}) for i in range(1, 5)}
        records[2]['components']['SubFloorHide'] = dict(visibleLayers=['first'])
        rows = review(records, defaults, Visibility(), records)
        self.assertEqual([v['disposition'] for v in rows],
                         ['concealed', 'visible layers', 'exposed', 'unresolved'])
        self.assertEqual(rows[1]['retainedKeys'], ['first'])
        queue = [dict(id='Fixture', exposed=4, contained=3)]
        self.assertEqual(reconcile(queue, {'map': rows}), [dict(id='Fixture', exposed=3, contained=3)])
        self.assertEqual(queue[0]['exposed'], 4)
        with self.assertRaises(ValueError):
            reconcile(queue, {'map': rows[:-1]})

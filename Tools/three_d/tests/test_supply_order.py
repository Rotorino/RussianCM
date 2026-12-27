import unittest


class SundryTest(unittest.TestCase):

    def test_shared_supply_pivot(self):
        from unittest.mock import patch
        import sheet_pile_placement as placement

        name = 'CMU3DMapSundryTest'
        model = dict(parts=[dict(min=[-.2, -.2, 0], max=[.2, .2, .15], label='box', color='#FFFFFF')])
        for offset in (None, '0.125,0'):
            with self.subTest(offset=offset):
                sprite = dict(drawdepth=5)
                if offset:
                    sprite['offset'] = offset
                defaults = {'Supply': dict(Sprite=sprite, SpriteSetRenderOrder=dict(renderOrder=9))}
                records = {uid: dict(prototype='Supply', components=dict(Transform=dict(parent=1),
                           Sprite=dict(offset=f'0,{shift}'))) for uid, shift in ((27, -.25), (21, .25))}
                items = [dict(id=uid, prototype='Supply', position=[1, 1, 0], yaw=0, modelId=name,
                              matchKind='exact') for uid in records]
                with patch.object(placement, 'source_order', wraps=placement.source_order) as order:
                    placement.fit_piles(items, {name: model}, {}, records, defaults, {name}, {name}, set())
                self.assertEqual(len(order.call_args_list), 2)
                for call in order.call_args_list:
                    self.assertEqual(call.args[1]['offset'], offset or [0, 0])
                    self.assertEqual(call.args[1]['renderOrder'], 9)
                self.assertNotIn('renderOffset', items[0])
                self.assertAlmostEqual(items[1]['renderOffset'][2], .152)

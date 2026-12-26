import unittest

from beacon_states import OWNERS, RSI, resolve


class StationBeaconTest(unittest.TestCase):
    def setUp(self):
        self.stock = dict(Sprite=dict(sprite=RSI, layers=[dict(state='blink', map=['base'])]),
                          Transform=dict(anchored=True), NavMapBeacon={},
                          GenericVisualizer=dict(visuals={'enum.NavMapBeaconVisuals.Enabled': {
                              'base': {'true': {'state': 'blink'}, 'false': {'state': 'icon'}}}}))

    def test_live_enabled_and_anchored_control_state(self):
        for owner in OWNERS:
            for anchored in (True, False):
                for enabled in (True, False):
                    saved = dict(Transform=dict(anchored=anchored), NavMapBeacon=dict(enabled=enabled),
                                 Sprite=dict(sprite='editor.rsi', layers=[dict(state='surveying_device')]))
                    item = dict(prototype=owner, matchKind='exact')
                    self.assertTrue(resolve(item, {}, self.stock, dict(components=saved)))
                    self.assertEqual(item['spriteState'], 'blink' if anchored and enabled else 'icon')

    def test_boolean_visualizer_keys_from_yaml(self):
        layer = self.stock['GenericVisualizer']['visuals']['enum.NavMapBeaconVisuals.Enabled']
        for keys, valid in [((True, False), True), ((1, 0), False), (('true', False), False)]:
            layer['base'] = {keys[0]: {'state': 'blink'}, keys[1]: {'state': 'icon'}}
            item = dict(prototype='DefaultStationBeaconTEG', matchKind='exact')
            self.assertEqual(resolve(item, dict(id='test'), self.stock, dict(components={})), valid)
            if valid:
                self.assertEqual(item['spriteState'], 'blink')

    def test_ambiguous_inputs_fall_back(self):
        for changes in (dict(NavMapBeacon=dict(enabled='false')), dict(Transform=dict(anchored=1)),
                        dict(GenericVisualizer={})):
            item = dict(prototype='DefaultStationBeaconTEG', matchKind='exact')
            self.assertFalse(resolve(item, dict(id='test'), self.stock, dict(components=changes)))
            self.assertIsNone(item['modelId'])

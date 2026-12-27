# CMU14
import unittest
import numpy as np
from alley_bin_states import assemble, frame_parts, initial
from author_map_alleybins import ART, COLORS, FACES, PREFIX, Sources, geometry, models


class AlleyBins(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = {m['id']: m for m in models()}

    def test_storage(self):
        for color in COLORS:
            uid = PREFIX + color.title() + 'South0'
            model = self.lib[uid]
            layers = [dict(state=color), dict(state=color+'-open', map=['openLayer'])]
            sprite = dict(type='Sprite', sprite=ART, noRot=True, drawdepth='Overdoors',
                          offset='0.5,0.5', state=color, layers=layers)
            rules = dict(openLayer=dict(Open=dict(visible=True), Closed=dict(visible=False)))
            defaults = dict(Storage={}, Sprite=sprite, GenericVisualizer=dict(
                visuals={'enum.SharedBagOpenVisuals.BagState': rules}))
            self.assertEqual(initial(model, defaults, {'Transform': {}}), (color, None))
            self.assertIsNone(initial(model, defaults, {'Storage': {}})[0])
            layers.pop()
            self.assertIsNone(initial(model, defaults, {})[0])
            item = dict(modelId=uid, prototype=model['referencePrototype'], sourceDirection=0,
                        matchKind='exact', spriteState=color)
            variants = {}
            assemble([item], self.lib, variants)
            self.assertEqual(variants[item['geometryKey']], frame_parts(self.lib, uid, color, 0))
            assemble([item], {uid:model}, variants)
            self.assertIsNone(item['modelId'])

    def test_animated_assembly(self):
        self.assertEqual(len(self.lib), 48)
        source = Sources()
        for color in COLORS:
            for direction, face in enumerate(FACES):
                uid = PREFIX + color.title() + face + '0'
                state = color + '-open'
                self.assertEqual(self.lib[uid]['spriteStates'][state]['delays'], [60,.5,60,.5])
                for frame in (None,0,1,2,3):
                    image = source.frame(ART, color, direction).copy()
                    if frame is not None:
                        image.alpha_composite(source.frame(ART, state, direction, frame))
                    parts = frame_parts(self.lib, uid, state if frame is not None else color, frame or 0)
                    self.assertEqual(parts, list(geometry(image, direction, frame)))
                    if frame in (1,3):
                        self.assertEqual(parts, frame_parts(self.lib, uid, color, 0))
                        continue
                    low = np.array([p['min'] for p in parts])
                    high = np.array([p['max'] for p in parts])
                    delta = np.minimum(high[:,None], high) - np.maximum(low[:,None], low)
                    self.assertFalse(np.triu((delta>1e-5).all(2), 1).any())
                    adjacent = (delta>=-1e-5).all(2) & ((delta>1e-5).sum(2)>=2)
                    reached = adjacent[0]
                    while True:
                        expanded = adjacent[reached].any(0)
                        if np.array_equal(expanded, reached):
                            break
                        reached = expanded
                    self.assertTrue(reached.all())

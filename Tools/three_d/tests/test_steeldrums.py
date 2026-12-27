"""Construction drum source art and same-grid supports."""
import unittest

import numpy as np

import build_models as bm
from author_map_steeldrums import ART, MODEL, Sources, models
from inventory import load_yaml
from sheet_pile_placement import apply


class SteelDrumTest(unittest.TestCase):
    def test_shell_and_enamel(self):
        source = Sources()
        saved = load_yaml(MODEL.read_bytes())
        xx, yy = np.meshgrid((np.arange(32)-15.5)/32, (29.5-np.arange(32))/32)
        for m in models():
            entry = next(v for v in saved if v['id'] == m['id'])
            self.assertLessEqual(len(entry['parts']), 128)
            self.assertFalse(entry['sourceSpriteRotates'])
            self.assertEqual(entry['sourcePrototypes'], [m['referencePrototype']])
            front = np.full(xx.shape, np.inf)
            pixels = np.zeros((*xx.shape, 4), np.uint8)
            for panel in m['parts']:
                low, high = bm.part_bounds(panel)
                mask = ((low[0] < xx) & (xx < high[0]) & (low[2] < yy) &
                        (yy < high[2]) & (front > low[1]))
                front[mask] = low[1]
                pixels[mask] = [*bytes.fromhex(panel['color'][1:]), 255]
            np.testing.assert_array_equal(pixels, np.asarray(source.frame(ART, m['referenceState'])))

    def test_fort_mcneil_catwalk_and_fitting(self):
        ids = ('CMU3DMapSteelDrumGreen', 'CMU3DPrisonCatwalk', 'CMU3DMapHVCable')
        library = {}
        for path in bm.WORLD_SOURCE.rglob('*.yml'):
            data = path.read_bytes()
            if any(('  id: ' + model).encode() in data for model in ids):
                library.update({m['id']: m for m in load_yaml(data) if m['id'] in ids})
        saved = [(10915, 'AU14BuildBarrelGreen'), (8439, 'CMCatwalkPrison'), (9642, 'CableHV')]
        defaults = {proto: dict(Sprite=dict(drawdepth=depth))
                    for (_, proto), depth in zip(saved, ('Objects', 'FloorTiles', 'ThickWire'))}
        # The integrated grate's crossbars are 0.035 tiles high. The exposed cable fitting
        # reaches 0.121. Both need the normal 0.002-tile clearance above their contact face.
        self.assertTrue(any(p['label'].startswith('Crossbar') and float(p['max'].split(',')[2]) == .035
                            for p in library[ids[1]]['parts']))
        self.assertEqual(max(float(p['max'].split(',')[2]) for p in library[ids[2]]['parts']), .121)
        for grids, expected in [((1, 2, 2), 0), ((1, 1, 2), .037), ((1, 1, 1), .123)]:
            records = {uid: dict(prototype=proto, components=dict(Transform=dict(parent=parent)))
                       for (uid, proto), parent in zip(saved, grids)}
            items = [dict(id=uid, prototype=proto, modelId=model, matchKind='exact',
                          position=[86.5, 35.5, 0], yaw=0)
                     for (uid, proto), model in zip(saved, ids)]
            apply(items, library, {}, records, defaults)
            self.assertEqual(items[0]['position'], [86.5, 35.5, 0])
            self.assertAlmostEqual(items[0].get('renderOffset', [0, 0, 0])[2], expected)

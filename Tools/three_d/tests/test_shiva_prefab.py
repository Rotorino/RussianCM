"""Check the saved Shiva prefab crown for every cardinal and diagonal neighborhood."""
import unittest

from PIL import Image

import build_models as bm
from inventory import load_yaml
from layout import corner_parts


class ShivaPrefabTests(unittest.TestCase):
    def test_connected_top_and_stable_sides(self):
        path = bm.WORLD_SOURCE / 'colony_architecture_shiva_prefab.yml'
        model, *surfaces = load_yaml(path.read_bytes())
        self.assertEqual(model['sourcePrototypes'], ['CMUWallShivaFabDark'])
        self.assertEqual(len(model['cornerSurfaces']), 32)
        self.assertEqual(len(model['parts']), 19)
        self.assertEqual(len({s['atlasIndex'] for s in surfaces}), len(surfaces))
        resources = bm.WORLD_SOURCE.parents[2]
        patches = {}
        for s in surfaces:
            with Image.open(resources / s['texture'].lstrip('/')) as image:
                patches[s['id']] = image.convert('RGBA')
        reference = resources / 'Textures' / model['referenceRsi'] / (model['referenceState'] + '.png')
        with Image.open(reference) as image:
            isolated = image.convert('RGBA')
        self.assertEqual(isolated.size, (32, 32))
        directions = [(0, 2, 5, 1), (2, 0, 4, 2), (1, 3, 7, 0), (3, 1, 6, 3)]
        for mask in range(256):
            parts = corner_parts(model, mask)
            self.assertEqual(parts[4:], model['parts'][4:])
            top = Image.new('RGBA', (32, 32))
            for part, (direction, left, diagonal, right) in zip(parts, directions):
                index = ((mask >> left) & 1) + 2 * ((mask >> diagonal) & 1) + 4 * ((mask >> right) & 1)
                self.assertEqual(part['surface'], model['cornerSurfaces'][4 * index + direction])
                tile = patches[part['surface']]
                x = float(part['min'].split(',')[0])
                y = float(part['max'].split(',')[1])
                top.alpha_composite(tile, (round(32 * (x + .5)), round(32 * (.5 - y))))
            self.assertEqual(top.getchannel('A').getextrema(), (255, 255))
            if mask == 0:
                self.assertEqual(top.tobytes(), isolated.tobytes())

# CMU14 - the Kutjevo border's original paint around filtration alcoves.
import math
import unittest
from copy import deepcopy

from build_models import WORLD_SOURCE
from inventory import load_yaml
from terrain_cutouts import clip_parts, overlaps, rotate, vector


class PlanetIntakeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parts = next(model['parts'] for file in ('garrison_environment.yml', 'garrison_interiors.yml')
                         for model in load_yaml((WORLD_SOURCE/file).read_bytes())
                         if model['id'] == 'CMU3DKutjevoRockBorder')
        cls.cut = ((-1.49, -1.49, 0.), (1.49, 1.49, 1.1))

    def test_saved_offsets_and_rotated_grids(self):
        for turn in range(4):
            for dx, dy in ((-1, 1), (0, 1), (1, 1), (-1, 0), (1, 0)):
                origin = rotate((dx, dy, 0), turn)
                parts, status = clip_parts(self.parts, origin[:2], turn*math.pi/2, [self.cut])
                self.assertEqual(status, 'clipped')
                self.assertEqual(parts[:4], self.parts[:4])
                self.assertEqual(len(parts), 17)
                for part in parts:
                    low, high = (vector(part[key]) for key in ('min', 'max'))
                    delta = (dx, dy, 0)
                    self.assertFalse(overlaps(tuple(a+b for a,b in zip(low, delta)),
                                              tuple(a+b for a,b in zip(high, delta)), *self.cut))
                    if 'terrainRect' not in part:
                        continue
                    source = next(q for q in self.parts if q['label'] == part['label'])
                    a, b = vector(source['min']), vector(source['max'])
                    u = 0 if source['surfaceAxis'] == 'XZ' else 1
                    left, top, right, bottom = part['terrainRect']
                    for du in (.01, .41, .99):
                        x = low[u]+(high[u]-low[u])*du
                        original = (x-a[u])/(b[u]-a[u])
                        self.assertEqual(int(32*(1-original if u else original)),
                                         int(left+(right-left)*(1-du if u else du)))
                    for row in range(top, bottom):
                        z = high[2]-(high[2]-low[2])*(row-top+.5)/(bottom-top)
                        self.assertEqual(int(89*(1-z/b[2])), row)

    def test_unknown_texture_and_partial_cut_are_atomic(self):
        original = deepcopy(self.parts)
        for index in (5, 7):
            parts = deepcopy(self.parts)
            parts[index]['surface'] = 'CMU3DUnexpectedTexture'
            result, status = clip_parts(parts, (1, 1), 0, [self.cut])
            self.assertEqual(status, 'unsupported')
            self.assertIs(result, parts)
        result, status = clip_parts(self.parts, (1.25, 1), 0, [self.cut])
        self.assertEqual(status, 'unsupported')
        self.assertIs(result, self.parts)
        self.assertEqual(self.parts, original)

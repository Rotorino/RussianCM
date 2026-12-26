"""CMU14 - Charon AI core animation and independent corner selection."""
import unittest

import yaml

import author_charon_ai_core as core
import build_models as bm
from layout import corner_parts


class CharonAIHull(unittest.TestCase):
    def test_source(self):
        self.assertEqual(yaml.safe_load((bm.WORLD_SOURCE / core.OUTPUT).read_bytes()), [core.model()])

    def test_corner_masks(self):
        wall, = yaml.safe_load((bm.WORLD_SOURCE / core.OUTPUT).read_bytes())
        for table in [wall['cornerSurfaces'], *wall['liquidCornerFrames']]:
            for mask in range(256):
                n, s, e, w, ne, se, sw, nw = [bool(mask & bit) for bit in (1, 2, 4, 8, 16, 32, 64, 128)]
                states = (e+2*se+4*s, n+2*ne+4*e, w+2*nw+4*n, s+2*sw+4*w)
                pieces = corner_parts(dict(wall, cornerSurfaces=table), mask)
                expected = [table[4*state+i] for state, i in zip(states, (0, 2, 1, 3))]
                self.assertEqual([q['surface'] for q in pieces[:4]], expected)
                self.assertEqual(pieces[4:], wall['parts'][4:])

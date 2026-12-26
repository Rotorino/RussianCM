# CMU14 - saved fixture artwork and contact validation.
"""The projected concentric surfaces must match the original miner, including the ribs."""
import unittest

import numpy as np

from author_map_gasminers import ART, MODEL, PROFILES, Sources
from build_models import part_bounds
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class GasMinerTest(unittest.TestCase):
    def setUp(self):
        self.model, = load_yaml(MODEL.read_bytes())

    def test_exact_art(self):
        expected=np.asarray(Sources().frame(ART,'miner'))
        actual=np.zeros_like(expected)
        y,x = np.indices((32,32)) - 15.5
        for part in sorted(self.model['parts'],key=lambda p:part_bounds(p)[1][2]):
            lo,hi = part_bounds(part)
            self.assertEqual(lo[2],0)
            if part.get('shape')=='CylinderZ':
                inside=np.hypot(x,y)<32*hi[0]
            else:
                inside=(x>32*lo[0])&(x<32*hi[0])&(-y>32*lo[1])&(-y<32*hi[1])
            actual[inside]=list(bytes.fromhex(part['color'][1:]))+[255]
        np.testing.assert_array_equal(actual,expected)

    def test_only_bound_miner_pose(self):
        self.assertEqual(set(self.model['sourcePrototypes']),set(PROFILES))
        self.assertEqual(set(self.model['spriteStates']),{'miner'})
        source=dict(Sprite=dict(sprite=ART,state='miner'))
        for owner in PROFILES:
            for state in ('miner','broken','on'):
                instance=dict(prototype=owner,matchKind='exact',yaw=0)
                saved={'Transform':{},'Sprite':{'state':state}}
                self.assertEqual(bool(resolve_scene_pose(instance,self.model,source,saved,normalize_tint)),state=='miner')

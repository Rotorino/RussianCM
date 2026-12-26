# CMU14 - saved fixture artwork and contact validation.
"""Headwear meshes, hemlines and carrier selection."""
import unittest

import numpy as np
from author_map_hats import Sources, HATS, geometry
from headwear_placement import choose


class HeadwearTest(unittest.TestCase):
    # CMU14 - grass supports a dropped item even when scenery overhangs the tile.
    def test_ground_item_below_branches(self):
        hat = [(-.05,-.05,.05,.05,0,.031)]
        scene = [('CMU3DPlanetSavedStrataGrassSouthWest', [(-.5,-.5,.5,.5,.011,.012)]),
                 ('CMU3DPlanetCemeteryTreeRoots', [(-.5,-.5,.5,.5,1.53125,1.71875)])]
        self.assertEqual(choose(hat, scene, 0), (0,0,.014,[0]))
        scene.append(('CMU3DPlanetRMCGravestone1', [(-.1,-.1,.1,.1,0,.5)]))
        self.assertEqual(choose(hat, scene, 0), (-.15625,0,.014,[0]))

    def test_source_projection(self):
        source = Sources()
        samples = poses = 0
        for art, kind, foldable in HATS.values():
            for folded in range(1 + foldable):
                image = source.frame(art, 'icon_flipped' if folded else 'icon')
                parts = list(geometry(image, kind, folded))
                self.assertLessEqual(len(parts), 128)
                painted = np.zeros((32,32,4), dtype=np.uint8)
                for part in parts:
                    x,y,z = part['min']
                    u,v,w = part['max']
                    self.assertTrue(x < u and y < v and z == 0 and w > .012)
                    color = bytes.fromhex(part['color'][1:])
                    painted[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)] = [*color,255]
                expected = np.array(image)
                expected[expected[:,:,3]==0] = 0
                np.testing.assert_array_equal(painted, expected)
                samples += int((painted[:,:,3] > 0).sum())
                poses += 1
        self.assertEqual((poses,samples), (38,3525))

    def test_contacts(self):
        hat = [(-.15,-.1,.1,.1,0,.1),(.1,-.1,.15,.1,0,.1)]
        self.assertEqual(choose(hat, [], 0), (0,0,0,[0,0]))
        peg = ('CMU3DWoodenCoatStand',[(-.05,-.05,.05,.05,.1,1.75)])
        self.assertEqual(choose(hat,[peg],0)[:3], (0,0,1.752))
        desk = ('CMU3DSteelTable',[(-.5,-.5,.5,.5,0,.86),(.11,-.2,.14,.2,.86,.863)])
        self.assertEqual(choose(hat,[desk],0), (0,0,.862,[0,.003]))
        pen = ('CMU3DPen',[(-.04,-.24,.04,.24,.86,.92)])
        self.assertEqual(choose(hat,[desk,pen],0)[:3], (-.21875,0,.862))

"""Cardinal network appearance of ordinary same-grid anchored power cables."""
import unittest

from cable_network_states import CableNetwork
from scene import WorldTransforms


class CableNetworkTests(unittest.TestCase):
    def setUp(self):
        self.records = {1: {'prototype':'','components':{'MapGrid':{}}}}
        self.defaults = {}
        self.add(2, 0, 0)

    def add(self, uid, x, y, *, node='CableNode', group='HVPower', grid=1, rot=0,
            anchored=True, mode='Adjacent'):
        self.records[uid] = {'prototype':str(uid), 'components':{'Transform':{'parent':grid,'pos':f'{x},{y}',
            'anchored':anchored,'rot':rot}}}
        self.defaults[str(uid)] = {'NodeContainer':{'nodes':{'power':{'__type_tag__':node, 'nodeGroupID':group,
                                                                     'connection':mode}}}}

    def mask(self):
        return CableNetwork(self.records,self.defaults,WorldTransforms(self.records,self.defaults)).mask(2,'power')

    def test_all_sixteen_masks(self):
        for expected in range(16):
            for key,(x,y) in enumerate(((0,1),(0,-1),(1,0),(-1,0))):
                self.add(key+3,x,y,anchored=bool(expected & 1<<key))
            self.assertEqual(self.mask(),expected)

    def test_blockers_at_either_end_use_their_own_rotation(self):
        self.add(3,1,0)
        self.add(4,0,0,node='CableTerminalNode',rot=90)
        self.assertEqual(self.mask(),0)
        self.add(4,1,0,node='CableTerminalNode',rot=-90)
        self.assertEqual(self.mask(),0)
        self.add(4,1,0,node='CableTerminalNode',rot=90)
        self.assertEqual(self.mask(),4)

    def test_nearby_cables_require_compatible_group_grid_and_connection(self):
        self.records[5] = {'prototype':'','components':{'MapGrid':{}}}
        self.add(3,0,1,grid=5)
        self.add(4,1,0,group='MVPower')
        self.assertEqual(self.mask(),0)
        self.add(4,1,0,mode='Direct')
        self.assertIsNone(self.mask())

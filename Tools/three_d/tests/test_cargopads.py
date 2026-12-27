"""Connected stock cargo floor layers, source turns, and same-grid freight."""
from collections import defaultdict
import math
import unittest

from author_map_cargopads import ART, MESH, MODEL, PREFIX
from cargo_pads import assemble_pad, support_freight
from inventory import load_yaml
from layout import CORNER_NEIGHBOURS


class CargoPadTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = {m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def setUp(self):
        self.cells = defaultdict(list)
        self.sprite = dict(sprite=ART,layers=[dict(sprite=MESH,state='catwalk_preview')])
        self.record = dict(components=dict(Transform=dict(parent=1)))
        self.transform = dict(anchored=True)

    def assemble(self, mode='Buy', turn=0, grid=0, library=None):
        group = 'cargo_pallet_'+mode.lower()
        smooth = dict(key=group,base=group+'_')
        item = dict(id=1,prototype='CargoPallet'+mode,yaw=turn*math.pi/2,matchKind='exact',
                    modelId=PREFIX+mode+'0Q0',position=[0,0,0])
        variants = {}
        if assemble_pad(item,self.record,self.sprite,smooth,(1,0,0,grid*math.pi/2),self.cells,
                        self.transform,library or self.library,variants):
            return item
        return None

    def test_all_neighborhoods(self):
        self.assertEqual(len(self.library),80)
        for mode in ('Buy','Sell'):
            group = 'cargo_pallet_'+mode.lower()
            for mask in range(256):
                self.cells.clear()
                for bit,x,y in CORNER_NEIGHBOURS:
                    if mask & bit:
                        self.cells[1,x,y].append(group)
                for turn in range(4):
                    item = self.assemble(mode,turn)
                    self.assertEqual(item['connectionMask'],mask)
                    ids = item['geometryKey'].split(':')
                    self.assertEqual(len(ids),8)
                    for q,k in enumerate(ids[4:]):
                        self.assertEqual(k,f'{PREFIX}{mode}{item["cornerStates"][q]}Q{q}')
                        self.assertEqual(ids[q],f'{PREFIX}Mesh{turn}Q{q}')

    def test_other_grid_and_mode(self):
        self.cells[1,1,0] = ['cargo_pallet_sell']
        self.cells[2,1,0] = ['cargo_pallet_buy']
        self.assertEqual(self.assemble()['cornerStates'],[0,0,0,0])
        item = self.assemble('Sell',1,1)
        self.assertEqual(item['cornerStates'],[1,4,0,0])
        self.assertTrue(item['geometryKey'].endswith('Sell0Q0:CMU3DMapCargoPadSell1Q1:CMU3DMapCargoPadSell4Q2:CMU3DMapCargoPadSell0Q3'))

    def test_refuse_unknown_layers(self):
        library = self.library.copy()
        del library[PREFIX+'Mesh0Q1']
        self.assertIsNone(self.assemble(library=library))
        self.record['components']['Sprite'] = dict(visible=False)
        self.assertIsNone(self.assemble())
        del self.record['components']['Sprite']
        self.sprite['layers'] = []
        self.assertIsNone(self.assemble())

    def test_freight_on_same_grid_only(self):
        for parent in (1,2):
            load = dict(id=2,modelId='CMU3DMapBodyBag',position=[-.023,-.194,0])
            records = {1:self.record,2:dict(components=dict(Transform=dict(parent=parent)))}
            support_freight([self.assemble(),load],records)
            self.assertEqual(load.get('renderOffset',[0,0,0])[2],.0185 if parent==1 else 0)

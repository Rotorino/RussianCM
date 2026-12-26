"""Stock empty loader poses and obstruction clearance in saved scenes."""
import unittest

import numpy as np

from author_map_blueloader import ART, DIRECTIONS, MODEL, OWNER, PREFIX, STATE
from blue_loader import fit_blue_loaders
from inventory import load_yaml
from layout import vector


class BlueLoaderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def setUp(self):
        self.library = self.models.copy()
        self.item = dict(id=1, prototype=OWNER, position=[0,0,0], matchKind='exact', modelId=PREFIX+'0South')
        self.records = {i:dict(components=dict(Transform=dict(parent=1))) for i in (1,2,3)}
        self.defaults = {OWNER:dict(Sprite=dict(noRot=True,sprite=ART,layers=[dict(state=STATE,map=['buckledLayer'])]))}

    def resolve(self, *peers):
        variants = {}
        item = self.item.copy()
        fit_blue_loaders([item,*peers],self.library,variants,self.records,self.defaults)
        return item,variants.get(item.get('geometryKey'))

    def test_connected_geometry(self):
        self.assertEqual(len(self.models),24)
        for face in DIRECTIONS:
            self.item['modelId'] = PREFIX+'0'+face
            item,parts = self.resolve()
            self.assertEqual(item['geometryKey'],self.item['modelId']+':open')
            lo,hi = [np.array([vector(v[k]) for v in parts]) for k in ('min','max')]
            self.assertEqual(lo[:,2].min(),0.)
            delta = np.minimum(hi[:,None],hi[None,:])-np.maximum(lo[:,None],lo[None,:])
            adjacent = (delta.min(2)>=-1e-7)&((delta>1e-7).sum(2)>=2)
            unseen = set(range(1,len(parts)))
            todo = [0]
            while todo:
                new = unseen.intersection(np.flatnonzero(adjacent[todo.pop()]))
                unseen -= new
                todo.extend(new)
            self.assertFalse(unseen,face)

    def test_buckled_or_custom_appearance(self):
        for extra in ('Sprite','Strap','Appearance'):
            self.records[1]['components'][extra] = {}
            self.assertIsNone(self.resolve()[0]['modelId'])
            del self.records[1]['components'][extra]
        layer = self.defaults[OWNER]['Sprite']['layers'][0]
        layer['state'] = 'powerloader_overlay_ft'
        self.assertIsNone(self.resolve()[0]['modelId'])
        layer['state'] = STATE
        del self.library[PREFIX+'4South']
        self.assertIsNone(self.resolve()[0]['modelId'])

    def test_bosen_corner(self):
        west = dict(id=2,modelId='CMU3DSolarisReinforcedStructuralWall',matchKind='exact',position=[-1,0,0])
        vent = dict(id=3,modelId='CMU3DFloorVentPumpEast',matchKind='exact',position=[0,0,0])
        self.assertEqual(self.resolve(west,vent)[0]['renderOffset'],[.502,-.51,0])
        self.records[3]['components']['Transform']['parent'] = 2
        self.assertNotIn('renderOffset',self.resolve(west,vent)[0])

    def test_hybrisa_clearance(self):
        wall = dict(id=2,modelId='CMU3DHybrisaSpacePortReinforcedStructuralWall',matchKind='exact',
                    position=[-.01353,.536392,0])
        item,parts = self.resolve(wall)
        self.assertAlmostEqual(max(vector(p['max'])[1] for p in parts)+item['renderOffset'][1],.034392)

    # CMU14 - saved appearance and damage thresholds.
    def set_damage(self, amount):
        self.records[1]['components']['Damageable'] = dict(type='Damageable', damage=dict(types=dict(Blunt=amount)))
        self.defaults[OWNER].update(
            Damageable=dict(type='Damageable'),
            CMUPowerLoader=dict(damageStates=[dict(damage=200), dict(damage=300)]),
            Destructible=dict(thresholds=[dict(trigger=dict(__type_tag__='DamageTrigger', damage=400))]))

    def test_open_loader_below_damage_state(self):
        self.item['modelId'] = PREFIX+'0West'
        stock = self.resolve()
        for amount in (0, 54, 199):
            self.set_damage(amount)
            self.assertEqual(self.resolve(), stock)
        for amount in (-1, 200, 300, 400, True, '54', None):
            self.set_damage(amount)
            self.assertIsNone(self.resolve()[0]['modelId'])

    def test_respects_prototype_thresholds(self):
        self.set_damage(54)
        self.defaults[OWNER]['CMUPowerLoader']['damageStates'].append(dict(damage=54))
        self.assertIsNone(self.resolve()[0]['modelId'])
        self.set_damage(54)
        self.defaults[OWNER]['Destructible']['thresholds'][0]['trigger']['damage'] = 50
        self.assertIsNone(self.resolve()[0]['modelId'])
        self.set_damage(54)
        del self.defaults[OWNER]['CMUPowerLoader']
        self.assertIsNone(self.resolve()[0]['modelId'])

    def test_unknown_damage_or_occupant_falls_back(self):
        self.set_damage(54)
        for name in ('Sprite', 'Strap', 'Appearance'):
            self.records[1]['components'][name] = {}
            self.assertIsNone(self.resolve()[0]['modelId'])
            del self.records[1]['components'][name]
        self.records[1]['components']['Damageable']['damage']['types']['Heat'] = 150
        self.assertIsNone(self.resolve()[0]['modelId'])
        self.set_damage(54)
        self.records[1]['components']['Damageable']['damageContainer'] = 'Other'
        self.assertIsNone(self.resolve()[0]['modelId'])

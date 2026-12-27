"""Validate loose hunter supplies with the actual stock layers."""
import unittest

import build_models as bm
from author_map_hunteraid import MODEL, OWNERS
from inventory import component_map, load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class HunterAidTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        home = bm.ROOT / 'Content.CMU/Resources/Prototypes/CMU14/Threats/Yautja/Equipment'
        cls.stock = {p['id']:component_map(p) for f in ('devices.yml','trophies_traps.yml')
                     for p in load_yaml((home/f).read_bytes()) if p['type']=='entity' and p['id'] in OWNERS}
        cls.stock['CMUYautjaAutoInjector']['Appearance'] = {'type':'Appearance'}
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def pose(self, owner, **saved):
        return saved_pose(self.models[owner],self.stock[owner],saved,normalize_tint)[0]

    def test_coil_counts_and_overrides(self):
        owner = 'CMUYautjaRope'
        for count,level in enumerate((1,1,2,2,2,3,3,3),1):
            self.assertEqual(self.pose(owner,Stack=dict(count=count)),f'coil{level}')
        self.assertIsNone(self.pose(owner,Stack=dict(count=0)))
        self.assertIsNone(self.pose(owner,Stack=dict(layerStates=['coil2','coil3'])))
        self.assertIsNone(self.pose(owner,Sprite=dict(layers=[dict(state='coil3',color='#FFFFFF')])))

    def test_gel_print_is_constant(self):
        owner = 'CMUYautjaStabilizerGel'
        for count in range(1,7):
            self.assertEqual(self.pose(owner,Stack=dict(count=count)),'stabilizer_gel')
        self.assertIsNone(self.pose(owner,Stack=dict(count=7)))

    def test_full_crystal_follows_the_solution_layer(self):
        owner = 'CMUYautjaAutoInjector'
        self.assertEqual(self.pose(owner),'thwei_1')
        self.assertEqual(self.models[owner]['spriteStates']['thwei_1']['delays'],[6,1,1,1])
        self.assertIsNone(self.pose(owner,SolutionContainerManager={}))
        self.assertIsNone(self.pose(owner,Appearance=dict(data={'unknown':True})))

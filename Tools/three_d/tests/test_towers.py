"""Saved tower layers, single-tile cabinet and aerial clearance."""
import unittest

import build_models as bm
from author_map_towers import MODEL, OWNERS
from inventory import component_map, load_yaml, Resolver
from placement import vector
from scene import normalize_tint
from sprite_states import saved_pose


class TowerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}
        structures = bm.ROOT / 'Resources/Prototypes/_RMC14/Entities/Structures'
        paths = [bm.ROOT / 'Resources/Prototypes/Entities/Structures/base_structure.yml',
                 structures / 'Base/base_structure.yml', structures / 'communications_tower.yml', structures / 'Power/generator.yml',
                 bm.ROOT / 'Content.CMU/Resources/Prototypes/CMU14/Entities/Structures/Towers/comms_tower.yml']
        entities = {p['id']:p for path in paths for p in load_yaml(path.read_bytes()) if p['type']=='entity'}
        resolver = Resolver(entities)
        cls.defaults = {owner:component_map(resolver.resolve(owner)) for owner in OWNERS}

    def test_each_source_has_its_own_initial_pose(self):
        self.assertEqual(set(self.models),set(OWNERS))
        for owner,m in self.models.items():
            self.assertEqual(m['sourcePrototypes'],[owner])
            self.assertEqual(saved_pose(m,self.defaults[owner],{},normalize_tint),(OWNERS[owner][1][0],None))
            self.assertEqual(min(vector(p['min'])[2] for p in m['parts']),0)

    def test_colony_tower_uses_initialized_layer(self):
        model = self.models['AU14CommunicationsTowerColony']
        stock = self.defaults[model['referencePrototype']]
        self.assertEqual(stock['Sprite']['layers'][0]['state'],'static1_broken')
        for state,expected in [('Off','static1_off'),('Broken','static1_broken'),('On','static1')]:
            self.assertEqual(saved_pose(model,stock,dict(CommunicationsTower=dict(state=state)),normalize_tint),
                             (expected,None))
        for saved in [dict(CommunicationsTower=dict(xenoControlled=True)),
                      dict(Appearance=dict(data={'enum.WeededEntityLayers.Layer':True})),
                      dict(CommunicationsTower=dict(state='Unknown'))]:
            self.assertIsNone(saved_pose(model,stock,saved,normalize_tint)[0])

    def test_reactor_rims_and_chances_fascia(self):
        cabinet = self.models['RMCGeneratorFusionFake']
        self.assertEqual(set(cabinet['spriteStates']),{'off'})
        self.assertEqual(min(vector(p['min'])[0] for p in cabinet['parts']),-.5)
        self.assertEqual(max(vector(p['max'])[0] for p in cabinet['parts']),.5)
        mast = self.models['RMCCommunicationsTowerProp']
        for p in mast['parts']:
            a,b = vector(p['min']),vector(p['max'])
            if a[2] < 2.75 and b[2] > 2.69:
                self.assertGreater(a[1],0,p['label'])

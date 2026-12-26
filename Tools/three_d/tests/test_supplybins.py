"""Open and closed medical, oxygen and radiation crates."""
import unittest

from author_map_supplybins import MODEL
from crate_lid_placement import fit_medical_crates
from inventory import load_yaml
from placement import part_surface
from wooden_cabinet_states import CRATE_LAYERS, resolve_scene_pose


class SupplyBinsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The ship registry also owns the filled variant of the medical crate.
        ship = MODEL.with_name('colony_architecture_ship_crates.yml')
        owners = {'RMCCrateMedical', 'RMCCrateInternals', 'RMCCrateRadiation'}
        cls.models = {m['referencePrototype']: m for path in (ship, MODEL)
                      for m in load_yaml(path.read_bytes()) if m.get('referencePrototype') in owners}
        if cls.models.keys() != owners:
            raise AssertionError('Missing supply crate model')

    def test_doors_and_unmodeled_overlays(self):
        for owner,model in self.models.items():
            stock = dict(Sprite=dict(sprite=model['referenceRsi'],layers=CRATE_LAYERS,noRot=True),
                         EntityStorageVisuals=dict(stateDoorOpen='open',stateDoorClosed='closed'))
            for state in ('open','closed'):
                item = dict(matchKind='exact',prototype=owner)
                saved = dict(EntityStorage=dict(open=state=='open'))
                self.assertTrue(resolve_scene_pose(item,model,stock,saved,False))
                self.assertEqual(item['spriteState'],state)
                frame = model['spriteStates'][state]['frames'][0]
                self.assertEqual(bool(part_surface(frame,'Lid top')),state=='closed')
                self.assertEqual(bool(part_surface(frame,'Exposed well floor')),state=='open')
            for override in [dict(Weldable={}),dict(PaperLabel={}),dict(Appearance={})]:
                self.assertFalse(resolve_scene_pose(dict(matchKind='exact'),model,stock,override,False))

    def test_medical_crate_contacts_keep_state_and_grid(self):
        model = self.models['RMCCrateMedical']
        library = {model['id']:model}
        for state,label in [('open','Exposed well floor'),('closed','Lid top')]:
            for peer,dx,dz,parent in [('CMU3DMapRMCRadiatorRedWest',-.15825,0,1),
                                      ('CMU3DPrisonCatwalk',0,.037,1),('CMU3DPrisonCatwalk',0,0,2)]:
                records = {i:dict(components=dict(Transform=dict(parent=g))) for i,g in [(3,1),(4,parent)]}
                crate = dict(modelId=model['id'],id=3,position=[1,2,0],geometryKey=state,matchKind='exact')
                neighbor = dict(modelId=peer,id=4,position=[1,2,0],matchKind='exact')
                variants = {state:model['spriteStates'][state]['frames'][0]['parts']}
                fit_medical_crates([crate,neighbor],library,variants,records)
                old = part_surface(dict(parts=variants[state]),label)
                new = part_surface(dict(parts=variants[crate['geometryKey']]),label)
                for a,b in zip(old,new):
                    self.assertAlmostEqual(b[0]-a[0],dx)
                    self.assertAlmostEqual(b[2]-a[2],dz)
                self.assertEqual(crate['position'],[1,2,0])

"""Stock steel crate label ownership and shared-cell conveyor contact."""
import unittest

from author_map_steelbins import MODEL
from crate_lid_placement import fit_steel_crates
from inventory import load_yaml
from placement import part_surface
from wooden_cabinet_states import LAYERS, resolve_scene_pose


class SteelBinsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_empty_paper_slot(self):
        key = 'enum.PaperLabelVisuals.Layer'
        rules = {'true':dict(visible=True),'false':dict(visible=False)}
        for model in self.models.values():
            stock = dict(Sprite=dict(sprite=model['referenceRsi'],noRot=True,
                                     layers=[*LAYERS[:3],dict(state='paper',sprite='Structures/Storage/Crates/labels.rsi',
                                                               map=[key])]),
                         PaperLabel={},ItemSlots={},
                         GenericVisualizer=dict(visuals={'enum.PaperLabelVisuals.HasLabel':{key:rules}}),
                         EntityStorageVisuals=dict(stateDoorOpen='open',stateDoorClosed='closed'))
            for state in ('closed','open'):
                item = dict(matchKind='exact')
                saved = dict(EntityStorage=dict(open=state=='open'),
                             ContainerContainer=dict(containers=dict(paper_label=dict(ent=None))))
                self.assertTrue(resolve_scene_pose(item,model,stock,saved,False))
                self.assertEqual(item['spriteState'],state)
                saved['ContainerContainer']['containers']['paper_label']['ent'] = 5
                self.assertFalse(resolve_scene_pose(item,model,stock,saved,False))
            del stock['PaperLabel']
            self.assertFalse(resolve_scene_pose(dict(matchKind='exact'),model,stock,{},False))

    def test_conveyor_lifts_the_lid_and_recessed_well(self):
        model = self.models['CrateGenericSteel']
        for state,label in [('open','Exposed well floor'),('closed','Lid top')]:
            for parent,rise in [(1,.152),(2,0)]:
                records = {i:dict(components=dict(Transform=dict(parent=g))) for i,g in [(3,1),(4,parent)]}
                crate = dict(modelId=model['id'],id=3,position=[1,2,0],geometryKey=state,matchKind='exact')
                belt = dict(modelId='CMU3DConveyorBelt',id=4,position=[1,2,0],matchKind='exact')
                poses = {state:model['spriteStates'][state]['frames'][0]['parts']}
                fit_steel_crates([crate,belt],{model['id']:model},poses,records)
                old = part_surface(dict(parts=poses[state]),label)
                new = part_surface(dict(parts=poses[crate['geometryKey']]),label)
                for a,b in zip(old,new):
                    self.assertAlmostEqual(b[2]-a[2],rise)
                self.assertEqual(crate['position'],[1,2,0])

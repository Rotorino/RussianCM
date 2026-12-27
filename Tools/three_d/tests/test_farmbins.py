# CMU14
"""Empty paper slots, powered lock lamp and rigid clearances of farm stores."""
import unittest

from author_map_farmbins import LIVESTOCK, MODEL, PREFIX
from inventory import load_yaml
from wooden_cabinet_states import LAYERS, SECURE_LAYERS, resolve_scene_pose


class FarmBinsTest(unittest.TestCase):
    def test_stock_poses_and_overrides(self):
        key = 'enum.PaperLabelVisuals.Layer'
        rules = {True:dict(visible=True),False:dict(visible=False)}
        for model in load_yaml(MODEL.read_bytes()):
            paper = dict(state='paper',sprite='Structures/Storage/Crates/labels.rsi',map=[key])
            layers = [*LAYERS[:3],paper]
            secure = model['id']==PREFIX+'ExoticSeeds'
            if secure:
                layers = [dict(state='base'),LAYERS[1],LAYERS[2],SECURE_LAYERS[2],dict(paper,offset='-0.5,0')]
            elif model['referenceRsi']==LIVESTOCK:
                layers = [dict(state='base'),LAYERS[1],dict(paper,offset='-0.25,0.625')]
            stock = dict(Sprite=dict(sprite=model['referenceRsi'],noRot=True,layers=layers),
                         EntityStorageVisuals=dict(stateDoorClosed='closed',stateDoorOpen='open'),
                         ItemSlots={},PaperLabel={},
                         GenericVisualizer=dict(visuals={'enum.PaperLabelVisuals.HasLabel':{key:rules}}))
            if secure:
                stock.update(Lock={},LockVisuals=dict(type='LockVisuals'))
            cases = [({},'locked' if secure else 'closed'),(dict(EntityStorage=dict(open=True)),'open'),
                     (dict(ContainerContainer=dict(containers=dict(paper_label=dict(ent=7)))),None),
                     (dict(Sprite={}),None),(dict(Weldable={}),None)]
            if secure:
                cases.append((dict(Lock=dict(locked=False)),'unlocked'))
            for saved, expected in cases:
                item = dict(matchKind='exact')
                self.assertEqual(resolve_scene_pose(item,model,stock,saved,None),expected is not None)
                self.assertEqual(item.get('spriteState'),expected)

    def test_clearance_and_contact(self):
        from author_map_farmbins import models
        carrier = next(models())
        for pose in carrier['spriteStates'].values():
            parts = pose['frames'][0]['parts']
            self.assertEqual(min(p['min'][2] for p in parts),-.01)
            for p in parts:
                if p['min'][1]<.34375 and p['max'][1]>-.34375:
                    self.assertGreaterEqual(p['min'][2],.1)

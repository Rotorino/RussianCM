"""Large kitchen grinder stock fill and unknown slot rejection."""
import unittest

from author_map_shipgrinders import MODEL
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class ShipGrindersTest(unittest.TestCase):
    def test_initial_layers(self):
        model, = load_yaml(MODEL.read_bytes())
        sprite=dict(type='Sprite',sprite=model['referenceRsi'],offset='0.0,0.4',snapCardinals=True,
                    layers=[dict(state='grinder_empty',map=['grinder'])])
        rules={'enum.ReagentGrinderVisualState.BeakerAttached':{'grinder':{
            'false':dict(state='grinder_empty'),'true':dict(state='grinder_beaker_attached')}}}
        defaults=dict(Sprite=sprite,ReagentGrinder={},ItemSlots=dict(slots=dict(beakerSlot={})),
                      GenericVisualizer=dict(visuals=rules),ContainerFill=dict(containers=dict(beakerSlot=['LargeBeaker'])))
        self.assertEqual(saved_pose(model,defaults,{'Transform':{}},normalize_tint),('grinder_beaker_attached',None))
        for kind in ('ItemSlots','ContainerContainer','Appearance','Sprite'):
            self.assertIsNone(saved_pose(model,defaults,{kind:{}},normalize_tint)[0])
        defaults['ContainerFill']=dict(containers=dict(beakerSlot=['Unknown']))
        self.assertIsNone(saved_pose(model,defaults,{},normalize_tint)[0])

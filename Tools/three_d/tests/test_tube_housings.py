"""Empty light slots must not inherit the occupied preview."""
import unittest

from author_map_tube_housings import FAMILIES, MODEL, PREFIX, RSI
from inventory import load_yaml
from layout import inside_wall_parts
from light_states import resolve_housing
from build_models import vector


class TubeHousingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def test_initial_slot_and_overrides(self):
        for name,(prefix,owners) in FAMILIES.items():
            model = self.models[PREFIX+name]
            states = dict(Empty=prefix+'-empty', On=prefix+'1', Off=prefix+'0',
                          Broken=prefix+'-broken', Burned=prefix+'-burned')
            sprite = dict(sprite=RSI,offset='0, 1',layers=[dict(state=states['On'],map=['enum.PoweredLightLayers.Base'])])
            defaults = dict(Sprite=sprite, PoweredLightVisuals=dict(spriteStateMap=states), PoweredLight=dict(bulb='Tube'))
            if name=='Red':
                defaults['PoweredLight']['hasLampOnSpawn']='RMCLightTubeRed'
            for owner in owners:
                entity = dict(prototype=owner, matchKind='exact', modelId=model['id'])
                resolve_housing(entity,model,defaults,dict(componentTypes=['Fixtures','Transform']),)
                self.assertEqual(entity['poweredLightState'],states['On' if name=='Red' else 'Empty'])
                for override in ('Sprite','Appearance','ContainerContainer','PoweredLight'):
                    item = entity.copy()
                    resolve_housing(item,model,defaults,dict(componentTypes=[override]))
                    self.assertIsNone(item['modelId'])

    def test_sockets_and_rail_touch_the_room_side(self):
        for model in self.models.values():
            for pose in model['poweredLightStates'].values():
                parts = inside_wall_parts(pose['parts'])
                self.assertLessEqual(len(parts),128)
                self.assertAlmostEqual(min(vector(p['min'])[1] for p in parts),-.5)
                self.assertAlmostEqual(max(vector(p['max'])[1] for p in parts),-.411)

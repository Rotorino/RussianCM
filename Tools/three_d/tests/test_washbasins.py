"""Washbasins retain their supply and drain distinction."""
import unittest

from author_map_washbasins import MODEL, RSI, PREFIX
from inventory import load_yaml
from washbasin_states import dry_basin
from build_models import part_bounds


class WashbasinTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def test_drain_is_independent(self):
        for suffix in ('Wall','Stem'):
            model = self.models[PREFIX+suffix]
            for owner in model['sourcePrototypes']:
                defaults = dict(Sprite=dict(sprite=RSI,layers=[dict(state=model['referenceState']),
                    dict(map=['enum.SolutionContainerLayers.Fill'],state='sink-fill-1',visible=False)]),
                    SolutionManager=dict(solutions=['SolutionDrainNormal']),
                    SolutionContainerVisuals=dict(solutionName='drainBuffer',fillBaseName='sink-fill-',maxFillLevels=1))
                if owner in ('Sink','SinkStemlessWater'):
                    defaults['Solution'] = dict(solution=dict(reagents=[dict(ReagentId='Water',Quantity=480)]))
                instance = dict(prototype=owner,matchKind='exact')
                self.assertTrue(dry_basin(model,instance,defaults,{}))
                for component in ('Sprite','SolutionManager','ContainerContainer','Appearance','Solution'):
                    self.assertFalse(dry_basin(model,instance,defaults,dict(componentTypes=[component])))
                defaults['SolutionContainerVisuals']['solutionName']='tank'
                self.assertFalse(dry_basin(model,instance,defaults,{}))

    def test_water_rests_in_bowl(self):
        for suffix,bottom in [('Wall',.836),('Stem',0)]:
            parts = [part_bounds(p) for p in self.models[PREFIX+suffix]['parts']]
            self.assertAlmostEqual(min(a[2] for a,b in parts), bottom)
            for fluid in self.models[PREFIX+'Fill']['parts']:
                low,high = part_bounds(fluid)
                contacts = [(a,b) for a,b in parts if all(min(high[k],b[k])>max(low[k],a[k]) for k in range(2))]
                self.assertTrue(any(abs(b[2]-low[2])<.00001 for a,b in contacts))
                self.assertFalse(any(min(b[2],high[2])>max(a[2],low[2]) for a,b in contacts))

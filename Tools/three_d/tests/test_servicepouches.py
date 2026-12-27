# CMU14 - saved fixture artwork and contact validation.
"""Dropped standard pouches with the closed layer below the open layer."""
import unittest

from author_map_servicepouches import MODEL, PROFILES
from inventory import load_yaml
from medic_belt_states import resolve
from scene import normalize_tint
from sheet_pile_placement import apply


class ServicePouchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = {m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def test_layers_and_fill(self):
        self.assertEqual(len(self.library), len(PROFILES))
        for model in self.library.values():
            self.assertEqual(set(model['spriteStates']), {'icon','open','closed'})
            sprite = dict(sprite=model['referenceRsi'], layers=[
                dict(state='icon'), dict(state='closed',map=['closedLayer']), dict(state='open',map=['openLayer'])])
            defaults = dict(Sprite=sprite, CMStorageVisualizer=dict(storageOpen='openLayer', storageClosed='closedLayer'))
            for owner in model['sourcePrototypes']:
                item = dict(prototype=owner,matchKind='exact',yaw=.33)
                for state in ('icon','closed'):
                    defaults['StorageFill'] = dict(contents=[] if state=='icon' else [dict(id='CMBurnKit10')])
                    record = dict(components=dict(Sprite=dict(type='Sprite',offset='0.15625,0.59375')))
                    self.assertTrue(resolve(item,model,defaults,record,'Urban',normalize_tint,self.library))
                    self.assertEqual(item['spriteState'],state)
                for saved in (dict(Storage={}),dict(Sprite=dict(state='alt')),dict(ContainerContainer={})):
                    item = dict(prototype=owner,matchKind='exact',yaw=0)
                    self.assertFalse(resolve(item,model,defaults,dict(components=saved),'Urban',normalize_tint,self.library))

    def test_coincident_pouches_stack(self):
        name = 'CMU3DMapCarryBagPouchCassette'
        owner = 'RMCPouchCassette'
        records = {u:dict(prototype=owner,components=dict(Transform=dict(parent=1))) for u in range(10,14)}
        items = [dict(id=u,prototype=owner,modelId=name,matchKind='exact',
                      position=[-7.5,1.5,0],yaw=0) for u in reversed(records)]
        apply(items,self.library,{},records,{owner:dict(Sprite=dict(drawdepth='Items'))})
        heights = sorted(e.get('renderOffset',[0,0,0])[2] for e in items)
        for i,height in enumerate(heights):
            self.assertAlmostEqual(height,i*.088,places=5)

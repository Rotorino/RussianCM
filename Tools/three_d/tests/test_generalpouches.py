# CMU14 - map fixture review.
"""Dropped standard pouches with the closed layer below the open layer."""
import unittest

from author_map_generalpouches import MODEL, PROFILES
from inventory import load_yaml
from medic_belt_states import resolve
from scene import normalize_tint


class GeneralPouchTest(unittest.TestCase):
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


    def test_cash_filter_is_not_contents(self):
        model, = self.library.values()
        defaults = dict(Sprite=dict(sprite=model['referenceRsi'], layers=[dict(state='icon'),
            dict(state='closed', map=['closedLayer']), dict(state='open', map=['openLayer'])]),
            CMStorageVisualizer=dict(storageOpen='openLayer', storageClosed='closedLayer'))
        saved = dict(Sprite=dict(type='Sprite', state='source', offset='-0.21875,0.375',
                                 sprite='CMU14/Bosenmori/Exact/ef9bbb858b986660a9c0.rsi'),
                     Storage=dict(type='Storage', maxItemSize='Small', grid=['0,0,5,1'],
                                  whitelist=dict(components=['Cash'])))
        item = dict(prototype='RMCPouchGeneral', matchKind='exact', yaw=0)
        self.assertTrue(resolve(item, model, defaults, dict(components=saved), 'Urban', normalize_tint, self.library))
        self.assertEqual(item['spriteState'], 'icon')
        self.assertNotIn('materialOffset', item)
        saved['ContainerContainer'] = {}
        self.assertFalse(resolve(item, model, defaults, dict(components=saved), 'Urban', normalize_tint, self.library))

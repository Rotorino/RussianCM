# CMU14
"""Only the three Bosenmori prints may replace the normal material artwork."""
import unittest

from author_map_stockhides import models
from placement import resolve_placements
from stock_hide_states import BINDINGS, selected


class StockHidesTest(unittest.TestCase):
    def test_appearance(self):
        library = {m['id']:m for m in models()}
        for (owner, art, state), name in BINDINGS.items():
            self.assertFalse(library[name]['sourcePrototypes'])
            self.assertLessEqual(len(library[name]['parts']),128)
            sprite = dict(sprite=art,layers=[dict(state=state)])
            self.assertEqual(selected(owner,dict(Sprite=sprite)),name)
            self.assertIsNone(selected(owner,{}))
            for replacement in [dict(sprite='other.rsi'),dict(layers=[dict(state=state,visible=False)]),
                                dict(offset='1,0'),dict(layers=sprite['layers']*2)]:
                self.assertIsNone(selected(owner,dict(Sprite={**sprite,**replacement})))

    def test_same_grid(self):
        wall = 'CMU3DSandstoneTempleRunedStructuralWall'
        hide = 'CMU3DMapHideCat'
        crown = dict(label='SW connected crown',min=[-.5,-.5,2.76],max=[.5,.5,2.8])
        library = {wall:dict(id=wall,parts=[crown]),hide:dict(id=hide,parts=[dict(label='Fur',min=[-.2,-.2,0],max=[.2,.2,.04])],placement='surface')}
        rows = [dict(id=i,modelId=name,prototype=name,position=[0,0,0],yaw=0,matchKind='exact')
                for i,name in enumerate((wall,hide,hide),1)]
        records = {i:dict(components={'Transform':{'parent':parent}}) for i,parent in enumerate((1,1,2),1)}
        resolve_placements(rows,library.values(),records=records)
        self.assertEqual(rows[1]['support']['entity'],1)
        self.assertEqual(rows[1]['renderOffset'][2],2.802)
        self.assertNotIn('support',rows[2])

    def test_unrelated_materials(self):
        for sprite in [None, {}, {'sprite':[], 'layers':[{'state':'chitin'}]},
                       {'sprite':'Objects/Materials/materials.rsi','layers':[{'state':[]}]}]:
            self.assertIsNone(selected('MaterialHideBear', {'Sprite':sprite}))
        for (owner, art, state) in BINDINGS:
            self.assertIsNone(selected(owner, dict(Sprite=dict(sprite=art,layers=[dict(state='chitin-chunk')]))))
            self.assertIsNone(selected('Other', dict(Sprite=dict(sprite=art,layers=[dict(state=state)]))))

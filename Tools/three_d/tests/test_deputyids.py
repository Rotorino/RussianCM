# CMU14 - saved fixture artwork and contact validation.
"""Check embossed CMB card geometry, stock order and desk-edge clearance."""
import unittest

import numpy as np
from author_map_deputyids import ART, MODEL, OWNERS, Sources
from inventory import load_yaml
from placement import vector
from sheet_pile_placement import apply


class DeputyIDsTest(unittest.TestCase):
    def setUp(self):
        self.models=load_yaml(MODEL.read_bytes())

    def test_badge_projection_and_continuity(self):
        self.assertEqual([m['referencePrototype']for m in self.models],list(OWNERS))
        source=np.asarray(Sources().frame(ART,'icon')).copy()
        source[source[:,:,3]==0]=0
        for m in self.models:
            self.assertLessEqual(len(m['parts']),128)
            actual=np.zeros_like(source)
            roof=np.zeros((32,32))
            for part in m['parts']:
                x,y,z=vector(part['min'])
                u,v,w=vector(part['max'])
                span=np.s_[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)]
                self.assertTrue(np.all(roof[span]==z))
                self.assertGreater(w,z)
                actual[span]=list(bytes.fromhex(part['color'][1:]))
                roof[span]=w
            np.testing.assert_array_equal(actual,source)

    def layout(self,wall,observed=False):
        badge=self.models[1]['id']
        def item(uid,model,x,y):
            return dict(id=uid,prototype=OWNERS[1] if model==badge else model,
                        position=[x,y,0],yaw=0,matchKind='exact',modelId=model,renderOffset=[0,0,.862])
        items=[item(1,badge,.42,.861145),item(2,badge,.45,.61),item(3,badge,.50,.61),
               item(4,'CMU3DBlackDesk',.5,.5)]
        if wall:
            items.append(item(5,'CMU3DReinforcedPrisonWall',.5,1.5))
        records={v['id']:dict(prototype=v['prototype'],components={'Transform':dict(parent=1)})for v in items}
        if observed:
            records[2]['observedClientUid']=101
            records[3]['observedClientUid']=100
        defaults={v['prototype']:{'Sprite':dict(drawdepth='Items')} for v in items}
        apply(items,{badge:self.models[1]}, {},records,defaults)
        return [v['renderOffset']for v in items[:3]]

    def test_wall_removal(self):
        self.assertAlmostEqual(self.layout(True)[0][1],-.249145)
        self.assertEqual(self.layout(False)[0][1],0)

    def test_tied_row(self):
        self.assertEqual([round(v[2],6)for v in self.layout(True)],[.862,.888,.914])
        self.assertEqual([round(v[2],6)for v in self.layout(True,True)],[.862,.914,.888])

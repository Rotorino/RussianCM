"""Verify dropped bag layers and the stock item slot contents."""
import unittest

from author_map_smallcases import BODIES, MODEL
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class SmallCasesTest(unittest.TestCase):
    def test_starting_layers(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual(sum(len(m['sourcePrototypes']) for m in models), 7)
        for m in models:
            for owner in m['sourcePrototypes']:
                with self.subTest(owner=owner):
                    sprite = dict(sprite=m['referenceRsi'], noRot=False)
                    defs = dict(Sprite=sprite, Appearance={})
                    if owner == 'CMPackFlare':
                        sprite['layers'] = [dict(state='m94_e',map=['emptyLayer']),dict(state='m94',map=['fullLayer'])]
                        defs['CMItemSlots'] = dict(count=8, startingItem='CMFlare',
                                                 slot=dict(name='Flare', whitelist=dict(tags=['RMCFlare'])))
                        selected = dict(emptyLayer=dict(Full=dict(visible=False)),fullLayer=dict(Full=dict(visible=True)))
                        defs['GenericVisualizer'] = dict(visuals={'enum.CMItemSlotsLayers.Fill':selected})
                        expected = 'm94'
                    else:
                        body = next(state for state, owners in BODIES.items() if owner in owners)
                        sprite['layers'] = [dict(state=body,map=['bottleSurfaceLayer']),
                                            dict(state='open',map=['openLayer']),dict(state='closed',map=['closedLayer'])]
                        defs['Storage'] = {}
                        selected = dict(openLayer=dict(Closed=dict(visible=False)), closedLayer=dict(Closed=dict(visible=True)))
                        defs['GenericVisualizer'] = dict(visuals={'enum.SharedBagOpenVisuals.BagState':selected})
                        expected = 'closed'
                    self.assertEqual(saved_pose(m,defs,dict(Transform={}),normalize_tint),(expected,None))
                    for key in ('Sprite','Appearance','ContainerContainer'):
                        self.assertIsNone(saved_pose(m,defs,{key:{}},normalize_tint)[0])
                    sprite['layers'][0]['state'] = 'unknown'
                    self.assertIsNone(saved_pose(m,defs,{},normalize_tint)[0])

    def test_hybrisa_four_canisters_in_mixed_cap_states(self):
        from itertools import product
        import build_models as bm
        from sheet_pile_placement import apply, vector

        model = next(m for m in load_yaml(MODEL.read_bytes()) if m['referencePrototype']=='CMPillCanister')
        rack = next(m for m in load_yaml((bm.WORLD_SOURCE/'garrison_models.yml').read_bytes())
                    if m['id']=='CMU3DStorageRack')
        owner = 'CMPillCanisterTricordrazine'
        defs = {owner:dict(Sprite=dict(drawdepth='Items')), 'CMRack':dict(Sprite={})}
        points = [(21436,-103.76251,-129.33244), (50445,-103.27814,-129.33244),
                  (50446,-103.77814,-129.7387), (50447,-103.29376,-129.72307)]
        poses = {k:v['frames'][0]['parts'] for k,v in model['spriteStates'].items()}
        for states in product(('closed','open'), repeat=4):
            items = [dict(id=uid,prototype=owner,modelId=model['id'],matchKind='exact',
                          position=[x,y,0],yaw=0,renderOffset=[0,0,.95],geometryKey=state,spriteState=state)
                     for (uid,x,y),state in zip(points,states)]
            items.append(dict(id=6847,prototype='CMRack',modelId=rack['id'],position=[-103.5,-129.5,0],
                              matchKind='exact',yaw=0))
            records = {v['id']:dict(prototype=v['prototype'],components=dict(Transform=dict(parent=1))) for v in items}
            apply(items,{model['id']:model,rack['id']:rack},poses,records,defs)
            for i,item in enumerate(items[:4]):
                dx,dy,z = item['renderOffset']
                self.assertAlmostEqual(item['position'][0]+dx, -103.5+(.22 if i%2 else -.22))
                self.assertAlmostEqual(item['position'][1]+dy, -129.5+(.06 if i<2 else 0))
                if i<2:
                    self.assertAlmostEqual(z,.95)
                    continue
                self.assertEqual(item['support']['entity'],points[i-2][0])
                self.assertAlmostEqual(z, .95+max(vector(p['max'])[2] for p in poses[states[i-2]])+.002)

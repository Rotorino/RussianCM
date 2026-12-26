"""Verify the deployed field tent projection, segmented openings, and state fallback."""
import unittest
import numpy as np

from author_map_fieldtents import ART, MODEL, OWNER, ROOT, STYLES
from author_redux_coverage import Sources
from field_tents import assemble_tents, clear_ladders
from inventory import load_yaml
from layout import vector


def projected(parts):
    depth=np.full((160,160),-1.)
    rgba=np.zeros((160,160,4),np.uint8)
    for p in parts:
        x,y,z=vector(p['min'])
        X,Y,Z=vector(p['max'])
        l,r=round(48+32*x),round(48+32*X)
        t=max(0,round(80-32*Y-16*Z))
        b=min(160,round(80-32*y-16*z))
        if r<=l or t>=b:
            continue
        top=np.minimum(Z,2*((79.5-np.arange(t,b))/32-y))[:,None]
        view=depth[t:b,l:r]
        rgba[t:b,l:r][top>view]=[*bytes.fromhex(p['color'][1:]),255]
        np.maximum(view,top,out=view)
    return rgba


class TentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library={m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def tent(self,style,library=None,saved=None):
        owner=OWNER+style
        item=dict(id=1,prototype=owner,modelId=ROOT+style,position=[0,0,0],matchKind='exact')
        sprite=dict(sprite=ART,offset='1,0',layers=[dict(state=k)for k in STYLES[style]])
        defaults={owner:dict(Sprite=sprite,ItemCamouflage=dict(colors=dict(Jungle='#FFFFFF')))}
        variants={}
        assemble_tents([item],library or self.library,variants,{1:dict(components=saved or {})},defaults,'Jungle')
        return item,variants.get(item.get('geometryKey'))

    def test_stock_visible_and_faded(self):
        src=Sources()
        for style,states in STYLES.items():
            item,parts=self.tent(style)
            self.assertEqual(item['modelId'],ROOT+style)
            for faded in (False,True):
                ref=np.zeros((160,160,4),np.uint8)
                for name in states:
                    if faded and name.endswith('_roof'):
                        continue
                    pixels=np.array(src.frame(ART,name))
                    ref[pixels[:,:,3]>0]=pixels[pixels[:,:,3]>0]
                visible=[p for p in parts if not faded or '_roof ' not in p['label']]
                self.assertTrue(np.array_equal(projected(visible),ref),(style,faded))

    def test_passage(self):
        for style in STYLES:
            _,parts=self.tent(style)
            for p in parts:
                x,y,z=vector(p['min'])
                X,Y,Z=vector(p['max'])
                if z>=1.5:
                    continue
                self.assertFalse(y<-2.46 and X>-.8 and x<-.2,p)
                if style.startswith('Extended'):
                    self.assertFalse(y<-.25 and Y>-1.25 and x<.55 and X>.35,p)

    def test_unsupported(self):
        library=self.library.copy()
        del library[ROOT+'BigRoofPart3']
        self.assertIsNone(self.tent('Big',library)[1])
        self.assertIsNone(self.tent('Big',saved={'Sprite':{}})[1])

    def test_bunk_ladder(self):
        tent,_=self.tent('Standard')
        for grid in (1,2):
            bunk=dict(id=2,modelId='CMU3DRMCBedBunkGreen',matchKind='exact',position=[0,-1,0],yaw=0)
            records={u:dict(components=dict(Transform=dict(parent=g)))for u,g in ((1,1),(2,grid))}
            clear_ladders([tent,bunk],records)
            self.assertEqual(bunk.get('renderOffset',[0])[0],-.004 if grid==1 else 0)

    def test_exterior_shower_mount(self):
        from field_tent_contacts import fit_tent_sites
        for grid in (1,2):
            tent,_=self.tent('StandardMedical')
            shower=dict(id=2,modelId='CMU3DWallShower',matchKind='exact',position=[1,-1,0],yaw=np.pi/2,
                        renderYaw=1.5*np.pi)
            records={u:dict(components=dict(Transform=dict(parent=g))) for u,g in ((1,1),(2,grid))}
            library={shower['modelId']:dict(parts=[dict(min=[-.027,-.604,.37],max=[.027,-.56,2.2])])}
            variants={}
            fit_tent_sites([tent,shower],records,library,variants)
            if grid==1:
                self.assertEqual(shower['renderOffset'],[-1,0,0])
                self.assertEqual(shower['renderYaw'],np.pi/2)
                self.assertLess(-variants[shower['geometryKey']][0]['min'][1],.59)
            else:
                self.assertNotIn('geometryKey',shower)
                self.assertEqual(shower['renderYaw'],1.5*np.pi)

    def test_catwalk_support(self):
        from field_tent_contacts import fit_tent_sites
        deck=[dict(id=u,modelId='CMU3DPrisonCatwalk',matchKind='exact',position=[x,y,0])
              for u,(x,y) in enumerate([(-1,0),(-1,-1),(-1,-2),(0,-2),(1,0)],2)]
        for grid in (1,2):
            tent,_=self.tent('Big')
            records={u:dict(components=dict(Transform=dict(parent=grid if u==6 else 1)))for u in range(1,7)}
            fit_tent_sites([tent,*deck],records,{}, {})
            self.assertEqual(tent.get('renderOffset',[0,0,0])[2],.0355 if grid==1 else 0)

    def test_generated_neighbors_have_no_saved_grid(self):
        from field_tent_contacts import fit_tent_sites
        tent,_=self.tent('Big')
        records={1:dict(components=dict(Transform=dict(parent=1))),2:dict(components={})}
        decal=dict(id=-1,modelId='decal',matchKind='exact',position=[0,0,0])
        deck=[dict(id=u,modelId='CMU3DPrisonCatwalk',matchKind='exact',position=[x,y,0])
              for u,(x,y) in enumerate([(-1,0),(-1,-1),(-1,-2),(0,-2),(1,0)],2)]
        fit_tent_sites([tent,decal,*deck],records,{}, {})
        self.assertNotIn('renderOffset',tent)
        fit_tent_sites([tent,decal,*deck],{}, {}, {})
        self.assertNotIn('renderOffset',tent)

    def test_window_end_fit(self):
        from field_tent_contacts import fit_parts
        item=dict(modelId='window',yaw=np.pi/2)
        library={'window':dict(parts=[dict(min=[-.5,-.49,0],max=[.5,-.38,1.9])])}
        variants={}
        fit_parts(item,library,variants,(0,0,0,.015))
        panel=variants[item['geometryKey']][0]
        self.assertAlmostEqual(panel['min'][0],-.485)
        self.assertEqual(panel['max'],[.5,-.38,1.9])
        self.assertEqual(library['window']['parts'][0]['min'][0],-.5)

    def test_gathered_workbench_curtain(self):
        from field_tent_contacts import fit_tent_sites
        tent,parts=self.tent('Extended')
        desk=dict(id=2,modelId='CMU3DBlackDesk',yaw=0,matchKind='exact',position=[1,0,0])
        cups=[dict(id=u,modelId='CMU3DCMBeakerLargeMedicalSmallCloud',position=[x,.5,0],matchKind='exact')
              for u,x in ((3,.875),(4,1.125))]
        records={i:dict(components=dict(Transform=dict(parent=1)))for i in range(1,5)}
        variants={tent['geometryKey']:parts}
        fit_tent_sites([tent,desk,*cups],records,{desk['modelId']:dict(parts=[])},variants)
        lifted=variants[tent['geometryKey']]
        self.assertTrue(tent['geometryKey'].endswith(':gathered'))
        self.assertTrue(np.array_equal(projected(parts),projected(lifted)))
        for p in lifted:
            x,y,z=vector(p['min'])
            X,Y,Z=vector(p['max'])
            self.assertFalse(y>=.489 and x<1.4 and X>.6 and z<1.30 and Z<=2)

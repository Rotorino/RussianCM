"""Build the remaining fixed lattice, support, pressure-wall and grating assemblies."""
from copy import deepcopy
import json

from PIL import Image

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_colony_architecture import CORNERS,compose
from author_colony_platforms import opaque_rects
from author_ship_hulls import box
from inventory import Resolver,component_map,load_prototypes
from layout import corner_parts


def catwalk(batch,folder,meta):
    rects=((16,16,32,32),(0,0,16,16),(16,0,32,16),(0,16,16,32))
    parts,slots,frames=[],[],{}
    for state in range(8):
        name=f'catwalk_{state}'
        assert {'name':name,'directions':4} in meta['states']
        sheet=Image.open(folder/(name+'.png')).convert('RGBA')
        for d,rect in enumerate(rects):
            x,y=d%(sheet.width//32)*32,d//(sheet.width//32)*32
            full=sheet.crop((x,y,x+32,y+32))
            assert full.getbbox()==rect
            frames[state,d]=full.crop(rect)
            slots.append(batch.surface(frames[state,d]))
    for corner,d in CORNERS:
        l,t,r,b=rects[d]
        parts.append(box(corner+' cutout deck',(l/32-.5,.5-b/32,0),(r/32-.5,.5-t/32,.035),
                         '#FFFFFF',surface=slots[d],surfaceAxis='XY'))
    model=dict(type='cmu3DModel',id='CMU3DStationCatwalk',label='Joined steel catwalk',status='draft',
        sourcePrototypes=['Catwalk'],referencePrototype='Catwalk',referenceRsi='Structures/catwalk.rsi',
        referenceState='catwalk_preview',parts=parts,cornerSurfaces=slots,
        description='Four alpha-cut deck panels select the exact eight corner states at each edge.')
    for mask in range(256):
        n,s,e,w,ne,se,sw,nw=[bool(mask&bit) for bit in (1,2,4,8,16,32,64,128)]
        states=[e+2*se+4*s,n+2*ne+4*e,w+2*nw+4*n,s+2*sw+4*w]
        expected=compose(frames,states,rects)
        got=Image.new('RGBA',(32,32))
        for p,(_,d) in zip(corner_parts(model,mask),CORNERS):
            got.alpha_composite(Image.open(batch.folder/(p['surface']+'.png')).convert('RGBA'),rects[d][:2])
        assert got.tobytes()==expected.tobytes()
    return model


def main():
    batch=SurfaceBatch('structural_frames','ColonyStructuralFrames','CMU3DStructuralSkin')
    resolver=Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    refs=['Catwalk','RMCStructureLattice','RMCStructureLatticeB','RMCStructureLatticeDouble','RMCStructureLatticeDoubleB',
          'AU14NavalisSupportBeamAqua1Tile','WoodenSupportBeam','CMUInflatableWall','CMUInflatableWallBroken',
          'CMUInflatableDoorBroken','GrilleBroken','RMCGrille','RMCGrilleBroken','Barricade','WoodenSupportWall','WoodenSupportWallBroken',
          *['RMCOverheadLattice'+n for n in ('Horizontal4B','Horizontal5B','Horizontal6B','Vertical1D','Vertical2D','Vertical3D')]]
    models=[]
    for ref in refs:
        if ref in batch.bound:
            continue
        c=component_map(resolver.resolve(ref))
        sprite=c['Sprite']
        rsi=sprite['sprite']
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        batch.credit(rsi,meta)
        if ref=='Catwalk':
            models.append(catwalk(batch,folder,meta))
            continue
        state=sprite.get('state') or sprite['layers'][0]['state']
        assert any(entry['name']==state and entry.get('directions',1)==1 and 'delays' not in entry
                   for entry in meta['states']),(ref,state)
        im=Image.open(folder/(state+'.png')).convert('RGBA')
        w,h=im.size
        assert (w,h)==(meta['size']['x'],meta['size']['y'])
        parts=[]

        def panel(label,lo,hi,art,axis):
            parts.append(box(label,lo,hi,'#FFFFFF',surface=batch.surface(art),surfaceAxis=axis))

        if ref.startswith('RMCStructureLattice'):
            # The C-family reference establishes a 28px square plan and a 20px
            # top projection. A/B have identical alpha and distinct original paint.
            cy=im.getbbox()[1]
            top=im.crop((2,cy,30,cy+20))
            face=im.crop((2,cy+20,30,h))
            high=face.height/(32*(1-(20/28)**2)**.5)
            for l,t,r,b,crop in opaque_rects(top):
                panel(f'top {l}.{t}',((l-14)/32,(10-b)*.875/20,high-.035),
                      ((r-14)/32,(10-t)*.875/20,high),crop,'XY')
            for l,t,r,b,crop in opaque_rects(face):
                a,e=(l-14)/32,(r-14)/32
                z0,z1=high*(1-b/face.height),high*(1-t/face.height)
                for axis in ('XZ','YZ'):
                    for near in (-.4375,.375):
                        low=(a,near,z0) if axis=='XZ' else (near,a,z0)
                        upper=(e,near+.0625,z1) if axis=='XZ' else (near+.0625,e,z1)
                        panel(f'{axis} {near} {l}.{t}',low,upper,crop,axis)
        elif ref.startswith('RMCOverheadLattice'):
            for l,t,r,b,crop in opaque_rects(im):
                panel(f'overhead tray {l}.{t}',(l/32-.5,.5-b/32,2.82),(r/32-.5,.5-t/32,2.94),crop,'XY')
        elif ref=='AU14NavalisSupportBeamAqua1Tile':
            assert sprite['scale']=='0.5, 0.5' and im.size==(64,64)
            for axis in ('XZ','YZ'):
                for near in (-.5,.475):
                    low=(-.5,near,0) if axis=='XZ' else (near,-.475,0)
                    hi=(.5,near+.025,2.8) if axis=='XZ' else (near+.025,.475,2.8)
                    panel(f'{axis} braced face {near}',low,hi,im,axis)
        elif ref=='CMUInflatableWall':
            roof=im.crop((0,0,w,15))
            panel('inflated crown',(-.49,-.49,2.72),(.49,.49,2.8),roof,'XY')
            face=im.crop((0,15,w,h))
            for axis in ('XZ','YZ'):
                for near in (-.49,.47):
                    low=(-.49,near,0) if axis=='XZ' else (near,-.47,0)
                    hi=(.49,near+.02,2.72) if axis=='XZ' else (near+.02,.47,2.72)
                    panel(f'{axis} pressure membrane {near}',low,hi,face,axis)
        elif ref in ('CMUInflatableWallBroken','CMUInflatableDoorBroken'):
            for l,t,r,b,crop in opaque_rects(im):
                panel(f'collapsed membrane {l}.{t}',(l/32-.5,.5-b/32,0),(r/32-.5,.5-t/32,.065),crop,'XY')
        else:
            height=2.4 if ref.startswith('WoodenSupport') or ref=='RMCGrille' else 1.2 if ref=='Barricade' else .4
            bottom=im.getbbox()[3]
            span=im.getbbox()[3]-im.getbbox()[1]
            depth=.1 if ref=='WoodenSupportBeam' else .045
            for l,t,r,b,crop in opaque_rects(im):
                panel(f'frame {l}.{t}',(l/w-.5,-depth,height*(bottom-b)/span),
                      (r/w-.5,depth,height*(bottom-t)/span),crop,'XZ')
        model=dict(type='cmu3DModel',id='CMU3DField'+ref,label=ref,status='draft',sourcePrototypes=[ref],
            referencePrototype=ref,referenceRsi=rsi,referenceState=state,parts=parts,
            useEntityRotation=not sprite.get('noRot',False),
            description='Original source panels preserve the painted openings. Unseen framing and depth are inferred.')
        if ref=='RMCGrille':
            assert sprite['layers'][1]['visible'] is False and sprite['layers'][1]['shader']=='unshaded'
            model.update(sourceSpriteRotates=True,sourceSpriteOffset='0, 0',groundOffset='0, 0',
                spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])})
        if ref=='Barricade':
            assert sprite['noRot'] is True and 'FireVisuals' in c
            model.update(sourceSpriteOffset='0, 0',
                spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])})
        assert 0<len(parts)<=128,(ref,len(parts))
        models.append(model)
    batch.write(models)
    print(len(models),'assemblies;',len(batch.entries),'source crops; 256 catwalk masks verified')


if __name__=='__main__':
    main()

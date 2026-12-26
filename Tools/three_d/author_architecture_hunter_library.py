"""Lower Hunter library bookcases and both paper bins on the narrow table."""
from copy import deepcopy
import json
import numpy as np
from PIL import Image
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def bookcase(empty,frame,batch):
    pixels=np.array(Image.alpha_composite(empty,frame))
    changed=np.any(pixels!=np.array(empty),axis=2)
    y,x=np.indices((32,32))
    parts=[]
    for label,mask,front in [('spines',changed,-.184),('posts',(x<5)|(x>=27),-.24),
                             ('shelves',(y<10)|((y>=17)&(y<20))|(y>=28),-.228),
                             ('back',y<32,.207)]:
        region=pixels.copy()
        region[~mask]=0
        pixels[mask]=0
        for l,t,r,b,crop in opaque_rects(Image.fromarray(region)):
            parts.append(box(label,((l-16)/32,front,(32-b)*.05),((r-16)/32,.24,(32-t)*.05),
                             '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ'))
    return parts


def bin_parts(image,batch):
    pixels=np.array(image)
    y,x=np.indices((32,32))
    parts=[]
    for label,mask,h in [('front',y>=25,.12),('rim',(x<12)|(x>=20)|(y<13)|(y>=24),.12),
                         ('paper',y<32,.109)]:
        region=pixels.copy()
        region[~mask]=0
        pixels[mask]=0
        for l,t,r,b,crop in opaque_rects(Image.fromarray(region)):
            if label=='front':
                lo=((l-16)/40,-.245,(29-b)*.03)
                hi=((r-16)/40,-.225,(29-t)*.03)
            else:
                lo=((l-16)/40,(16-b)/40,0)
                hi=((r-16)/40,(16-t)/40,h)
            parts.append(box(label,lo,hi,'#FFFFFF',surface=batch.surface(crop),
                             surfaceAxis='XZ' if label=='front' else 'XY'))
    return parts


def main():
    rows=json.loads((GENERATED/'architecture-hunter-remaining.json').read_bytes())['placements']
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    refs=sorted(r['prototype'] for r in rows if 'Bookcase' in r['prototype'])
    assert len(refs)==3
    src,={sprites[ref]['sprite'] for ref in refs}
    art=Sources()
    batch=SurfaceBatch('hunter_library','HunterLibrary','CMU3DHunterLibraryArt')
    poses={}
    empty=art.frame(src,'book-0')
    for i in range(5):
        state=f'book-{i}'
        parts=bookcase(empty,art.frame(src,state),batch)
        poses[state]=dict(frames=[dict(parts=parts)],delays=[1])
    base=dict(type='cmu3DModel',id='CMU3DHunterBookcase',status='draft',label='Hunter bookcase',
              sourcePrototypes=refs,referencePrototype=refs[0],referenceRsi=src,referenceState='book-3',
              sourceDirections=1,sourceSpriteOffset='0,0',parts=poses['book-3']['frames'][0]['parts'],
              spriteStates=poses,description='All five stock fill levels. Inferred .48 depth and 1.45 height with inset spines. Two cases rest on raised deck tiles.')
    raised=deepcopy(base)
    raised.update(id=base['id']+'RaisedDeck',sourcePrototypes=[])
    for pose in raised['spriteStates'].values():
        for part in pose['frames'][0]['parts']:
            for key in ('min','max'):
                x,y,z=map(float,part[key].split(','))
                part[key]=f'{x}, {y}, {z+.054:.6f}'
    models=[base,raised]
    batch.credit(src,art.metadata[src])
    for row in rows:
        ref=row['prototype']
        if 'PaperBin' not in ref:
            continue
        s=sprites[ref]
        layer,=s['layers']
        assert layer==dict(state='paper_bin1') and s['overrideDir']=='South'
        src=s['sprite']
        parts=bin_parts(art.frame(src,'paper_bin1'),batch)
        pivot=','.join(str(round(float(v)*32)/32) for v in s['offset'].split(','))
        models.append(dict(type='cmu3DModel',id='CMU3DHunterPaperBin'+ref.split('Offset')[-1],
                           label='Hunter paper bin',status='draft',sourcePrototypes=[ref],referencePrototype=ref,
                           referenceRsi=src,referenceState='paper_bin1',sourceDirections=1,referenceDirection=0,
                           sourcePinnedFacing=True,sourceSpriteOffset=s['offset'],groundOffset=pivot,placement='surface',
                           parts=parts,spriteStates={'paper_bin1':dict(frames=[dict(parts=parts)],delays=[1])},
                           description='Single visible paper layer at saved offset. Inferred .30 width and .12 rim height.'))
        batch.credit(src,art.metadata[src])
    assert len(models)==4
    batch.write(models)


if __name__=='__main__':
    main()

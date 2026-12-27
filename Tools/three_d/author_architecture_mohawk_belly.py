"""Printed underside lines on the lower face of the Mohawk deck."""
from collections import defaultdict
import json

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_ship_hulls import box
import build_models as bm
import scene


def main():
    rows=json.loads((GENERATED/'architecture-mohawk-assemblies.json').read_bytes())['placements']
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    selected=[]
    groups=defaultdict(set)
    for r in rows:
        if not r['sprite'].endswith('/belly.rsi'):
            continue
        s=sprites[r['prototype']]
        assert s['layers']==[{'state':'belly'}] and s['offset']=='8,11.5' and s['color'].upper()=='#FFFFFF96'
        assert r['world']==[-7.5,-11.5,0]
        _,records=scene.read_map(bm.ROOT/r['path'],catalog['mapPrototypeMigrations'])
        neighbors=[dict(uid=u,prototype=v['prototype']) for u,v in records.items() if v['prototype'] and u!=r['uid']]
        selected.append(r|dict(neighbors=neighbors))
        groups[r['sprite']].add(r['prototype'])
    assert len(selected)==4 and len(groups)==3
    (GENERATED/'architecture-mohawk-lower-context.json').write_text(
        json.dumps(dict(placements=selected),indent=2)+'\n',encoding='utf-8')
    art=Sources()
    batch=SurfaceBatch('mohawk_belly','MohawkBelly','CMU3DMohawkBellyArt')
    models=[]
    for src,owners in sorted(groups.items()):
        image=art.frame(src,'belly')
        assert image.size==(544,768)
        parts=[]
        for y in range(0,768,32):
            for x in range(0,544,32):
                tile=image.crop((x,y,x+32,y+32))
                if not tile.getbbox():
                    continue
                l,t,r,b=tile.getbbox()
                patch=tile.crop((l,t,r,b))
                parts.append(box('underside print',((x+l-272)/32,(384-y-b)/32,2.72),
                                 ((x+r-272)/32,(384-y-t)/32,2.75),'#FFFFFF96',
                                 surface=batch.surface(patch),surfaceAxis='XY',singleSided=True))
        assert 120<=len(parts)<=128
        name='CMU3DMohawkBelly'+src.split('/')[-2].title().replace('_','')
        models.append(dict(type='cmu3DModel',id=name,label='Mohawk underside lines',status='draft',
              sourcePrototypes=sorted(owners),referencePrototype=min(owners),referenceRsi=src,
              referenceState='belly',referenceDirection=0,sourceDirections=1,
              groundOffset='8,11.5',rotateGroundOffset=True,useEntityRotation=True,
              referenceTint='#FFFFFF96',bakedSpriteTint='#FFFFFF96',parts=parts,
              description='Translucent stock underside linework. Inferred .03 print depth from the bulkhead head to the deck underside. Empty cells and transparent holes remain open.'))
        batch.credit(src,art.metadata[src])
    batch.write(models)


if __name__=='__main__':
    main()

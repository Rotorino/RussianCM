"""Build the saved, unbound wall flags and overhead panels from their full RSI canvases."""
from collections import Counter
import argparse
import json

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes
from sprite_states import vector2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    variant = parser.add_mutually_exclusive_group()
    variant.add_argument('--roadsigns',action='store_true')
    variant.add_argument('--banner',action='store_true')
    args = parser.parse_args()
    catalog = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    counts = Counter()
    for entry in catalog['maps']:
        counts.update(entry['prototypeCounts'])
    batch = (SurfaceBatch('tse_banner','TSEWallBanner','CMU3DTSEBannerArt') if args.banner else
             SurfaceBatch('road_signs','OverheadRoadSigns','CMU3DRoadSignArt') if args.roadsigns else
             SurfaceBatch('printed_mounts','PrintedWallMounts','CMU3DPrintedMountArt'))
    resolver = Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    art, models = Sources(), []
    for ref in sorted(counts):
        prefixes = ('RMCBannerTSE',) if args.banner else ('RMCOverheadRoadsign',) if args.roadsigns else ('AU14WallFlag','RMCOverheadBillboard')
        if not ref.startswith(prefixes) or ref in batch.bound:
            continue
        owner = component_map(resolver.resolve(ref))
        sprite = owner['Sprite']
        flag = ref.startswith(('AU14WallFlag','RMCBanner'))
        wall = flag or 'Wallmount' in ref
        rsi,state = sprite['sprite'],sprite['state']
        image = art.frame(rsi,state)
        source = next(s for s in art.metadata[rsi]['states'] if s['name']==state)
        assert source.get('directions',1)==1 and 'delays' not in source and not sprite.get('layers')
        offset_x,_ = vector2(sprite.get('offset',(0,0)))
        l,t,r,b = image.getbbox()
        # The common flag rod and casing heights follow the installed printed-prop family.
        top = 2.24 if flag else 2.72 if wall else 2.84
        y = -.551 if flag else -.56 if wall else -.29
        parts = []
        for row in range(t,b,32):
            for col in range(l,r,32):
                right,bottom = min(r,col+32),min(b,row+32)
                patch = image.crop((col,row,right,bottom))
                if patch.getbbox() is None:
                    continue
                x = offset_x + (col-image.width/2)/32
                z = top+(t-row)/32
                parts.append(box('printed cloth' if flag else 'advertisement panel',
                    (x,y,z-patch.height/32),(x+patch.width/32,y+.014 if flag else -.496 if wall else -.24,z),
                    '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XZ'))
        if flag:
            # Place two brackets entirely behind opaque cloth at the top seam.
            opaque = [(x,row) for row in range(t,min(t+4,b)) for x in range(l,r)
                      if image.getpixel((x,row))[3]==255]
            for x,row in (min(opaque),max(opaque)):
                left = offset_x+(x-image.width/2)/32
                z = top+(t-row)/32
                parts.append(box('hidden upper clasp',(left,y+.014,z-1/32),(left+1/32,-.496,z),'#505052'))
        model = dict(type='cmu3DModel',id='CMU3DPrinted'+ref,label=ref,status='draft',
            sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=rsi,referenceState=state,
            sourceDirections=1,useEntityRotation=True,parts=parts,
            description='Original printed artwork and horizontal pivot. The mounted height and thickness are inferred.')
        if wall:
            model['wallMounted'] = True
        models.append(model)
        batch.credit(rsi,art.metadata[rsi])
    batch.write(models)
    print(len(models),'models;',sum(counts[m['referencePrototype']] for m in models),'saved placements')


if __name__=='__main__':
    main()

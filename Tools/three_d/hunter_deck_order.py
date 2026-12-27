"""Replay Hunter deck artwork in saved Clyde draw order and compare visible top surfaces."""
from collections import Counter, defaultdict
from copy import deepcopy
from graphlib import TopologicalSorter
import math
import re

import numpy as np
from PIL import Image, ImageColor
import yaml

import build_models as bm
from inventory import Resolver, component_map, load_prototypes


def compare(rows, resolver, textures, centered_only=False, violations=None, map_paths=None, on_overlap=None,
            canvas=32, source_sizes=None, ordered_refs=()):
    by_ref = {}
    depths = {'FloorTiles': -14, 'FloorObjects': -13, 'HighFloorObjects': -5, 'SmallObjects': 1, 'OverMobs': 7}
    for m in rows:
        if m['type'] != 'cmu3DModel':
            continue
        pixels = np.zeros((canvas,canvas,4), np.uint8)
        levels = np.zeros((canvas,canvas))
        for part in sorted(m['parts'], key=lambda p: bm.vector(p['max'])[2]):
            if part.get('surfaceAxis') != 'XY':
                continue
            lo,hi = bm.vector(part['min']),bm.vector(part['max'])
            x,y = round(canvas/2+lo[0]*32),round(canvas/2-hi[1]*32)
            tex = np.asarray(textures[part['surface']])
            tint = ImageColor.getcolor(part.get('color','#FFFFFF'),'RGBA')
            if tint != (255,255,255,255):
                tex = ((tex.astype(np.uint32)*np.array(tint,dtype=np.uint32)+127)//255).astype(np.uint8)
            h,w = tex.shape[:2]
            if source_sizes:
                # Height-split pelts retain the earlier face through each cutout.
                visible = tex[:,:,3] != 0
                pixels[y:y+h,x:x+w][visible] = tex[visible]
                levels[y:y+h,x:x+w][visible] = hi[2]
            else:
                pixels[y:y+h,x:x+w] = tex
                levels[y:y+h,x:x+w] = hi[2]
        for ref in m['sourcePrototypes']:
            s = component_map(resolver.resolve(ref))['Sprite']
            by_ref[ref] = (m['id'],depths[s['drawdepth']],s.get('renderOrder',0),
                           tuple(map(float,s.get('offset','0,0').split(','))),pixels,levels)
    graph = defaultdict(set)
    counts = Counter()
    witnesses = {}
    if map_paths is None:
        map_paths=(bm.ROOT/'Content.CMU/Resources/Maps/CMU14/Ships/HunterShip').glob('*.yml')
    for path in sorted(map_paths):
        bins = defaultdict(list)
        for group in re.split(rb'(?m)^- proto: ', path.read_bytes())[1:]:
            name,_,body = group.partition(b'\n')
            ref = name.decode().strip().strip('"')
            if ref not in by_ref:
                continue
            model,depth,order,(dx,dy),pix,z = by_ref[ref]
            for record in body.split(b'\n  - uid: ')[1:]:
                uid = int(record.splitlines()[0])
                assert b'type: Sprite' not in record
                xf = record.partition(b'    - type: Transform')[2].split(b'\n    - type:')[0]
                assert b'      rot:' not in xf
                parent = int(re.search(rb'(?m)^      parent: (\d+)',xf)[1])
                x,y = map(float,re.search(rb'(?m)^      pos: ([-.\d]+),([-.\d]+)',xf).groups())
                x,y = x+dx,y+dy
                sort_y = -y + (source_sizes or {}).get(ref,32)/64
                bins[parent,math.floor(x),math.floor(y)].append(((depth,order,sort_y,uid),x,y,ref,pix,z))
        for (parent,ix,iy),items in bins.items():
            for key,x,y,model,pix,z in items:
                reach = math.ceil(canvas/32)
                for nx in range(ix-reach,ix+reach+1):
                    for ny in range(iy-reach,iy+reach+1):
                        for other,xx,yy,upper,rgb,zz in bins.get((parent,nx,ny),[]):
                            if other <= key:
                                continue
                            dx,dy = round((xx-x)*32),round((y-yy)*32)
                            if abs(dx)>=canvas or abs(dy)>=canvas:
                                continue
                            a = np.s_[max(0,dy):min(canvas,canvas+dy),max(0,dx):min(canvas,canvas+dx)]
                            b = np.s_[max(0,-dy):min(canvas,canvas-dy),max(0,-dx):min(canvas,canvas-dx)]
                            cutoff = 1 if model in ordered_refs or upper in ordered_refs else 128
                            mask = (pix[a][:,:,3]>=cutoff)&(rgb[b][:,:,3]>=cutoff)
                            if model not in ordered_refs or upper not in ordered_refs:
                                mask &= np.any(pix[a]!=rgb[b],axis=2)
                            if not mask.any():
                                continue
                            if on_overlap is not None:
                                on_overlap(model, upper, a, b, mask, z[a], zz[b])
                            centered = (x,y)==(xx,yy)
                            if centered_only and not centered:
                                continue
                            counts['co-centered' if centered else 'offset'] += 1
                            if np.any(z[a][mask]>=zz[b][mask]):
                                counts['incorrect centered' if centered else 'incorrect offset'] += 1
                                if violations is not None:
                                    y0,x0 = np.where(mask & (z[a]>=zz[b]))
                                    violations.append((upper,int(min(y0))+b[0].start,int(max(y0))+b[0].start,
                                        float(np.max(z[a][mask]-zz[b][mask]))+.001))
                            graph[upper].add(model)
                            witnesses.setdefault((model,upper),(path.name,x,y,key[-1],other[-1]))
    return graph,counts,witnesses


def order_models(models,resolver,textures,surface,map_paths=None):
    # Same-center sprites have equal screen Y. Their depth, renderOrder and
    # saved UID impose a consistent partial order across all three decks.
    graph,_,_ = compare(models,resolver,textures,True,map_paths=map_paths)
    wider,_,_ = compare(models,resolver,textures,map_paths=map_paths)
    # Include offset intersections when a single prototype can represent their
    # order at every placement. Co-centered constraints take precedence.
    from graphlib import CycleError
    for upper in sorted(wider):
        for lower in sorted(wider[upper]-graph[upper]):
            graph[upper].add(lower)
            try:
                tuple(TopologicalSorter(graph).static_order())
            except CycleError:
                graph[upper].remove(lower)

    by_ref = {ref:m for m in models for ref in m['sourcePrototypes']}
    lifts,maxima = {},{}
    for ref in TopologicalSorter(graph).static_order():
        top = [bm.vector(p['max'])[2] for p in by_ref[ref]['parts'] if p.get('surfaceAxis')=='XY']
        needed = max((maxima[parent]+.001 for parent in graph[ref]), default=0)
        lifts[ref] = round(max(0,needed-min(top)),6)
        maxima[ref] = max(top)+lifts[ref]
    result = []
    for model in models:
        groups = defaultdict(list)
        for ref in model['sourcePrototypes']:
            groups[lifts.get(ref,0)].append(ref)
        for lift,refs in groups.items():
            m = deepcopy(model)
            if refs[0] != model['referencePrototype']:
                assert model['id'].endswith(model['referencePrototype'])
                m['id'] = model['id'].removesuffix(model['referencePrototype'])+refs[0]
            m.update(sourcePrototypes=refs,referencePrototype=refs[0])
            if lift:
                for p in m['parts']:
                    for key in ('min','max'):
                        x,y,z = bm.vector(p[key])
                        p[key] = f'{x:g}, {y:g}, {z+lift:.6f}'
            result.append(m)
    # A translated trim straddles the seam between two neighbours. Its north
    # section sorts above one neighbour while the south section sorts below the
    # next. Split only the intersecting rows and keep their original pixels.
    residual = []
    compare(result,resolver,textures,violations=residual,map_paths=map_paths)
    bands = defaultdict(lambda:np.zeros(32))
    for ref,first,last,rise in residual:
        bands[ref][first:last+1] = np.maximum(bands[ref][first:last+1],rise)
    for m in result:
        if not (set(m['sourcePrototypes']) & bands.keys()):
            continue
        assert len(m['sourcePrototypes']) == 1
        levels = bands[m['referencePrototype']]
        parts = []
        for part in m['parts']:
            assert part['surfaceAxis']=='XY'
            left,near,bottom = bm.vector(part['min'])
            right,far,top = bm.vector(part['max'])
            texture = textures[part['surface']]
            y = round(16-far*32)
            start = 0
            while start < texture.height:
                end = start+1
                while end < texture.height and levels[y+end]==levels[y+start]:
                    end += 1
                crop = texture.crop((0,start,texture.width,end))
                art = surface(crop)
                textures[art] = crop
                lift = levels[y+start]
                parts.append({**part,'label':f"{part['label']} row {y+start}",'surface':art,
                    'min':f'{left:g}, {far-end/32:g}, {bottom+lift:.6f}',
                    'max':f'{right:g}, {far-start/32:g}, {top+lift:.6f}'})
                start = end
        m['parts'] = parts
    return result


if __name__ == '__main__':
    rows = yaml.load((bm.WORLD_SOURCE/'colony_architecture_hunter_deck.yml').read_bytes(),Loader=yaml.CSafeLoader)
    textures = {r['id']: Image.open(bm.resource_file(r['texture'])).convert('RGBA') for r in rows if r['type']=='cmu3DSurface'}
    graph,counts,witnesses = compare(rows,Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity']),textures,True)
    print(counts)
    for (a,b),example in witnesses.items():
        if (b,a) in witnesses:
            print('Reversed pair:',example,witnesses[b,a])
            break
    print('Ordered overlapping models:',len(list(TopologicalSorter(graph).static_order())))

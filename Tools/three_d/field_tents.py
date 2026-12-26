"""Assemble only unchanged, deployed field tents. Gameplay owns all camouflage choices."""
from functools import lru_cache

from author_map_fieldtents import ART, OWNER, ROOT, STYLES, layer_name

COUNTS = dict(BigRoof=18,ExtensionRoof=13,StandardRoof=9,BigCanvas=7,StandardCanvas=6,
              JoinedStandardCanvas=6,ExtensionCanvas=3,StandardFrame=1,BigFrame=1,
              CmdStandardCanvas=1,MedStandardCanvas=1,MedStandardRoof=1,JoinedStandardFrame=1,
              ExtensionFrame=1,ReqExtensionRoof=1)


@lru_cache(maxsize=2048)
def modulate(base,tint):
    def linear(x):
        return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
    def byte(a,b):
        v=linear(a/255)*linear(b/255)
        return round(255*(12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055))
    return '#'+''.join(f'{byte(a,b):02X}' for a,b in zip(bytes.fromhex(base[1:]),bytes.fromhex(tint[1:])))


def assemble_tents(instances,library,variants,records,defaults,camouflage):
    for item in instances:
        model=item.get('modelId') or ''
        if not model.startswith(ROOT):
            continue
        style=model[len(ROOT):]
        states=STYLES.get(style)
        record=records[item['id']]
        owner=defaults.get(item['prototype'],{})
        sprite=owner.get('Sprite',{})
        layers=sprite.get('layers',[])
        tint=owner.get('ItemCamouflage',{}).get('colors',{}).get(camouflage)
        if (not states or item['prototype']!=OWNER+style or item.get('matchKind')!='exact' or
                record.get('missingComponents') or set(record['components'])-{'Transform'} or not tint or
                sprite.get('sprite')!=ART or sprite.get('offset')!='1,0' or
                tuple(l.get('state') for l in layers)!=states or
                any(set(l)-{'map','state'} for l in layers)):
            item.update(modelId=None,modelStatus=None,matchKind='unmapped',baseModelId=model,
                        unsupportedState='Tent requires its original canvas, frame, roof and planet camouflage')
            continue
        key=model+':'+tint
        if key not in variants:
            parts=list(library[model]['parts'])
            for layer in layers:
                tag=layer_name(layer['state'],style.startswith('Extended'))
                dyed=any(k.startswith('enum.ItemCamouflageLayers.') for k in layer.get('map',[]))
                for i in range(COUNTS[tag[len(ROOT):]]):
                    section=library.get(tag+'Part'+str(i))
                    if not section or section['referenceState']!=layer['state']:
                        break
                    for p in section['parts']:
                        parts.append({**p,'color':modulate(p['color'],tint)} if dyed else p)
                else:
                    continue
                break
            else:
                variants[key]=parts
        if key not in variants:
            item.update(modelId=None,modelStatus=None,matchKind='unmapped',baseModelId=model,
                        unsupportedState='Incomplete field tent geometry')
            continue
        item.update(geometryKey=key,tentCamouflage=camouflage)


def clear_ladders(instances,records):
    tents=[e for e in instances if e.get('modelId')==ROOT+'Standard' and e.get('geometryKey')]
    if not tents:
        return
    def parent(e):
        return records[e['id']]['components']['Transform'].get('parent')
    for item in instances:
        if item.get('modelId')!='CMU3DRMCBedBunkGreen' or item.get('matchKind')!='exact' or abs(item['yaw'])>.0001:
            continue
        for tent in tents:
            if parent(tent)!=parent(item):
                continue
            x,y,z=(a-b for a,b in zip(item['position'],tent['position']))
            if not z and abs(x)<.001 and (abs(y)<.001 or abs(y+1)<.001):
                shift=list(item.get('renderOffset',(0,0,0)))
                shift[0]-=.004
                item['renderOffset']=shift
                break

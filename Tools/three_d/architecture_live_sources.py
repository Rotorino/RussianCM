"""Report source-owned architecture appearances, including absent door animation states."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from PIL import Image

import build_models as bm
from inventory import Resolver, component_map, load_prototypes, load_yaml


def rsi_states(rsi):
    folder = bm.resource_file(rsi)
    meta = json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
    return {s['name']:s for s in meta['states']}


def main(inventory,output):
    records = json.loads(inventory.read_bytes())
    resolver = Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    details = {}
    for row in records['entities']:
        if row['model'] or row['family']=='stairs':
            continue
        uid = row['resolvedPrototype']
        c = component_map(resolver.resolve(uid))
        s = c['Sprite']
        rsi = s['sprite']
        states = rsi_states(rsi)
        info = dict(family=row['family'],placements=row['placements'],rsi=rsi)
        layers = s.get('layers',[])
        if row['family']=='doors':
            d = c['Door']
            roles = {k:d.get(k+'SpriteState',k) for k in ('closed','open','opening','closing')}
            info.update(sourceStates=roles,
                sourceFrames={k:len(states[v].get('delays',[[1]])[0]) if v in states else 0 for k,v in roles.items()},
                missingSourceStates=[v for v in roles.values() if v not in states],layers=layers,
                poweredLayerOwner='Airlock' in c or 'Firelock' in c)
            if len(layers)==1:
                assert len(states[roles['closed']]['delays'][0])>1
                info['nativeReason']='Stable closed pose animates; the door export contract accepts one stable frame.'
            else:
                info['nativeReason']='Independent door appearance layers can become visible during play.'
        elif row['family']=='windows':
            assert layers[0]['color']!='#FFFFFF' and c['IconSmooth']['mode']=='CardinalFlags'
            info.update(nativeReason='Cardinal smoothing changes a tinted sprite layer.',layer=layers[0],
                missingMasks=[i for i in range(16) if c['IconSmooth']['base']+str(i) not in states])
        elif 'MohawkRampSegment' in c or 'MohawkLowerLadder' in c or 'MohawkHatch' in c:
            rule = c['GenericVisualizer']['visuals']
            assert layers and 'enum.MohawkVisuals.Layer' in layers[0]['map']
            assert layers[0]['state'] in states
            if 'MohawkHatch' in c:
                roles = rule['enum.MohawkVisuals.HatchState']['enum.MohawkVisuals.Layer']
                info.update(nativeReason='The ship controller sets the open, closed and transitional hatch pose.',
                    missingSourceStates=[pose['state'] for pose in roles.values() if pose['state'] not in states])
            else:
                info.update(nativeReason='Ship deployment controls layer visibility and enables the deployed ramp height curve.',
                            ramp=c.get('MohawkRampSegment'))
                assert layers[0]['visible'] is False
            info.update(layers=layers,visualizer=rule)
        elif uid=='WoodenSupport':
            assert not layers and not s.get('state') and not s.get('texture') and not row['spriteOverrides']
            info['nativeReason']='The source gives an RSI without a state, layer or texture. Adding the similarly named support frame would introduce visible artwork.'
        elif 'DropshipPointVisuals' in c:
            assert any('enum.DropshipPointVisualsLayers.AttachedUtility' in layer.get('map',[]) for layer in layers)
            info.update(nativeReason='The installed utility selects an independent layer RSI and a grid-relative facing.',layers=layers)
        elif 'DropshipWeaponPoint' in c:
            assert layers[1]['map']==['enum.DropshipWeaponPointLayers.Layer']
            info.update(nativeReason='Attachment visualizer owns the second layer and its grid-relative RSI direction.',
                        layers=layers)
        elif row['family']=='structural grilles':
            assert 'Electrified' in c and 'IconSmooth' in c
            sparks=[l for l in layers if l.get('shader')=='unshaded']
            assert len(sparks)==1 and sparks[0]['visible'] is False
            info.update(nativeReason='Neighbor smoothing selects the grille and its electrification owner can add an independent unshaded spark.',
                        smoothing=c['IconSmooth'],layers=layers)
        elif 'IconSmooth' in c:
            base = c['IconSmooth']['base']
            delays = []
            for i in range(8):
                name = base+str(i)
                desc = states[name]
                timing=desc.get('delays',[[1]]*4)
                assert desc['directions']==4
                image = Image.open(bm.resource_file(rsi)/(name+'.png')).convert('RGBA')
                framesize = json.loads((bm.resource_file(rsi)/'meta.json').read_text(encoding='utf-8-sig'))['size']
                w,h = framesize['x'],framesize['y']
                cols = image.width//w
                offset=0
                for seq in timing:
                    frames = [image.crop((j%cols*w,j//cols*h,(j%cols+1)*w,(j//cols+1)*h)).tobytes()
                              for j in range(offset,offset+len(seq))]
                    delays.append((seq,len(set(frames))))
                    offset+=len(seq)
            assert any(distinct>1 for _,distinct in delays)
            info.update(nativeReason='Four neighbor-dependent wall corner layers animate; native static corners cannot select the live frames.',
                        cornerTiming=delays)
        else:
            raise ValueError(f'Unclassified unresolved architecture {uid}')
        details[row['prototype']] = info

    lights = {}
    for path in (bm.ROOT/'Content.CMU/Resources/Maps/CMU14/Ships/HunterShip').glob('*.yml'):
        for group in re.split(rb'(?m)^- proto: ',path.read_bytes())[1:]:
            raw,_,body = group.partition(b'\n')
            uid = raw.decode().strip().strip('"')
            if not uid.startswith('CMUHunterShip'):
                continue
            c = component_map(resolver.resolve(uid))
            s = c.get('Sprite',{})
            if 'PointLight' not in c:
                continue
            rsi = s.get('sprite','')
            if rsi.endswith('/32x32-hunter_effects.rsi'):
                assert s['layers'][0]['shader']=='unshaded'
                role='unshaded runes'
            elif rsi.endswith('/floors/floors.rsi'):
                role='animated light floor'
            elif uid.startswith('CMUHunterShipRedGlowFloorLight'):
                assert 'Marker' in c
                role='light-only marker'
            else:
                continue
            entry = lights.setdefault(uid,dict(role=role,rsi=rsi,placements=0,
                layers=s.get('layers',[]),sourceLight=c['PointLight'],savedLightOverrides=[]))
            if s.get('layers'):
                state = s['layers'][0]['state']
                entry['state'] = rsi_states(rsi)[state]
            entities = load_yaml(body.decode())['entities']
            entry['placements'] += len(entities)
            for entity in entities:
                for comp in entity.get('components',[]):
                    if comp['type'] in ('Sprite','PointLight'):
                        entry['savedLightOverrides'].append([path.name,entity['uid'],comp])
    totals=Counter()
    for v in lights.values():
        totals[v['role']] += v['placements']
    report=dict(maps=records['maps'],architecture=details,hunterLightOwners=lights,lightPlacements=totals)
    output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('Native source owners:',len(details),'architecture prototypes;',dict(totals))
    for family in sorted({v['family'] for v in details.values()}):
        entries=[v for v in details.values() if v['family']==family]
        print(family,len(entries),sum(v['placements'] for v in entries))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inventory',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    main(args.inventory,args.output)

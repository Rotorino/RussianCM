"""Rank saved CMU physical props using distinct files and current exact bindings.

The broad queue retains ambiguous entries for further triage. Source-path
routing is a work allocation hint, never proof of visual acceptance.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

import build_models as bm
from area_power_states import PROTOTYPES as AREA_CONTROLLERS
from coverage import read_models

GENERATED = bm.ROOT / 'Tools/three_d/generated'
WORLD_PATH = re.compile(r'/(?:walls?|windows?|doors?|shutters?|platforms?|stairs?|terrain|flora|tiles|carpets?)(?:/|[._])', re.I)
WORLD_NAME = re.compile(r'^(?:CMU?|AU14|RMC|RCM|RUMC)?(?:Wall|Window|Airlock|Door|Platform|Stair|Ladder|Flora|Grass|Bush|Tree|Rock|Floor|Tile|Water|Catwalk|Fence|Barricade|Shutter)')
OWNER_COMPONENTS = {'MobState','Action','Marker','Area','VendorMarker','RandomSpawner','ConditionalSpawner'}


def route(row):
    uid = row['id']
    c = set(row.get('components', []))
    if row['classification'] == 'unresolved':
        return 'unresolved source'
    if c & OWNER_COMPONENTS or row['classification'] in ('helper','no_sprite'):
        return 'native owner or helper'
    if 'Item' in c:
        return 'placed items and equipment'
    source = row.get('source','').lower()
    if not WORLD_PATH.search(source) and any(folder in source for folder in ('/machines/', '/furniture/', '/storage/')):
        return 'fixtures and structures'
    if WORLD_NAME.match(uid) or WORLD_PATH.search(source):
        return 'architecture or terrain review'
    if any(word in row.get('source','').lower() for word in ('/machines','/structures','/furniture','/storage')):
        return 'fixtures and structures'
    return 'manual assignment'


def presentation_evidence(row):
    components = set(row.get('components', ()))
    layers = (row.get('sprite') or {}).get('layers') or []
    keys = {key for layer in layers for key in layer.get('map', [])}
    if 'Marker' in components and row.get('sprite'):
        return dict(status='native marker display', owner='Content.Client.Markers.MarkerSystem',
                    reason='Marker startup and marker-visibility changes set the whole sprite visible only in marker view.')
    if (row['id'] in ('GasPassiveVent','CMUPassiveVent','GasVentPump') and
            {'SubFloorHide','PipeColorVisuals','AtmosPipeLayers'} <= components and
            {'enum.SubfloorLayers.FirstLayer','enum.PipeVisualLayers.Pipe'} <= keys):
        return dict(status='floor grille and primary pipe modeled',
                    owner='SubFloorHideSystem and PipeColorVisualizerSystem',
                    reason='The intake remains visible. Uncovered floors reveal the independently painted connector.')
    if (row['id'] in ('CMVentScrubber','CMVentScrubberAlt1','CMVentScrubberAlt2','CMVentPump','CMVentPumpAlt1','CMVentPumpAlt2') and
            {'SubFloorHide','GenericVisualizer'} <= components and components & {'GasVentScrubber','GasVentPump'} and
            {'enabled','enum.SubfloorLayers.FirstLayer','enum.PipeVisualLayers.Pipe'} <= keys):
        return dict(status='intake and exposed pipe modeled',
                    owner='SubFloorHideSystem and the pump or scrubber visualizer',
                    reason='The mapped FirstLayer stays visible over intact floors. Exposing the subfloor also reveals the pipe. Power, pumping direction and welding select the housing artwork.')
    if ('SurveillanceCameraVisuals' in components and
            (row.get('sprite') or {}).get('sprite') == '_RMC14/Structures/Wallmounts/camera.rsi' and
            'enum.SurveillanceCameraVisualsKey.Layer' in keys and row['id'] == 'RMCSurveillanceCameraAlmayer'):
        return dict(status='sweep and viewer camera poses modeled', owner='SurveillanceCameraVisuals',
                    reason='Current camera and camera1 layers select their four- and eight-direction model families.')
    if ('DropshipPointVisuals' in components and 'DropshipUtilityPoint' in components and
            {'enum.DropshipPointVisualsLayers.AttachedUtility','enum.DropshipPointVisualsLayers.AttachmentBase'} <= keys):
        if row['id'] == 'RMCUtilityAttachmentPoint':
            return dict(status='empty mount modeled', owner='DropshipPointVisualizerSystem',
                        reason='Proven empty bases use their model. Installed or unknown equipment uses the live sprite.')
        return dict(status='native equipment display', owner='DropshipPointVisualizerSystem',
                    reason='The selected equipment replaces its mount with an installed RSI, state and ship-relative direction.')
    if ('RMCApc' in components and 'GenericVisualizer' in components and
            {'enum.RMCApcSpriteLayers.ChargeState','enum.RMCApcSpriteLayers.InterfaceLock','base'} <= keys):
        if row['id'] in AREA_CONTROLLERS:
            return dict(status='charge display and service poses modeled',owner='GenericVisualizer',
                        reason='Audited visible layers select the directional controller. Unknown combinations use the sprite.')
        return dict(status='awaiting multilayer model support', owner='GenericVisualizer',
                    reason='The APC changes its cover, battery, wires, charge display and lock layers independently.')
    return None


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path,default=GENERATED/'inventory.json')
    parser.add_argument('--output',type=Path,default=GENERATED/'map-fixture-queue.json')
    args=parser.parse_args()
    inventory=json.loads(args.inventory.read_bytes())
    unique={m['path']:m['prototypeCounts'] for m in inventory['maps']}
    placements=Counter()
    for counts in unique.values():
        placements.update(counts)
    models=read_models(bm.WORLD_SOURCE)
    bindings=defaultdict(list)
    for model in models:
        for ref in model['sourcePrototypes']:
            bindings[ref].append(model['id'])
    overlaps={ref:ids for ref,ids in bindings.items() if len(ids)>1}
    records=[]
    for row in inventory['prototypes']:
        uid=row['id']
        records.append(dict(id=uid,route=route(row),placements=placements[uid],
                            model=bindings[uid][0] if len(bindings[uid])==1 else None,
                            classification=row['classification'],presentationEvidence=presentation_evidence(row),
                            source=row.get('source'),sprite=(row.get('sprite') or {}).get('sprite'),
                            sourceIssues=row.get('issues',[])))
    records.sort(key=lambda r:(-r['placements'],r['id']))
    summary=defaultdict(Counter)
    for row in records:
        section=summary[row['route']]
        key='ambiguous' if row['id'] in overlaps else 'bound' if row['model'] else 'unbound'
        section[key+'Types']+=1
        section[key+'Placements']+=row['placements']
    args.output.parent.mkdir(exist_ok=True,parents=True)
    args.output.write_text(json.dumps(dict(mapFiles=len(unique),summary=summary,overlaps=overlaps,records=records),indent=2)+'\n',encoding='utf8')
    print(len(unique),'distinct map files')
    for group,counts in sorted(summary.items()):
        print(group,dict(counts))


if __name__=='__main__':
    main()

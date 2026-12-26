"""Count exact architectural bindings and remaining saved entities across every CMU map."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from coverage import read_models
from disposal_pipe_states import SOURCES as DISPOSAL_SOURCES
from inventory import Resolver, ResolutionError, component_map, load_prototypes, load_yaml

ROOT = Path(__file__).resolve().parents[2]
WORLD = ROOT / 'Content.CMU/Resources/ThreeD/Prototypes/World'


def family(proto, parents, components, source, name=None):
    lineage = {proto, *parents}
    if 'Marker' in components or 'Sprite' not in components or 'Item' in components:
        return None
    if 'Door' in components:
        return 'doors'
    if proto == 'RMCOrbitalCannonChair' or proto.startswith(('CMUHunterShipPlacedCMChairComfyComfychair',
            'CMUHunterShipPlacedCMChairNonFoldChair', 'CMUHunterShipPlacedCMChairNonFoldBoneThrone')):
        return 'fixed chairs'
    if proto.startswith('CMUHunterShipPlacedCMUYautjaStructureN32x32HunterPropsPredTrophyVendor'):
        return 'fixed display racks'
    if 'CMUMohawkControl' in lineage and any(layer.get('state') in ('ramp_control','doorctrl')
            for layer in components['Sprite'].get('layers', [])):
        return 'fixed ramp and hatch controls'
    if proto in {f'RMCCouch{section}{color}' for section in ('Mid','EndLower','EndUpper') for color in ('Red','Black')}:
        return 'sectional couches'
    if proto in ('RMCTablePrisonBrown','TableCounterMetal','Table','TableCarpet','TableWood',
                 'TableFancyBlack','TableFancyPink','TableFancyWhite','TableCounterWood','TableGlass'):
        return 'fixed work surfaces'
    if 'CMUZLevelLadder' in components or 'Ladder' in components:
        return 'traversal ladders and hatches'
    if 'AU14WallFlagBase' in lineage or proto.startswith(('RMCBanner','RMCOverheadBillboard','RMCOverheadRoadsign')):
        return 'wall flags and overhead panels'
    if 'RMCOverheadCraneTracks' in lineage:
        return 'overhead crane rails'
    if proto in DISPOSAL_SOURCES:
        return 'disposal pipes'
    if 'Rails' in lineage:
        return 'railway tracks'
    if proto == 'RMCEngineerShipLight' or proto.startswith('CMUHunterShipPlacedObjStructurePropBrazier'):
        return 'fixed lighting'
    if proto.startswith('CMUHunterShipPlacedObjStructurePropInvulnCatwalkSupportSupportLattice'):
        return 'building assemblies'
    if proto.startswith('CMUHunterShipPlacedCMUYautjaStructureN32x32HunterPropsHunterFeed'):
        return 'structural walls'
    if proto.startswith('CMUHunterShipPlacedCMUYautjaStructureYautjaMachinesBodyScannerClosed'):
        return 'fixed scanner assemblies'
    if proto.startswith('CMUHunterShipPlaced') and components['Sprite'].get('sprite') == 'CMU14/HunterShip/obj/structures/tables.rsi':
        return 'fixed work surfaces'
    if 'RMCBaseFoamedMetal' in lineage:
        return 'structural walls'
    if ('CMUBaseOspreyWall' in lineage or proto in ('CMUOspreyWingPort','CMUOspreyWingStarboard','CMUOspreyTail') or
        lineage.intersection({'RMCElectronicSystemAttachPoint'}) and 'Wall' in proto):
        return 'structural walls'
    if 'BaseWoodenSupport' in lineage:
        return 'building assemblies'
    if lineage.intersection({'CMUMohawkRampSupport','CMUMohawkHatch','CMUMohawkLowerLadder'}):
        return 'building assemblies'
    if 'PlastitaniumWindowSquareBase' in lineage:
        return 'windows'
    if 'CMUMohawkDecoration' in lineage:
        layers = components['Sprite'].get('layers',[])
        if len(layers)==1 and '/misc.rsi' in components['Sprite'].get('sprite','') and layers[0].get('state') in ('platform','platform_decal'):
            return 'platforms'
        if name in ('outer hull plating','dropship hull plating','raised walkway','walkway panel','landing gear hatch','boarding ramp edging'):
            return 'building assemblies'
    if 'RequisitionsRailing' in components or 'BaseRailing' in lineage or 'RMCBarricadeHandrail' in lineage:
        return 'railings'
    if 'CMBarricadeBase' in lineage or proto=='Barricade':
        return 'barricades'
    if lineage.intersection({'RMCGrille','Grille','RMCGrilleBroken','GrilleBroken'}):
        return 'structural grilles'
    if lineage.intersection({'CMUInflatableWall','CMUInflatableWallBroken'}):
        return 'structural walls'
    if lineage.intersection({'RMCOverheadLattice','RMCStructureLattice','RMCStructureLatticeDouble',
                             'AU14NavalisSupportBeam','WoodenSupportBeam','CMUMohawkRampBulkhead'}):
        return 'building assemblies'
    if proto.startswith('CMUHunterShip'):
        if proto.startswith('CMUHunterShipObjStructureStairs'):
            return 'stairs'
        sprite = components['Sprite'].get('sprite', '')
        if sprite == 'CMU14/HunterShip/obj/structures/props/platforms.rsi':
            return 'platforms'
        if sprite == 'CMU14/HunterShip/turf/shuttle.rsi' and 'ShuttleEngine' in proto:
            return 'building assemblies'
        if sprite == 'CMU14/Yautja/Structures/hunter_floors.rsi':
            return 'deck overlays'
        if sprite == 'CMU14/HunterShip/effects/32x32-hunter_effects.rsi' and 'PointLight' not in components:
            return 'deck overlays'
    if lineage.intersection({'CMCatwalk','Catwalk'}):
        return 'catwalks and grates'
    if components['Sprite'].get('sprite')=='CMU14/Yautja/Structures/hunter_floors.rsi':
        return 'deck overlays'
    if lineage.intersection({'BaseWindowStructure', 'BaseWindowStructureDirectional',
                             'CMBaseWindowIndestructible', 'RMCBaseWindowFrame'}):
        return 'windows'
    if 'Physics' in components and any('Fence' in name for name in lineage):
        return 'fences'
    if lineage.intersection({'BaseStructureWall', 'RMCBaseWallInvincibleNoIcon'}):
        terrain = re.compile(r'Rock|Ice|Jungle|Mineable|Cave|Cliff|Snow|Fog|Invisible|PreserveRock')
        return None if any(terrain.search(p) for p in lineage) else 'structural walls'
    if 'CMPlatformBase' in lineage or '/Platforms/' in source:
        return 'platforms'
    if (lineage.intersection({'Stairs', 'RMCStairs', 'CMUMultiZStairs'}) or
            any('Stair' in p for p in lineage) and 'Fixtures' in components and 'Semiotic' not in proto):
        return 'stairs'
    if any('Girder' in p for p in lineage) or lineage.intersection({'RMCContainerBase', 'AU14ContainerBase'}):
        return 'building assemblies'
    if lineage.intersection({'RMCPrefabBase','RMCPrefabBaseTop','RMCPrefab32BaseTop'}):
        return 'building assemblies'
    if any(segment in source.lower() for segment in ('/buildings/', '/structures/containers.yml', '/structures/misc/containers.yml')):
        return 'building assemblies'
    return None


def main(output):
    counts, outside, overrides = Counter(), Counter(), Counter()
    paths = sorted((ROOT / 'Content.CMU/Resources/Maps').rglob('*.yml'))
    for path in paths:
        for group in re.split(rb'(?m)^- proto:[ \t]*', path.read_bytes())[1:]:
            raw, _, entities = group.partition(b'\n')
            key = raw.strip().decode().strip('"\'')
            count = len(re.findall(rb'(?m)^  - uid:', entities))
            counts[key] += count
            if 'garrison' not in path.as_posix().lower():
                outside[key] += count
            overrides[key] += len(re.findall(rb'(?m)^    - type: Sprite\s*$', entities))
    kinds, _, _ = load_prototypes(ROOT, include_art=False)
    resolver = Resolver(kinds['entity'])
    bindings, owners, ids = {}, {}, set()
    for path in sorted(WORLD.rglob('*.yml')):
        for model in read_models(path):
            if model['id'] in ids:
                raise ValueError(f'Duplicate model ID: {model["id"]}')
            ids.add(model['id'])
            for ref in model['sourcePrototypes']:
                if ref in bindings:
                    raise ValueError(f'Duplicate exact binding for {ref}')
                bindings[ref] = model['id']
                owners[ref] = path.stem
    rows = []
    unresolved = {}
    migrations = load_yaml((ROOT / 'Resources/migration.yml').read_text(encoding='utf-8-sig'))
    for key, count in counts.most_common():
        if not key:
            continue
        resolved_key = migrations.get(key, key)
        if not resolved_key:
            continue
        try:
            entity = resolver.resolve(resolved_key)
        except ResolutionError as error:
            if re.search('Wall|Window|Fence|Door|Platform|Stair|Girder|Building|Container', key):
                unresolved[key] = str(error)
            continue
        components = component_map(entity)
        group = family(resolved_key, entity['_ancestors'], components, entity['_source'],entity.get('name'))
        if group is None:
            continue
        row=dict(prototype=key, resolvedPrototype=resolved_key, family=group, placements=count,
                         outsideGarrison=outside[key], spriteOverrides=overrides[key],
                         model=bindings.get(resolved_key), batch=owners.get(resolved_key), source=entity['_source'])
        if not row['model']:
            sprite=components['Sprite']
            row.update(sourceRsi=sprite.get('sprite'),sourceState=sprite.get('state'),sourceLayers=sprite.get('layers',[]),
                       smoothing=components.get('IconSmooth'),sourceOffset=sprite.get('offset'))
        rows.append(row)
    summary = defaultdict(Counter)
    for row in rows:
        c = summary[row['family']]
        c['placements'] += row['placements']
        c['prototypes'] += 1
        if row['model']:
            c['exactPlacements'] += row['placements']
            c['exactPrototypes'] += 1
    batches=defaultdict(Counter)
    for row in rows:
        if row['batch'] and row['batch'].startswith('colony_architecture_'):
            totals=batches[row['batch']]
            totals['prototypes']+=1
            for field in ('placements','outsideGarrison','spriteOverrides'):
                totals[field]+=row[field]
    report = dict(maps=len(paths), families=dict(summary), batches=dict(batches),
                  unresolvedArchitectureCandidates=unresolved, entities=rows)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    for group, c in sorted(summary.items()):
        print(f'{group}: {c["exactPlacements"]}/{c["placements"]} placements, '
              f'{c["exactPrototypes"]}/{c["prototypes"]} prototypes')
        print('  Remaining:', [(r['prototype'], r['placements']) for r in rows if r['family']==group and not r['model']][:5])
    print('Unresolved candidates:', unresolved)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    main(parser.parse_args().output)

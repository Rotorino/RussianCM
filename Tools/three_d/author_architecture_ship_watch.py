"""Side-facing monitor banks and the saved supply drop workstations."""
from copy import deepcopy

import yaml
import build_models as bm
from author_architecture_ship_computers import compact

DIRECTIONS=('South','North','East','West')


def main():
    library={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'garrison_console_variants.yml') for m in group}
    models=[]
    for source,prefix,refs in [('WeYaOverwatchTerminal','CMU3DShipWatch',['RMCOverwatchConsole','RMCOverwatchConsoleRotating']),
                               ('CameraTerminal','CMU3DShipSupply',['RMCSupplyDropConsole'])]:
        for direction in DIRECTIONS:
            m=deepcopy(library['CMU3D'+source+direction])
            m.update(id=prefix+direction,sourcePrototypes=refs if direction=='South' else [],
                     referencePrototype=refs[0],directionalModels=[prefix+d for d in DIRECTIONS])
            if prefix.endswith('Watch') and direction in ('East','West'):
                # Both stock side images put the keys on the opposite side of the sprite direction.
                compact(m,.46)
                m['yawOffset']=180
                for pose in m['spriteStates'].values():
                    for frame in pose['frames']:
                        for p in frame['parts']:
                            for key in ('min','max'):
                                x,y,z=map(float,p[key].split(','))
                                p[key]=f'{x:.8f}, {y*.72-.08:.8f}, {z:.8f}'
                m['description']='The stock E/W key edges face the working aisle. The casing occupies the inward .08-tile offset from its saved desk-edge pivot. The .46 display scale, .72 depth factor and skids are inferred from existing neighboring monitors.'
            if prefix.endswith('Supply'):
                mounted=deepcopy(m)
                mounted.update(id=m['id']+'Wall',sourcePrototypes=[],placement='floor',
                               directionalModels=[name+'Wall' for name in m['directionalModels']],
                               description='The registered rear cover meets the structural panel at the saved .3-tile offset. Mount height .862 is inferred from other supply work surfaces.')
                for pose in mounted['spriteStates'].values():
                    for frame in pose['frames']:
                        for p in frame['parts']:
                            for key in ('min','max'):
                                x,y,z=map(float,p[key].split(','))
                                p[key]=f'{x}, {y-.472:.7f}, {z+.862:.7f}'
                mounted['parts']=mounted['spriteStates']['security_cam']['frames'][0]['parts']
                models.append(mounted)
            models.append(m)
    (bm.WORLD_SOURCE/'colony_architecture_ship_watch.yml').write_text(
        yaml.safe_dump(models,sort_keys=False,width=110),encoding='utf-8')


if __name__=='__main__':
    main()

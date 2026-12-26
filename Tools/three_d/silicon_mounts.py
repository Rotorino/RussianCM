"""Fit the animated print to the visible side of its actual backing wall."""
from math import cos,sin
from author_map_silicons import ART, ID, OWNER
from sprite_states import vector2
from layout import vector

BACKS={'CMWallSolarisReinforced':('CMU3DSolarisReinforcedStructuralWall',.478),
       'RMCWallStrataReinforced':('CMU3DStrataReinforcedStructuralWall',.478),
       'RMCWallHybrisaReinforced':('CMU3DHybrisaRibbedWall',.580)}


def frame_parts(lib,frame):
    return lib[ID]['parts']+[p for suffix in ('Left','Right')
        for p in lib[ID+suffix]['spriteStates']['silicon']['frames'][frame]['parts']]


def assemble(instances,library,variants,records,defaults,transforms):
    posters=[e for e in instances if e.get('modelId')==ID]
    if not posters:
        return
    walls={}
    for e in instances:
        spec=BACKS.get(e.get('prototype'))
        if not spec or e.get('modelId')!=spec[0]:
            continue
        data=records[e['id']]['components']
        if data.get('Sprite',{}).get('visible') is False or data['Transform'].get('anchored') is False:
            continue
        x,y=vector(data['Transform'].get('pos','0,0'))
        walls[data['Transform'].get('parent'),round(x,4),round(y,4)]=spec[1]
    for e in posters:
        data=records[e['id']]['components']
        sprite=data.get('Sprite',{})
        source=defaults.get(OWNER,{}).get('Sprite')
        def reject():
            e.update(baseModelId=ID,modelId=None,modelStatus=None,matchKind='unmapped',
                     unsupportedState='Silicon print needs the stock layer and an exposed supporting wall')
        if (e.get('matchKind')!='exact' or e['prototype']!=OWNER or
                source!=dict(type='Sprite',sprite=ART,state='silicon',snapCardinals=True,drawdepth='WallTops') or
                set(sprite)-{'type','offset'} or set(data)-{'Sprite','Transform'} or
                any(ID+suffix not in library for suffix in ('Left','Right'))):
            reject()
            continue
        grid=data['Transform'].get('parent')
        try:
            ox,oy=vector2(sprite.get('offset','0,0'))
            x,y=vector(data['Transform'].get('pos','0,0'))
        except (ValueError,TypeError,KeyError):
            reject()
            continue
        wx,wy=(x+ox)//1+.5,(y+oy)//1+.5
        if (grid,wx,wy) not in walls:
            wy+=1
        depth=walls.get((grid,wx,wy))
        if not depth or grid is None or (grid,wx,wy-1) in walls:
            reject()
            continue
        yaw=transforms.resolve(grid)[2]
        # A full tile of lift selects the next wall. A fractional remainder
        # above or below the selected center moves the print up or down.
        dz=y+oy-wy
        if dz<-.5:
            dz+=1
        dy=wy-y-depth+.478
        key=ID+':silicon:0'
        variants[key]=frame_parts(library,0)
        e.update(renderYaw=yaw,geometryKey=key,layoutAlignment='silicon print on exposed wall',
                 layoutOffset=[ox*cos(yaw)-dy*sin(yaw),ox*sin(yaw)+dy*cos(yaw),dz])

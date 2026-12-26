"""Static loader wreckages have three assembled sections and no rider overlay."""
import math

from layout import vector

PREFIX = 'CMU3DMapCollapsedLoader'
SUPPORTS = {'CMU3DPlatformEdge','CMU3DMapRMCCrateMini',
            'CMU3DHybrisaSpacePortReinforcedStructuralWall','CMU3DHybrisaEngineeringWall'}


def fit_wrecks(instances,library,variants,records,defaults):
    bodies=[e for e in instances if (e.get('modelId') or '').startswith(PREFIX)]
    if not bodies:
        return
    def parent(e):
        return records[e['id']]['components']['Transform'].get('parent')
    supports=[e for e in instances if e.get('modelId') in SUPPORTS and e.get('matchKind')=='exact']
    for item in bodies:
        model=library[item['modelId']]
        stem=model['id'].removesuffix('Frame')
        record=records[item['id']]
        sprite=defaults.get(item['prototype'],{}).get('Sprite',{})
        if (item.get('matchKind')!='exact' or item['prototype']!=model['referencePrototype'] or
                record.get('missingComponents') or set(record['components'])-{'Transform'} or
                not sprite.get('noRot') or sprite.get('offset') or sprite.get('sprite')!=model['referenceRsi'] or
                sprite.get('layers')!=[dict(state=model['referenceState'])] or
                any(stem+part not in library for part in ('Cab','Track'))):
            item.update(modelId=None,modelStatus=None,matchKind='unmapped',baseModelId=model['id'],
                        unsupportedState='Wreck needs all three sections and its original single layer')
            continue
        item['geometryKey']=stem+':assembled'
        variants.setdefault(item['geometryKey'],[p for section in ('Cab','Frame','Track')
                                                for p in library[stem+section]['parts']])
        # The painted floor footprint spans a tile north to south. Preserve its
        # full width behind the walls and align the frame over any supporting lid.
        dx=dy=height=0
        edges={}
        for peer in supports:
            if parent(peer)!=parent(item):
                continue
            x,y,z=(a-b for a,b in zip(peer['position'],item['position']))
            if z!=0:
                continue
            key=peer['modelId']
            shift=peer.get('renderOffset',(0,0,0))
            if key=='CMU3DPlatformEdge':
                if abs(x)+abs(y)<.001 and abs(math.sin(peer['yaw']))>.999:
                    edges[math.sin(peer['yaw'])>0]=peer
            elif key=='CMU3DMapRMCCrateMini':
                if -.25<x<0 and -.25<y<0:
                    dx=x+shift[0]+.12
                    heights=variants.get(peer.get('geometryKey'),library[key]['parts'])
                    top=shift[2]+max(vector(p['max'])[2] for p in heights)
                    height=top+.0005
                    item['support']=dict(entity=peer['id'],height=top,method='wreck on lid')
            elif abs(x)<.25 and .5<y<1:
                depth=.573 if key=='CMU3DHybrisaEngineeringWall' else .5
                dy=min(dy,y+shift[1]-depth-.503)
        if len(edges)==2:
            height=.392
            item['support']=dict(entity=edges[True]['id'],height=.39,method='opposed platform edges')
        item['renderOffset']=[dx,dy,height]

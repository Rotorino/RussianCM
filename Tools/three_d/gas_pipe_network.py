"""Resolve the cardinal connections exposed by the server's PipeNode graph."""
from collections import defaultdict
import math

PORTS = {'None':0,'North':1,'South':2,'West':4,'East':8,'Longitudinal':3,'Lateral':12,
         'NWBend':5,'NEBend':9,'SWBend':6,'SEBend':10,'TNorth':13,'TSouth':14,
         'TWest':7,'TEast':11,'Fourway':15,'All':15}
STEPS = ((1,0,1,2),(2,0,-1,1),(4,-1,0,8),(8,1,0,4))
LAYERS = ('Primary','Secondary','Tertiary')
KINDS = ('Half','Straight','Bend','TJunction','Fourway')
SUFFIXES = ('','Alt1','Alt2')
PROTOTYPES = {prefix+'GasPipe'+kind+suffix:kind for kind in KINDS for suffix in SUFFIXES
              for prefix in (('','CMU') if suffix else ('','CMU','RMC'))}
RSIS = tuple('Structures/Piping/Atmospherics/pipe'+suffix+'.rsi' for suffix in ('','_alt1','_alt2'))
MANIFOLD='Structures/Piping/Atmospherics/manifold.rsi'
MANIFOLD_STATES=('pipeConnector','pipeConnector_alt1','pipeConnector_alt2')
PROTOTYPES.update(dict.fromkeys(('GasPipeManifold','CMUGasPipeManifold','CMUGasPipeManifoldAlt1','CMUGasPipeManifoldAlt2'),'Manifold'))
RISERS = ('CMUPipeRiserUp','CMUPipeRiserDown')
PROTOTYPES.update(dict.fromkeys(RISERS,'Fourway'))
FACING = ('South','East','North','West')
PIPE_CLEARANCE = .16  # Five-pixel barrel plus its painted connection collar.


def rank_crossings(instances,records,defaults,transforms,library):
    from layout import vector
    groups=defaultdict(list)
    for e in instances:
        if e.get('modelId') and 'gasPipeSleeves' in e:
            parent=transforms.local(e['id']).get('parent')
            groups[(parent,*e['position'])].append(e)
    crossings=[peers for peers in groups.values() if len(peers)>1]
    if not crossings:
        return
    from placement import map_allocation_order
    participants={e['id'] for peers in crossings for e in peers}
    allocation=map_allocation_order(records, participants)
    for peers in crossings:
        def order(e):
            saved=records[e['id']]['components']
            default=defaults.get(e['prototype'],{})
            sprite={**default.get('Sprite',{}),**saved.get('Sprite',{})}
            depth=sprite.get('drawdepth','ThinPipe')
            depth={'ThinPipe':-17,'ThinPipeAlt1':-18,'ThinPipeAlt2':-19}.get(depth,depth if type(depth) is int else -17)
            render_order={**default.get('SpriteSetRenderOrder',{}),**saved.get('SpriteSetRenderOrder',{})}
            # All audited gas sprites have a centered 32px square bound.
            half_extent=round(abs(math.cos(e['yaw']))+abs(math.sin(e['yaw'])),6)
            order=render_order.get('renderOrder')
            if order is None:
                order=sprite.get('renderOrder',0)
            return depth,order & 0xffffffff,half_extent,allocation[e['id']]
        previous=[]
        for entity in sorted(peers,key=order):
            spans=[]
            for uid in (entity['modelId'],*entity['gasPipeSleeves']):
                for p in library[uid]['parts']:
                    if not p.get('surface'):
                        l,b,_=vector(p['min'])
                        r,t,_=vector(p['max'])
                        spans.append((l,b,r,t))
            rank=0
            for earlier,level in previous:
                if any(min(r,x1)-max(l,x0)>1e-5 and min(t,y1)-max(b,y0)>1e-5
                       for l,b,r,t in spans for x0,y0,x1,y1 in earlier):
                    rank=max(rank,level+1)
            if rank:
                entity['gasPipeRank']=rank
            previous.append((spans,rank))


def crossing_parts(parts,rank):
    from layout import vector
    lift=rank*PIPE_CLEARANCE
    raised=[]
    for p in parts:
        l,b,z=vector(p['min'])
        r,t,h=vector(p['max'])
        raised.append(dict(p,min=[l,b,z+lift],max=[r,t,h+lift]))
        if p['label'] not in ('Connection sleeve','Manifold branch'):
            continue
        # A cast step at a joined tile edge keeps the raised run in contact with
        # the neighboring pipe at its original height. It lies inside the sleeve.
        if p.get('shape')=='CylinderX':
            l,r=(l,l+1/32) if l<=-.49999 else (r-1/32,r)
            b,t=b+1/32,t-1/32
        elif p.get('shape')=='CylinderY':
            b,t=(b,b+1/32) if b<=-.49999 else (t-1/32,t)
            l,r=l+1/32,r-1/32
        else:
            continue
        raised.append(dict(label='Crossover coupling',min=[l,b,(z+h)/2-.02],
                           max=[r,t,(z+h)/2+lift],color=p['color']))
    return raised


def rotated_ports(direction,angle):
    # PipeDirection.RotatePipeDirection uses Angle.GetCardinalDir; the sprite
    # renderer's small bias at a diagonal is specific to artwork selection.
    result = PORTS[direction] if isinstance(direction,str) else direction
    if type(result) is not int or result not in range(16):
        raise ValueError('Unknown pipe direction')
    for _ in range(math.floor((angle%math.tau+math.pi/4)/(math.pi/2))%4):
        result = (result&1)<<2 | (result&2)<<2 | (result&4)>>1 | (result&8)>>3
    return result


def layer_index(layer):
    if layer in LAYERS:
        return LAYERS.index(layer)
    if type(layer) is int and layer in range(3):
        return layer
    raise ValueError('Unknown atmospheric pipe layer')


class GasPipeNetwork:
    def __init__(self,records,defaults,transforms):
        from scene import finite_vector,radians
        self.nodes = defaultdict(list)
        self.owned = {}
        self.unknown = set()
        self.unknown_grids = set()
        for uid,record in records.items():
            proto,saved = record['prototype'],record['components']
            default = defaults.get(proto,{})
            container = {**default.get('NodeContainer',{}),**saved.get('NodeContainer',{})}
            unresolved = bool(proto and proto not in defaults)
            if not container and not unresolved:
                continue
            local = transforms.local(uid)
            grid = local.get('parent')
            if grid not in records or 'MapGrid' not in records[grid]['components']:
                continue
            if local.get('anchored',False) is not True:
                continue
            try:
                x,y = finite_vector(local.get('pos','0,0'))
                cell = grid,math.floor(x),math.floor(y)
            except (TypeError,ValueError,OverflowError):
                self.unknown_grids.add(grid)
                continue
            missing = set(record.get('missingComponents',()))
            if unresolved or '?' in missing or records[grid]['components']['MapGrid'].get('tileSize',1)!=1:
                self.unknown.add(cell)
                continue
            if 'NodeContainer' in missing:
                continue
            try:
                layers = {**default.get('AtmosPipeLayers',{}),**saved.get('AtmosPipeLayers',{})}
                if 'AtmosPipeLayers' in missing:
                    layers = {}
                for node in container.get('nodes',{}).values():
                    if node.get('__type_tag__') not in ('PipeNode','PortPipeNode','PortablePipeNode'):
                        continue
                    if node.get('connection','Adjacent')!='Adjacent':
                        raise ValueError('Unresolved explicit node link')
                    if not node.get('connectionsEnabled',True):
                        continue
                    layer = (layers.get('pipeLayer',0) if layers and not layers.get('pipeLayersLocked',False)
                             else node.get('pipeLayer',0))
                    angle = radians(local.get('rot',0)) if node.get('rotationsEnabled',True) else 0
                    ports = rotated_ports(node.get('pipeDirection','None'),angle)
                    entry = (node.get('nodeGroupID','Default'),layer_index(layer),ports)
                    self.nodes[cell].append(entry)
                    self.owned.setdefault(uid,(cell,[]))[1].append(entry)
            except (TypeError,KeyError,ValueError,AttributeError,OverflowError):
                self.unknown.add(cell)

    def connections(self,uid):
        """Return one grid-relative NESW bitmask per lane, or None for uncertain neighbors."""
        if uid not in self.owned:
            return None
        cell,nodes = self.owned[uid]
        grid,x,y = cell
        if cell in self.unknown or grid in self.unknown_grids:
            return None
        masks = [0,0,0]
        for group,lane,ports in nodes:
            for bit,dx,dy,opposite in STEPS:
                if not ports&bit:
                    continue
                neighbor = grid,x+dx,y+dy
                if neighbor in self.unknown:
                    return None
                if any(g==group and l==lane and p&opposite for g,l,p in self.nodes.get(neighbor,())):
                    masks[lane] |= bit
        return tuple(masks)


def resolve(instance,model,default,record,network,transforms,library,normalize_tint):
    from layout import source_cardinal_turn
    from scene import radians
    from sprite_states import resolve_scene_pose
    saved=record['components']
    kind=PROTOTYPES[instance['prototype']]
    manifold=kind=='Manifold'
    collar_owner=default.get('PipeAppearance',{})
    def reject(reason):
        instance.update(modelId=None,baseModelId=model['id'],modelStatus=None,matchKind='unmapped',
                        unsupportedState=reason)
        return False
    if (instance['matchKind']!='exact' or record.get('missingComponents') or
            saved.get('Appearance',{}).get('data') or set(saved)&{'PipeAppearance','PipeColorVisuals'} or
            not {'PipeAppearance','PipeColorVisuals','AtmosPipeLayers','AtmosPipeColor','SubFloorHide'}<=default.keys() or
            set(collar_owner)-{'type','sprite'} or collar_owner.get('sprite')!=(
                [dict(sprite=MANIFOLD,state=s) for s in MANIFOLD_STATES] if manifold else None)):
        return reject('Gas pipe requires its original body, connection and paint owners')
    state='pipe'+kind
    sprite={**default.get('Sprite',{}),**saved.get('Sprite',{})}
    layers=sprite.get('layers',[])
    if (len(layers)!=1 or layers[0].get('map')!=['enum.PipeVisualLayers.Pipe'] or
            layers[0].get('sprite') not in ((MANIFOLD,) if manifold else RSIS) or layers[0].get('state')!=state or
            set(layers[0])-{'map','sprite','state'} or sprite.get('noRot') or
            sprite.get('enableOverrideDir') or sprite.get('snapCardinals')):
        return reject('Gas pipe sprite has an unrecognized layer or transform')
    layer_owner={**default['AtmosPipeLayers'],**saved.get('AtmosPipeLayers',{})}
    try:
        lane=layer_index(layer_owner.get('pipeLayer',0))
        tint=normalize_tint({**default['AtmosPipeColor'],**saved.get('AtmosPipeColor',{})}.get('color','#FFFFFF'))
        sprite_tint=normalize_tint(sprite.get('color','#FFFFFF'))
    except (TypeError,ValueError):
        return reject('Unknown pipe lane or paint')
    # The CMU riser locks the default lane. Pairing changes reachability
    # across decks without adding another painted port to the local sleeve mask.
    riser = instance['prototype'] in RISERS
    if riser and (lane != 0 or 'CMUPipeRiser' not in default or
                  default.get('CMUZPaired',{}).get('pairKind') != 'pipe'):
        return reject('Riser requires the stock primary pipe and paired deck owner')
    mapping=layer_owner.get('spriteLayersRsiPaths',{}).get('enum.PipeVisualLayers.Pipe',{})
    if (not manifold and mapping.get(LAYERS[lane])!=RSIS[lane] or
            bool(layer_owner.get('pipeLayersLocked'))!=(manifold or riser) or len(tint)!=7 or sprite_tint!='#FFFFFF'):
        return reject('Gas pipe requires its audited opaque lane artwork')
    turn=source_cardinal_turn(instance['yaw'])
    body=library.get('CMU3DMapGasPipe'+kind+('' if manifold else SUFFIXES[lane])+FACING[turn])
    if body is None:
        return reject('Missing directional pipe body')
    local=transforms.local(instance['id'])
    masks=network.connections(instance['id']) if local.get('anchored',False) else (0,0,0)
    if masks is None:
        return reject('Gas pipe connection depends on an unresolved neighbor')
    sleeves=[]
    local_masks=[rotated_ports(mask,-radians(local.get('rot',0))) for mask in masks]
    for bit,offset in ((1,2),(2,0),(4,3),(8,1)):
        for i,mask in enumerate(local_masks):
            if mask&bit:
                sleeve=('CMU3DMapGasManifoldSleeve' if manifold else 'CMU3DMapGasSleeve')+str(i)+FACING[(turn+offset)%4]
                if sleeve not in library:
                    return reject('Missing pipe connection sleeve artwork')
                sleeves.append(sleeve)
    instance.update(modelId=body['id'],candidateModelIds=[body['id']],gasPipeSleeves=sleeves,gasPipeMasks=masks)
    visible={**sprite,'visible':True,'sprite':body['referenceRsi'],'layers':[{'state':state}]}
    applied=resolve_scene_pose(instance,body,default,{**saved,'Sprite':visible},normalize_tint)
    if applied:
        instance['spriteStateTint']=tint
    return applied


def place_risers(instances, records, library, variants):
    """Seat exposed risers above heavy wire and beneath the local open grate."""
    from build_models import part_bounds
    groups = defaultdict(dict)
    for e in instances:
        if e.get('matchKind') != 'exact':
            continue
        model = e.get('modelId')
        if e['prototype'] in RISERS and 'gasPipeSleeves' in e:
            kind = 'pipe'
        elif model == 'CMU3DMetalCatwalk' and e['prototype'] == 'CMCatwalk':
            kind = 'grate'
        elif model == 'CMU3DReduxRMCCableHeavy' and e['prototype'] == 'RMCCableHeavy':
            kind = 'wire'
        else:
            continue
        t = records[e['id']]['components']['Transform']
        groups[t.get('parent'),*e['position']][kind] = e

    def top(e):
        parts = variants.get(e.get('geometryKey'), library[e['modelId']]['parts'])
        return max(part_bounds(p)[1][2] for p in parts) + e.get('renderOffset',(0,0,0))[2]

    def lift(e, amount):
        x,y,z = e.get('renderOffset',(0,0,0))
        e['renderOffset'] = [x,y,z+amount]

    for group in groups.values():
        if 'pipe' not in group:
            continue
        pipe = group['pipe']
        if 'wire' in group:
            lift(pipe,top(group['wire'])+.002)
        if 'grate' in group:
            lift(group['grate'],top(pipe)+.002)

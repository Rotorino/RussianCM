"""Source-owned drinking vessels: static layered art, never a live chemistry simulator."""
from copy import deepcopy
from functools import cache
from pathlib import Path
import json
import math
import struct
from PIL import Image
from sprite_states import INCOMPATIBLE,vector2

ROOT=Path(__file__).resolve().parents[2]
CLEAR='Objects/Consumable/Drinks/glass_clear.rsi'
RMC='_RMC14/Objects/Consumable/Drinks/drink_glass.rsi'
DRINKS='Objects/Consumable/Drinks/'
SHOT=DRINKS+'shotglass.rsi'
PAPER='_RMC14/Objects/Consumable/Drinks/water_cup.rsi'
BUCKET='_RMC14/Objects/Misc/Janitorial/bucket.rsi'
COFFEE='_RMC14/Objects/Consumable/Drinks/coffee_cup.rsi'
COFFEE_BASES={owner:Path(COFFEE).with_name(stem+'.rsi').as_posix() for owner,stem in (
    ('RMCWestonYamadaCup','weyacup'), ('RMCThreeSunEmpireCup','tsecup'),
    ('RMCColonyLiberationFrontCup','clfcup'), ('RMCSocialistPPCup','sppcup'), ('RMCUnitedNationsCup','uncup'))}
MINI='_RMC14/Objects/Tanks/minitank.rsi'
BEER=DRINKS+'beer.rsi'
BOTTLES={DRINKS+stem+'.rsi' for stem in ('beer','waterbottle','absinthebottle','rumbottle','tequillabottle')}
TEACUP=DRINKS+'teacup.rsi'
JAR=DRINKS+'jar.rsi'
COUPE=DRINKS+'glass_coupe_shape.rsi'
TANK_RSI='Structures/Storage/tanks.rsi'
TANKS={'GenericTank': ('generictank-1','watertank-2-',5),
       'WaterCooler': ('watercooler-2','watercooler-2-',4)}
# CMU14 - preserve saved fixture clearances.
# CMU14 prior: BASE_STATES={**dict.fromkeys(BOTTLES,'icon_empty'),TEACUP:'icon',MINI:'icon',COFFEE:'icon-0',PAPER:'icon-0', BUCKET:'bucket'}
# CMU14 - preserve saved fixture clearances.
MEDICAL='_RMC14/Objects/Chemistry/bottles.rsi'
GARDEN='Objects/Specific/Chemistry/bottle.rsi'
# CMU14 - preserve saved fixture clearances.
# CMU14 prior: BASE_STATES={GARDEN:'bottle-1',**dict.fromkeys(BOTTLES,'icon_empty'),TEACUP:'icon',MINI:'icon',COFFEE:'icon-0',PAPER:'icon-0', BUCKET:'bucket'}
BASE_STATES={MEDICAL:'bottle-1',GARDEN:'bottle-1',**dict.fromkeys(BOTTLES,'icon_empty'),TEACUP:'icon',MINI:'icon',COFFEE:'icon-0',PAPER:'icon-0', BUCKET:'bucket'}
MUGS={DRINKS+stem+'.rsi' for stem in ('mug','mug_black','mug_blue','mug_dog','mug_heart','mug_metal','mug_red')}
# CMU14 - preserve saved fixture clearances.
# CMU14 prior: FILL_LEVELS={**dict.fromkeys(BOTTLES,5),TEACUP:4,JAR:9,COUPE:5,MINI:5,CLEAR:9,RMC:5,SHOT:2,COFFEE:3,PAPER:3,BUCKET:3,**dict.fromkeys(MUGS,3)}
# CMU14 - preserve saved fixture clearances.
# CMU14 prior: FILL_LEVELS={GARDEN:6,**dict.fromkeys(BOTTLES,5),TEACUP:4,JAR:9,COUPE:5,MINI:5,CLEAR:9,RMC:5,SHOT:2,COFFEE:3,PAPER:3,BUCKET:3,**dict.fromkeys(MUGS,3)}
# CMU14 prior: OVERLAID={CLEAR,SHOT,JAR,COUPE}
FILL_LEVELS={MEDICAL:5,GARDEN:6,**dict.fromkeys(BOTTLES,5),TEACUP:4,JAR:9,COUPE:5,MINI:5,CLEAR:9,RMC:5,SHOT:2,COFFEE:3,PAPER:3,BUCKET:3,**dict.fromkeys(MUGS,3)}
OVERLAID={MEDICAL,CLEAR,SHOT,JAR,COUPE}
ROLES=('Base','Fill','Overlay')
_kinds=None


def configure_source(kinds):
    """Reuse scene.py's parsed source registry; no secondary full scan."""
    global _kinds
    _kinds=kinds
    source_solution.cache_clear();source_reagent.cache_clear()


def source_kinds():
    global _kinds
    if _kinds is None:
        import inventory
        configure_source(inventory.load_prototypes(ROOT)[0])
    return _kinds


def parents(row):
    p=row.get('parent',[])
    return [p] if isinstance(p,str) else p


@cache
def source_solution(uid):
    """SolutionComponent.Solution is AlwaysPushInheritance, unlike ordinary fields."""
    import inventory
    row=source_kinds()['entity'][uid]
    result=deepcopy(inventory.component_map(row).get('Solution',{}).get('solution',{}))
    for parent in parents(row):
        for k,v in source_solution(parent).items():result.setdefault(k,deepcopy(v))
    return result


@cache
def source_reagent(uid):
    row=deepcopy(source_kinds()['reagent'][uid])
    for parent in parents(row):
        for k,v in source_reagent(parent).items():row.setdefault(k,deepcopy(v))
    return row


def resource(value):return str(value).removeprefix('/Textures/').removeprefix('Textures/')
def rgba(value):
    from build_models import rgba as parse
    result=parse(value)
    if not all(math.isfinite(v) and 0<=v<=1 for v in result):raise ValueError('Invalid layer color')
    return result
def color(value):return '#'+''.join(f'{max(0,min(255,round(v*255))):02X}' for v in value)
def f32(value):return struct.unpack('<f',struct.pack('<f',value))[0]
def pose(role,rsi,state,visible=True,tint='#FFFFFF'):return dict(role=role,rsi=rsi,state=state,visible=visible,color=tint)


def compose_parts(model,layers=None,sprite_tint='#FFFFFF'):
    definition=model['solutionAppearance'];layers=definition['defaultLayers'] if layers is None else layers
    if (not isinstance(layers,list) or len(layers)!=(3 if model['referenceRsi'] in OVERLAID else 2) or
        any(not isinstance(p,dict) or set(p)!={'role','rsi','state','visible','color'} or type(p['visible']) is not bool or
            any(not isinstance(p[k],str) or not p[k] for k in ('role','rsi','state','color')) for p in layers) or
        [p['role'] for p in layers]!=list(ROLES[:len(layers)]) or not layers[0]['visible']):
        raise ValueError('Solution layers require ordered visible Base, Fill and optional Overlay')
    overall=rgba(sprite_tint)
    if overall[3]!=1:raise ValueError('Overall sprite alpha needs original layered rendering')
    result=[]
    for p in layers:
        tint=rgba(p['color']);matches=[g for g in definition['layers'] if all(g[k]==p[k] for k in ('role','rsi','state'))]
        if len(matches)!=1:raise ValueError('Unmodeled source layer or metamorphic vessel')
        if not p['visible']:continue
        for part in matches[0]['parts']:
            result.append({**part,'color':color(tuple(a*b*c for a,b,c in zip(rgba(part.get('color','#FFFFFF')),tint,overall)))})
    if not 1<=len(result)<=128:raise ValueError('Solution composition part budget exceeded')
    return result


def validate(model,validate_model):
    definition=model.get('solutionAppearance')
    if (not isinstance(definition,dict) or set(definition)!={'layers','defaultLayers'} or
        not isinstance(definition['layers'],list) or not 2<=len(definition['layers'])<=64):
        raise ValueError('Invalid solution layer catalog')
    if model.get('referenceRsi')==TANK_RSI:
        owner=model.get('referencePrototype')
        if (owner not in TANKS or model.get('sourcePrototypes')!=[owner] or
            model.get('referenceState')!=TANKS[owner][0] or model.get('placement')!='floor' or
            model.get('useEntityRotation')):
            raise ValueError('Expected an exact fixed floor tank')
        base,prefix,count=TANKS[owner]
        if [(e.get('role'),e.get('rsi'),e.get('state')) for e in definition['layers'] if isinstance(e,dict)] != [
            ('Base',TANK_RSI,base), *[('Fill',TANK_RSI,prefix+str(i)) for i in range(1,count+1)]]:
            raise ValueError('Incomplete tank layer catalog')
    elif (model.get('referenceRsi') not in FILL_LEVELS or
          model.get('referenceState')!=BASE_STATES.get(model.get('referenceRsi'),'icon') or
          model.get('placement')!='surface' or model.get('useEntityRotation') is not True):
        raise ValueError('Expected a rotating vessel')
    if (model.get('sourceDirections',1)!=1 or
        model.get('bakedSpriteTint','#FFFFFF').upper() not in ('#FFFFFF','#FFFFFFFF') or
        any(model.get(k) for k in (*INCOMPATIBLE,'spriteStates','sourceSpriteOffset','sourceSpriteRotates','chargerAppearance','reagentTankAppearance','foamAppearance','wallPaper','directionalModels'))):
        raise ValueError('A solution vessel requires an independent layered appearance')
    checked=[];keys=set();template={k:v for k,v in model.items() if k!='solutionAppearance'}
    for layer in definition['layers']:
        if not isinstance(layer,dict) or set(layer)!={'role','rsi','state','parts'} or layer['role'] not in ROLES:
            raise ValueError('Invalid source layer definition')
        key=tuple(layer[k] for k in ('role','rsi','state'))
        if key in keys or any(not isinstance(s,str) or not s for s in key):raise ValueError('Duplicate/invalid source layer key')
        keys.add(key);checked.append({**layer,'parts':validate_model({**template,'parts':layer['parts']})['parts']})
    result={**model,'solutionAppearance':{**definition,'layers':checked}}
    expected=compose_parts(result)
    # Generic color normalization omits an opaque FF suffix. Compare numeric RGBA.
    def equivalent(parts):return [{**p,'color':rgba(p['color'])} for p in parts]
    if equivalent(result['parts'])!=equivalent(expected):raise ValueError('Default parts differ from source default composition')
    for state in portable_states(result).values():compose_parts(result,state['layers'])
    return result


def validate_source(model,resource_file):
    images={}
    for g in model['solutionAppearance']['layers']:
        folder=resource_file(g['rsi']);meta=json.loads((folder/'meta.json').read_bytes());states={s['name']:s for s in meta['states']};s=states.get(g['state'],{})
        if meta['size']!={'x':32,'y':32} or s.get('name')!=g['state'] or s.get('directions',1)!=1 or s.get('delays',[[1]])!=[[1]]:
            raise ValueError('Glass layer requires its static 32px one-direction source')
        image=Image.open(folder/(g['state']+'.png')).convert('RGBA')
        if image.size!=(32,32) or not image.getbbox():raise ValueError('Missing glass source frame')
        images[(g['rsi'],g['state'])]=image
    return images


def portable_states(model):
    """Static source studies, including each authored vessel's complete fill range."""
    d=model['solutionAppearance'];result={'saved-default':dict(layers=d['defaultLayers'])}
    original=d['defaultLayers'];catalog=d['layers'];overlay=next((g for g in catalog if g['role']=='Overlay'),None)
    for base in [g for g in catalog if g['role']=='Base']:
        fill_rsi=COFFEE if model['referenceRsi']==COFFEE else base['rsi']
        fills=[g for g in catalog if g['role']=='Fill' and g['rsi']==fill_rsi]
        if not fills:raise ValueError('Vessel needs every source fill layer')
        tint=next((p['color'] for p in original if p['role']=='Fill' and p['rsi']==fill_rsi),'#FFFFFF')
        for fill in [None,*fills]:
            layers=[pose('Base',base['rsi'],base['state']),pose('Fill',fill_rsi,(fill or fills[0])['state'],fill is not None,tint)]
            if overlay:layers.append(pose('Overlay',overlay['rsi'],overlay['state'],base['rsi'] in OVERLAID))
            key=Path(base['rsi']).stem+'--'+(fill['state'] if fill else 'empty')
            if fill_rsi in BOTTLES:
                key += '--' + base['state']
            # CMU14 - preserve saved fixture clearances.
            if fill_rsi == MEDICAL:
                result[key+'--closed']=dict(layers=layers)
                layers=[*layers[:2],{**layers[2],'visible':False}]
                key+='--open'
            result[key]=dict(layers=layers)
    for s in result.values():s.update(delays=[1],frames=[dict(parts=compose_parts(model,s['layers']))])
    return result


def owner(defaults,saved,key):return {**defaults.get(key,{}),**saved.get(key,{})}


def known_bottle_closure(rules):
    # YAML prototypes use boolean keys. JSON snapshots store the same keys as strings.
    if not isinstance(rules, dict) or set(rules) != {'enum.OpenableVisuals.Layer'}:
        return False
    states = rules['enum.OpenableVisuals.Layer']
    if not isinstance(states, dict):
        return False
    if len(states) == 2 and all(type(key) is bool for key in states):
        states = {str(key).lower(): state for key, state in states.items()}
    return states == {'true': {'state': 'icon_open'}, 'false': {'state': 'icon_empty'}}


def saved_pose(model,defaults,saved,normalize_tint):
    """Bounded source MapInit selection; native sampling always uses actual live layers."""
    try:
        if model['referenceRsi']==PAPER:
            legacy = saved.get('SolutionContainerManager')
            if legacy:
                solutions = legacy.get('solutions',{})
                drink = solutions.get('drink',{})
                if (set(legacy)-{'type','solutions','containers'} or legacy.get('containers') or
                    set(solutions)!={'drink'} or set(drink)!={'maxVol','reagents'} or drink['reagents']!=[]):
                    raise ValueError('Unresolved legacy solution container')
                # The stock compatibility system copies the saved drink over the prototype solution.
                saved = {k:v for k,v in saved.items() if k!='SolutionContainerManager'}
                saved['Solution'] = {**saved.get('Solution',{}),'solution':drink}
            if color_owner := owner(defaults,saved,'SpriteColor'):
                saved = {**saved,'Sprite':{**saved.get('Sprite',{}),'color':color_owner.get('color','#FFFFFF')}}
        sprite=owner(defaults,saved,'Sprite');rsi=resource(sprite.get('sprite'))
        zero=lambda v:float(str(v).removesuffix('rad').strip())==0
        if (rsi!=model['referenceRsi'] or sprite.get('noRot',False)!=(rsi==TANK_RSI) or sprite.get('snapCardinals',False) or
            sprite.get('visible',True) is not True or vector2(sprite.get('offset',[0,0]))!=(0,0) or
            vector2(sprite.get('scale',[1,1]))!=(1,1) or not zero(sprite.get('rotation',0)) or
            sprite.get('granularLayersRendering') or sprite.get('postShaders') or sprite.get('postShader')):
            raise ValueError('Unsupported solution sprite transform/render path')
        tint=normalize_tint(sprite.get('color','#FFFFFF'))
        if rgba(tint)[3]!=1:raise ValueError('Overall sprite alpha requires original layered renderer')
        layers=sprite.get('layers');expected=3 if rsi in OVERLAID else 2
        if not isinstance(layers,list) or len(layers)!=expected:raise ValueError('Unsupported solution layer count')
        base_rsi=COFFEE_BASES[model['referencePrototype']] if rsi==COFFEE else rsi
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: initial = {**dict.fromkeys(BOTTLES,('icon_empty','fill-5')), MINI: ('icon','minitank1'), COFFEE: ('base','icon-3'), PAPER: ('icon-0','icon-3'), BUCKET: ('bucket','bucket-1')}.get(rsi, ('icon','fill-1','icon-front'))
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: initial = {GARDEN:('bottle-1','bottle-1-1'), **dict.fromkeys(BOTTLES,('icon_empty','fill-5')), MINI: ('icon','minitank1'), COFFEE: ('base','icon-3'), PAPER: ('icon-0','icon-3'), BUCKET: ('bucket','bucket-1')}.get(rsi, ('icon','fill-1','icon-front'))
        initial = {MEDICAL:('bottle-1','bottle-1-1','lid_bottle-1'),GARDEN:('bottle-1','bottle-1-1'), **dict.fromkeys(BOTTLES,('icon_empty','fill-5')), MINI: ('icon','minitank1'), COFFEE: ('base','icon-3'), PAPER: ('icon-0','icon-3'), BUCKET: ('bucket','bucket-1')}.get(rsi, ('icon','fill-1','icon-front'))
        if rsi==TANK_RSI:
            base,prefix,count=TANKS[model['referencePrototype']]
            initial=(base,prefix+'1')
        for i,l in enumerate(layers):
            expected_map=[] if i==0 and (rsi==TANK_RSI or rsi in MUGS or rsi in BASE_STATES) else ['enum.SolutionContainerLayers.'+ROLES[i]]
            # CMU14 - preserve saved fixture clearances.
            # CMU14 prior: if i==0 and rsi in BOTTLES:
            if (i==0 and rsi in BOTTLES) or (i==2 and rsi==MEDICAL):
                expected_map=['enum.OpenableVisuals.Layer']
            if (l.get('map',[])!=expected_map or l.get('state')!=initial[i] or
                # CMU14 - preserve saved fixture clearances.
                # CMU14 prior: l.get('visible',True)!=(i!=1 or rsi in BOTTLES) or normalize_tint(l.get('color','#FFFFFF'))!='#FFFFFF' or
                l.get('visible',True)!=(i==0 if rsi==MEDICAL else i!=1 or rsi in BOTTLES) or normalize_tint(l.get('color','#FFFFFF'))!='#FFFFFF' or
                resource(l.get('sprite',l.get('rsi',rsi)))!=(base_rsi if i==0 else rsi) or l.get('texture') or l.get('shader') or l.get('shaderPrototype') or
                l.get('copyToShaderParameters') or l.get('dirOffset',l.get('directionOffset')) not in (None,0,'None') or
                vector2(l.get('offset',[0,0]))!=(0,0) or vector2(l.get('scale',[1,1]))!=(1,1) or not zero(l.get('rotation',0))):
                raise ValueError('Unsupported saved solution layer')
        if ('Appearance' not in defaults and 'Appearance' not in saved or owner(defaults,saved,'Appearance').get('data') or
            # CMU14 - preserve saved fixture clearances.
            # CMU14 prior: 'GenericVisualizer' in saved or rsi not in BOTTLES and 'GenericVisualizer' in defaults or
            'GenericVisualizer' in saved or rsi not in BOTTLES and rsi!=MEDICAL and 'GenericVisualizer' in defaults or
            any(k in defaults or k in saved for k in ('RandomSprite','ItemMapper','SolutionContainerManager'))):
            raise ValueError('Unsupported source appearance owner')
        visuals=owner(defaults,saved,'SolutionContainerVisuals');solution=owner(defaults,saved,'Solution')
        solution_name = 'tank' if rsi==TANK_RSI else 'beaker' if rsi==MINI else 'bucket' if rsi==BUCKET else 'drink'
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: if (solution.get('id')!=solution_name or visuals.get('fillBaseName')!=(prefix if rsi==TANK_RSI else {MINI:'minitank',COFFEE:'icon-',PAPER:'icon-',BUCKET:'bucket-'}.get(rsi,'fill-')) or
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: if (solution.get('id')!=solution_name or visuals.get('fillBaseName')!=(prefix if rsi==TANK_RSI else {GARDEN:'bottle-1-',MINI:'minitank',COFFEE:'icon-',PAPER:'icon-',BUCKET:'bucket-'}.get(rsi,'fill-')) or
        if (solution.get('id')!=solution_name or visuals.get('fillBaseName')!=(prefix if rsi==TANK_RSI else {MEDICAL:'bottle-1-',GARDEN:'bottle-1-',MINI:'minitank',COFFEE:'icon-',PAPER:'icon-',BUCKET:'bucket-'}.get(rsi,'fill-')) or
            visuals.get('maxFillLevels')!=(count if rsi==TANK_RSI else FILL_LEVELS[rsi]) or bool(visuals.get('metamorphic',False))!=(rsi in (CLEAR,JAR)) or
            visuals.get('solutionName') not in (None,solution_name) or visuals.get('changeColor',True) is not True or
            visuals.get('emptySpriteName') or any(visuals.get(k,k[0].upper()+k[1:])!=v for k,v in [('layer','Fill'),('baseLayer','Base'),('overlayLayer','Overlay')] if k in visuals)):
            raise ValueError('Unknown solution visualizer contract')
        if rsi in (CLEAR,JAR) and visuals.get('metamorphicDefaultSprite')!={'sprite':rsi,'state':'icon'}:raise ValueError('Unknown metamorphic default')
        data={**source_solution(model['referencePrototype']),**saved.get('Solution',{}).get('solution',{})}
        contents=data.get('reagents',[])
        # Source default single reagents are proven. Unresolved mixtures/reactions
        # remain live-owner territory instead of a second chemistry simulation.
        if not isinstance(contents,list) or len(contents)>1:raise ValueError('Saved mixture requires live solution owner')
        amount=0.;reagent=None
        if contents:
            item=contents[0]
            if set(item)!={'ReagentId','Quantity'} or not isinstance(item['ReagentId'],str):raise ValueError('Unsupported saved reagent identity/data')
            amount=float(item['Quantity']);reagent=source_reagent(item['ReagentId'])
        maximum=float(data.get('maxVol',0))
        if not math.isfinite(amount) or amount<0 or not math.isfinite(maximum) or maximum<0:raise ValueError('Invalid source volume')
        if maximum==0:maximum=amount
        fraction=min(1.,f32(f32(amount)/f32(maximum))) if maximum else 1.
        base_state=initial[0];fill_rsi=rsi;maximum_levels=visuals['maxFillLevels'];change_color=True;overlay=rsi in OVERLAID;fill_visible=True
        # CMU14 - preserve saved fixture clearances.
        if rsi==MEDICAL:
            opened=owner(defaults,saved,'Openable').get('opened')
            rules=defaults.get('GenericVisualizer',{}).get('visuals',{})
            # YAML resolves True and False keys to booleans. The JSON map
            # cache serializes the same keys as lower-case strings.
            expected = [{'enum.OpenableVisuals.Opened':{'enum.OpenableVisuals.Layer':{
                yes:{'visible':False},no:{'visible':True}}}} for yes,no in ((True,False),('true','false'))]
            if type(opened) is not bool or 'Openable' not in defaults or rules not in expected:
                raise ValueError('Unknown medical bottle lid owner')
            overlay=not opened
        if rsi in BOTTLES:
            opened=owner(defaults,saved,'Openable').get('opened',False)
            rules=defaults.get('GenericVisualizer',{}).get('visuals',{}).get('enum.OpenableVisuals.Opened',{})
            if (type(opened) is not bool or 'Openable' not in defaults or
                    not known_bottle_closure(rules)):
                raise ValueError('Unknown bottle closure visualizer')
            base_state='icon_open' if opened else 'icon_empty'
        if rsi in (CLEAR,JAR) and reagent is not None and amount>0:
            metamorphic=reagent.get('metamorphicSprite')
            if metamorphic:
                if set(metamorphic)!={'sprite','state'}:raise ValueError('Unsupported metamorphic texture')
                base_rsi=metamorphic['sprite'];base_state=metamorphic['state'];overlay=False
            levels=reagent.get('metamorphicMaxFillLevels',0)
            if levels>0:
                maximum_levels=levels;fill_rsi=base_rsi;change_color=reagent.get('metamorphicChangeColor',True)
                if reagent.get('metamorphicFillBaseName')!='fill-':raise ValueError('Unsupported metamorphic fill prefix')
            elif metamorphic:fill_visible=False
        level=maximum_levels if fraction>=1 else 0 if fraction<=0 else math.ceil(fraction*(maximum_levels-1))
        fill_state=visuals['fillBaseName']+str(level) if level else initial[1]
        fill_color=normalize_tint(reagent.get('color','#FFFFFF')) if reagent is not None and change_color else '#FFFFFF'
        result=[pose('Base',base_rsi,base_state),pose('Fill',fill_rsi,fill_state,fill_visible and level>0,fill_color)]
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: if rsi in OVERLAID:result.append(pose('Overlay',rsi,'icon-front',overlay))
        if rsi in OVERLAID:result.append(pose('Overlay',rsi,initial[2] if rsi==MEDICAL else 'icon-front',overlay))
        compose_parts(model,result,tint)
        return dict(layers=result,spriteTint=tint,source='source Solution MapInit, including AlwaysPushInheritance; no reaction simulation',
                    volume=amount,maxVolume=maximum,fillLevel=level),None
    except (ValueError,KeyError,TypeError,OverflowError,ZeroDivisionError) as e:return None,str(e)


def resolve_scene_pose(instance,model,defaults,saved,normalize_tint):
    offset=None
    if (instance.get('matchKind')=='exact' and instance.get('prototype')==model['referencePrototype']=='DrinkBeerBottleFull'
            and model['id']=='CMU3DMapBottledDrinkBeerBottleFull' and model['referenceRsi']==BEER
            and set(saved.get('Sprite',{})) <= {'type','offset'}):
        # Neither the closure nor the solution visualizer replicates a mapper-only Sprite pivot.
        saved={k:v for k,v in saved.items() if k!='Sprite'}
    if (instance.get('matchKind')=='exact' and instance.get('prototype')==model['referencePrototype']=='DrinkWaterBottleFull'
            and model['id']=='CMU3DMapStationDrinkDrinkWaterBottleFull' and model['referenceRsi']==DRINKS+'waterbottle.rsi'
            and set(saved.get('Sprite',{})) == {'type','offset'}):
        saved={k:v for k,v in saved.items() if k!='Sprite'}
    # CMU14 - preserve saved fixture clearances.
    if (instance.get('matchKind')=='exact' and instance.get('prototype')==model['referencePrototype']=='ChemistryBottleEZNutrient'
            and model['id']=='CMU3DMapGardenChemistryBottleEZNutrient' and model['referenceRsi']==GARDEN
            and set(saved.get('Sprite',{}))=={'type','offset'}):
        # Only solution appearance is networked. The stock client uses its prototype pivot.
        saved={k:v for k,v in saved.items() if k!='Sprite'}
    supports_offset = (instance.get('prototype'),model['id'],model.get('referenceRsi')) in (
        ('RMCDrinkGlass','CMU3DRMCDrinkGlass',RMC), ('RMCPaperCup','CMU3DMapPaperCup',PAPER))
    if (instance.get('matchKind')=='exact' and supports_offset and
            model.get('useEntityRotation') and model.get('placement')=='surface'):
        sprite=owner(defaults,saved,'Sprite')
        try:
            offset=vector2(sprite.get('offset',[0,0]))
        except (ValueError,TypeError):
            pass
        if offset and any(offset):
            saved={**saved,'Sprite':{**saved.get('Sprite',{}),'offset':'0,0'}}
    p,reason=saved_pose(model,defaults,saved,normalize_tint)
    if p is None:
        instance.update(baseModelId=model['id'],modelId=None,modelStatus=None,matchKind='unmapped',unsupportedState=reason);return False
    if offset and any(offset):
        c,s=math.cos(instance['yaw']),math.sin(instance['yaw'])
        instance['materialOffset']=[c*offset[0]-s*offset[1],s*offset[0]+c*offset[1]]
    instance['solutionPose']=p;return True


def scene_variants(instances,library,variants):
    for e in instances:
        model=library.get(e.get('modelId'))
        if not model or 'solutionPose' not in e:continue
        p=e['solutionPose'];key=model['id']+':solution:'+json.dumps(p['layers'],sort_keys=True)+':'+p['spriteTint']
        variants[key]=compose_parts(model,p['layers'],p['spriteTint']);e['geometryKey']=key


def composite(model,layers,resource_file):
    images=validate_source(model,resource_file);result=Image.new('RGBA',(32,32))
    for p in layers:
        if not p['visible']:continue
        im=images[(p['rsi'],p['state'])].copy();tint=rgba(p['color'])
        im.putdata([tuple(round(c*t) for c,t in zip(pixel,tint)) for pixel in im.getdata()]);result.alpha_composite(im)
    return result


def default_source_composite(model,resource_file):
    return composite(model,model['solutionAppearance']['defaultLayers'],resource_file)


def viewer_references(model,resource_file,png_bytes):
    files,refs={},{}
    for name,p in portable_states(model).items():
        path=f'references/{model["id"]}-solution-{name}.png';files[path]=png_bytes(composite(model,p['layers'],resource_file));refs[name]=['../generated/'+path]
    return files,refs


def model_document(model,build_document):
    from sprite_states import model_document as sprite_document
    states=portable_states(model);virtual={**model,'spriteStates':{k:{'frames':v['frames'],'delays':v['delays']} for k,v in states.items()},
        'referenceState':'saved-default','sourceSpriteOffset':[0,0]}
    doc,binary=sprite_document(virtual,build_document)
    doc['extras']['solutionAppearance']=dict(sourceOwned=True,staticStudies=True,sourceAlphaPreserved=True,
        limitation='Physical wall depth and unseen construction inferred; native transparency uses the current renderer approximation.')
    return doc,binary

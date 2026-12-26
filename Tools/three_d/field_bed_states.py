"""Source layer witnesses for the two medical beds and the pinned ship rolls."""
MEDICAL = '_RMC14/Structures/Furniture/rollerbeds.rsi'
HUNTER = 'CMU14/HunterShip/obj/structures/rollerbed.rsi'
PREFIX = 'CMU3DMapFieldBed'
SURGICAL = 'CMPortableSurgicalBedSpawnFolded'
STRETCHER = 'RMCMedevacStretcherFolded'
BED = 'CMUHunterShipPlacedBedrollBedrollO'
ROLL = 'CMUHunterShipPlacedRollerBedSpawnFoldedBedroll'
OWNERS = {SURGICAL:('surgical_down','surgical_folded'),STRETCHER:('stretcher_down','stretcher_folded'),
          BED+'South':('bedroll_o',)*2, BED+'West':('bedroll_o',)*2,
          ROLL+'ComfySouthOffset0x7':('bedroll_comfy',)*2,
          **{ROLL+'SouthOffset'+n:('bedroll',)*2 for n in ('1x0','1x8','2x0','Neg2x3','Neg2x5')}}


def saved_state(owner, defaults, record):
    saved = record['components']
    changed = set(record.get('componentTypes',())) | saved.keys()
    if (owner not in OWNERS or record.get('missingComponents') or
            changed & {'Appearance','Sprite','GenericVisualizer','MedevacStretcher','RandomSprite'} or
            'Strap' in changed and 'Strap' not in saved or saved.get('Strap',{}).get('buckledEntities') or
            set(saved.get('Foldable',{})) - {'type','folded'} or 'Foldable' not in defaults):
        return None
    sprite = defaults.get('Sprite',{})
    folded = {**defaults['Foldable'],**saved.get('Foldable',{})}.get('folded',False)
    if not isinstance(folded,bool):
        return None
    states = OWNERS[owner]
    if owner.startswith(ROLL):
        # These six pinned placements replace every mapped layer with one print.
        return states[0] if sprite.get('layers') == [dict(state=states[0])] else None
    overlay = 'surgical_up' if owner==SURGICAL else 'stretcher_box' if owner==STRETCHER else 'bedroll_o'
    pairs = [(states[0],'unfoldedLayer'),(states[1],'foldedLayer'),(overlay,'buckledLayer')]
    if owner==STRETCHER:
        pairs.extend([('beacon_active_up','buckledBeaconLayer'),('winched_stretcher','stretcherAnimatedLayer')])
    layers = [dict(state=state,map=[key],**({'visible':False} if i else {}))
              for i,(state,key) in enumerate(pairs)]
    if sprite.get('layers') != layers:
        return None
    rules = defaults.get('GenericVisualizer',{}).get('visuals',{}).get('enum.FoldedVisuals.State',{})
    for key,show in [('foldedLayer',True),('unfoldedLayer',False)]:
        if {str(k).lower():v for k,v in rules.get(key,{}).items()} != {
                'true':{'visible':show},'false':{'visible':not show}}:
            return None
    return states[folded]


def matches(instance, model, defaults, record):
    owner = instance['prototype']
    state = saved_state(owner,defaults,record)
    if (not state or instance['matchKind']!='exact' or model.get('referencePrototype')!=owner or
            state!=model['referenceState'] or model.get('folded',False)!=instance.get('folded')):
        return False
    sprite = defaults['Sprite']
    pinned = owner not in (SURGICAL,STRETCHER)
    if (sprite.get('sprite')!=model['referenceRsi'] or not sprite.get('noRot') or
            sprite.get('enableOverrideDir',False)!=pinned or sprite.get('snapCardinals') or
            set(sprite)-{'type','sprite','layers','noRot','enableOverrideDir','overrideDir','snapCardinals',
                         'offset','drawdepth'}):
        return False
    if pinned and sprite.get('overrideDir') != ('West' if model['referenceDirection']==3 else 'South'):
        return False
    from sprite_states import vector2
    return all(abs(a-b)<.00006 for a,b in zip(vector2(sprite.get('offset','0,0')),vector2(model['groundOffset'])))

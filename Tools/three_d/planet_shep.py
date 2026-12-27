"""Source pairing rules for Shepherd's Pride weighted tree selections."""
import re
PROTOTYPE = 'CMUShepTreeLarge'
RSI = 'CMU14/Objects/Decoration/Flora/shep_tresslarge.rsi'


def tree_key(body, foliage):
    if not isinstance(foliage,str) or not isinstance(body,str) or not re.fullmatch(r'trunk0[1-8]',body):
        return None
    if foliage == 'foliage00':
        return 'body', body
    if foliage in {'foliage'+body[-2:]+color for color in 'gyo'}:
        return 'foliage', foliage
    return None


def pairs(sprite, available):
    if (not isinstance(sprite,dict) or sprite.get('sprite') not in (RSI, '/Textures/'+RSI) or
            not sprite.get('noRot') or not isinstance(sprite.get('layers'),list) or
            not all(isinstance(layer,dict) for layer in sprite['layers']) or
            [layer.get('map') for layer in sprite.get('layers',())] != [['body'],['foliage']]):
        return []
    pool = []
    for group in available or ():
        if not isinstance(group,dict) or set(group) != {'body','foliage'}:
            return []
        if any(not isinstance(opts,dict) or len(opts)!=1 or any(opts.values()) for opts in group.values()):
            return []
        pair = next(iter(group['body'])), next(iter(group['foliage']))
        if not tree_key(*pair):
            return []
        pool.append(pair)
    return pool


def selected_key(selected, normalize):
    if not isinstance(selected,dict) or set(selected) != {'body','foliage'}:
        return None
    states = []
    for layer in ('body','foliage'):
        choice = selected[layer]
        if isinstance(choice,dict) and len(choice)==1:
            choice = next(iter(choice.items()))
        if not isinstance(choice,(tuple,list)) or len(choice)!=2:
            return None
        state,tint = choice
        try:
            if tint is not None and normalize(tint) != '#FFFFFF':
                return None
        except ValueError:
            return None
        states.append(state)
    return tree_key(*states)


def weighted_pool(sprite, available, models):
    pool = pairs(sprite,available)
    if any(not (model := models.get(tree_key(*pair))) or model.get('referenceRsi') not in (RSI, '/Textures/'+RSI) for pair in pool):
        return []
    return pool


def fit_rows(instances, library, records, variants):
    """Preserve sprite order at equal northing without moving root positions."""
    from collections import defaultdict
    from placement import map_allocation_order, vector

    trees = [e for e in instances if e['prototype'] == PROTOTYPE and e.get('modelId')
             and not e.get('geometryKey') and not e.get('renderYaw')]
    if not trees:
        return
    order = map_allocation_order(records, {e['id'] for e in trees})
    rows = defaultdict(list)
    for e in sorted(trees,key=lambda e:order[e['id']]):
        x,y,z = e['position']
        parent = records[e['id']]['components']['Transform'].get('parent')
        rows[parent,z,round(y*1024)].append(e)
    for row in rows.values():
        if len(row) == 1:
            continue
        ranks = []
        shared = set()
        for i,e in enumerate(row):
            rank = 0
            for j in range(i):
                if abs(e['position'][0]-row[j]['position'][0]) < 4:
                    rank = max(rank, ranks[j]+1)
                    shared.update((i,j))
            ranks.append(rank)
        # Divide only the exposed front depth. Bark retains its support behind
        # the pivot. Back to front spacing is limited to the half-tile row pitch.
        bands = max(ranks)+1
        for i in sorted(shared):
            e = row[i]
            key = f"{e['modelId']}/shep/{ranks[i]}/{bands}"
            if key not in variants:
                parts = []
                for p in library[e['modelId']]['parts']:
                    a,b = list(vector(p['min'])),list(vector(p['max']))
                    a[1] = -(.085 + .40*(ranks[i] + .06 - 1.4*a[1])/bands)
                    if b[1] < 0:
                        b[1] = -.07
                    parts.append(dict(p,min=a,max=b))
                variants[key] = parts
            e.update(geometryKey=key,shepRank=ranks[i],shepBands=bands)

# CMU14 - source state checks for previewed scenery and saved items.
"""Preview single-output CM tree markers without changing the saved map records."""
import hashlib
import json
import random

TREES = {
    marker: tuple(f"{child}{i:02d}" for i in range(1,7))
    for marker, child in (("CMURandomFloraTree", "RMCFloraTree"),
                          ("CMURandomFloraTreeLarge", "RMCFloraTreeLarge"))
}


# CMU14 - Sorokyne uses a nested entity table, followed by a separate RandomSprite draw.
TABLE_MARKER = "RandomFloraTree"
INNER = ("FloraTreeLarge", "FloraTreeConifer", "FloraTreeSnow", "FloraTree")
OUTCOMES = ("ShadowTree", *INNER)


def configure_table(defaults, table, resolve):
    source = defaults.get(TABLE_MARKER, {})
    spawner = source.get("EntityTableSpawner", {})
    expected = {"__type_tag__": "GroupSelector", "children": [
        {"id": "ShadowTree", "weight": 5},
        {"__type_tag__": "GroupSelector", "weight": 95, "prob": .95,
         "children": [{"id": name} for name in INNER]},
    ]}
    if (table != expected or "RandomSpawner" in source or
            spawner.get("table") != {"__type_tag__": "NestedSelector", "tableId": "FloraTreeTable"} or
            spawner.get("offset", .2) != .2 or not spawner.get("deleteSpawnerAfterSpawn", True)):
        return
    for child in OUTCOMES:
        if child not in defaults:
            defaults[child] = resolve(child)
    defaults[TABLE_MARKER] = dict(source, previewTreeTable=True)


def table_child(rng):
    # GroupSelector makes the weighted selection before the selected group's probability roll.
    if rng.random() < .05:
        return "ShadowTree"
    if rng.random() >= .95:
        return None
    return rng.choice(INNER)


def preview_trees(records, defaults, preview, finite_vector):
    seed, path = preview
    output = records
    for uid, row in records.items():
        marker = row["prototype"]
        # CMU14 - match the source appearance and saved marker selection.
        # CMU14 prior: if marker not in TREES or row.get("postMapInit") or row.get("missingComponents"):
        table = marker == TABLE_MARKER and defaults.get(marker, {}).get("previewTreeTable")
        if (not table and marker not in TREES) or row.get("postMapInit") or row.get("missingComponents"):
            continue
        if set(row.get("componentTypes", ())) != {"Transform"}:
            continue
        components = defaults.get(marker, {})
        spec = components.get("RandomSpawner", {})
        pool = spec.get("prototypes", ())
        # Only these uniform, single-output RandomSpawner profiles are supported.
        # CMU14 - match the source appearance and saved marker selection.
        # CMU14 prior: if (tuple(pool) != TREES[marker] or "EntityTableSpawner" in components or
        if not table and (tuple(pool) != TREES[marker] or "EntityTableSpawner" in components or
                spec.get("rarePrototypes") or spec.get("chance", 1) != 1 or
                spec.get("offset", .2) != .2 or not spec.get("deleteSpawnerAfterSpawn", True)):
            continue
        transform = row["components"]["Transform"]
        parent = records.get(transform.get("parent"), {}).get("components", {})
        if "MapGrid" not in parent or parent.get("Transform", {}).get("rot", 0):
            continue
        rng = random.Random(hashlib.sha256(json.dumps([seed,path,uid,marker]).encode()).digest())
        # ConditionalSpawnerSystem.GetRandomOffset uses independent X/Y draws.
        offset = [rng.uniform(-.2,.2), rng.uniform(-.2,.2)]
        position = [v + d for v,d in zip(finite_vector(transform.get("pos", "0,0")), offset)]
        # CMU14 - match the source appearance and saved marker selection.
        # CMU14 prior: chosen = rng.choice(pool)
        chosen = table_child(rng) if table else rng.choice(pool)
        if chosen is None:
            # A failed roll leaves the original nonvisual marker without a generated child.
            if output is records:
                output = records.copy()
            output[uid] = dict(row, emptyTreeRoll=True)
            continue
        if output is records:
            output = records.copy()
        output[uid] = dict(row, prototype=chosen, treeMarker=marker, treeOffset=offset,
                           components={"Transform": dict(transform, pos=position)})
    return output


def valid_tree_preview(entity, model):
    child = entity["prototype"]
    offset = entity.get("treeOffset")
    # CMU14 - match the source appearance and saved marker selection.
    # CMU14 prior: return (child in TREES.get(entity.get("treeMarker"), ()) and
    # CMU14 prior: child in model.get("sourcePrototypes", ()) and
    marker = entity.get("treeMarker")
    bound = (child in OUTCOMES and child in model.get("randomSpritePrototypes", ())
             if marker == TABLE_MARKER else
             child in TREES.get(marker, ()) and child in model.get("sourcePrototypes", ()))
    return (bound and
            entity.get("randomSpriteState") == model.get("referenceState") and
            isinstance(offset, list) and len(offset) == 2 and
            all(isinstance(v, (int, float)) and abs(v) <= .2 for v in offset))

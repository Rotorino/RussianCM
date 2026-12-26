"""Keep the north flap of a discarded wrapper clear of a disposal grille."""
from placement import vector

CHUTE = "CMU3DDisposalUnit"
FILM = "CMU3DPlanetTrashBurritoWrapper"


def fit_disposal(instances, library, records, variants):
    # Both transforms must be on one grid and in the source orientation.
    if CHUTE not in library or FILM not in library:
        return
    film = set()
    chutes = []
    for e in instances:
        mid = e.get("modelId")
        if mid not in (CHUTE, FILM) or e.get("matchKind") != "exact":
            continue
        if e.get("renderYaw", e.get("yaw", 0)) != 0:
            continue
        components = records.get(e["id"], {}).get("components", {})
        tr = components.get("Transform", {})
        if not tr.get("parent") or tr.get("rot") or components.get("Sprite"):
            continue
        x, y = vector(tr.get("pos", "0,0"))
        if mid == FILM:
            film.add((tr["parent"], x, y))
        else:
            chutes.append((e, (tr["parent"], x, y - 17/32)))

    def edge(v):
        x, y, z = vector(v)
        return [x, min(y, 0) * .875 + max(y, 0), z]

    for e, contact in chutes:
        if contact not in film:
            continue
        parts = variants.get(e.get("geometryKey"), library[CHUTE]["parts"])
        # The wrapper reaches -9/32. Recess only the forward half of the
        # inferred casing, leaving the rim behind the pivot and all heights fixed.
        key = f"{CHUTE}/front-clearance/{e['id']}"
        variants[key] = [dict(p, min=edge(p["min"]), max=edge(p["max"])) for p in parts]
        e["geometryKey"] = key

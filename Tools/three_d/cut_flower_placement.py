"""Rest cut flowers on the folded linen sharing their saved pivot."""
from collections import defaultdict
import math

from placement import part_surface
from sprite_states import vector2
from wall_paper import draw_depths


def source_order(item, sprite):
    from scene import radians
    # Both RSIs have one centered 32 px frame. Project its lower edge
    # as Clyde does before the final entity-ID tie break.
    yaw = 0 if sprite.get("noRot") else item["yaw"]
    angle = yaw + radians(sprite.get("rotation", 0))
    ox, oy = vector2(item.get("initializedSpriteOffset", sprite.get("offset", [0, 0])))
    sx, sy = vector2(sprite.get("scale", [1, 1]))
    half = .5 * (abs(sx*math.sin(angle)) + abs(sy*math.cos(angle)))
    depth = sprite.get("drawdepth", "Items")
    return (depth if isinstance(depth, int) else draw_depths()[depth],
            sprite.get("renderOrder", 0),
            round(half-item["position"][1]-ox*math.sin(yaw)-oy*math.cos(yaw), 6), item["id"])


def apply(instances, library, records, defaults):
    def pivot(entity):
        x, y, z = entity["position"]
        dx, dy = entity.get("renderOffset", [0, 0])[:2]
        return x+dx, y+dy, z

    def order(item):
        sprite = {**defaults[item["prototype"]]["Sprite"],
                  **records[item["id"]]["components"].get("Sprite", {})}
        return source_order(item, sprite)

    sheets = defaultdict(list)
    flowers = []
    for entity in instances:
        model = entity.get("modelId") or ""
        if entity.get("matchKind") != "exact":
            continue
        if model in ("CMU3DPlanetFoodPoppy", "CMU3DPlanetFoodSunflower"):
            flowers.append(entity)
        elif model.startswith("CMU3DBedsheet"):
            sheets[pivot(entity)].append(entity)
    for flower in flowers:
        for sheet in sheets.get(pivot(flower), ()):
            if order(flower) <= order(sheet):
                continue
            weave = part_surface(library[sheet["modelId"]], "original upper cloth weave and stripes")
            if weave is None or not all(weave[0][i] <= 0 <= weave[1][i] for i in (0, 1)):
                continue
            base = sheet.get("renderOffset", [0,0,0])[2] + weave[1][2]
            offset = flower.get("renderOffset", [0,0,0])
            if base + .002 > offset[2]:
                flower["renderOffset"] = [*offset[:2], round(base + .002, 6)]
                flower["support"] = dict(entity=sheet["id"], height=round(base, 6), method="folded linen")

"""Find the face behind a station sign mounted directly on an open frame."""
import math

MODELS = {'CMU3DMapSignDangerMed','CMU3DMapSignSecureSmallRed'}


def wall_sign(model):
    from wall_paper import calendar
    return (model.get('wallPaper') and (calendar(model) or
            model.get('referenceRsi')=='Structures/Wallmounts/posters.rsi' and
            model['id'].startswith('CMU3DMapStationPrint') or
            model.get('referenceRsi')=='Structures/Wallmounts/signs.rsi' and
            model['id'].startswith('CMU3DMap') and model['id'] not in MODELS))


def open_face(yaw,grid_yaw,wall_at):
    local=yaw-grid_yaw
    if abs(math.sin(2*local))>1e-5:
        return yaw
    for turn in (0,math.pi,math.pi/2,-math.pi/2):
        a=local+turn
        if not wall_at(round(math.sin(a)),-round(math.cos(a))):
            return yaw+turn
    return yaw


def frame_offset(sign, yaw, support_parts, support_yaw):
    from build_models import part_bounds
    # The saved signs face a horizontal, unturned frame. A perpendicular,
    # branched or off-centre frame needs its source sprite until audited.
    if abs(math.remainder(support_yaw-yaw,math.tau)) > 1e-5:
        return None
    distances = []
    for backing in support_parts:
        if backing.get('shape','Box') != 'Box':
            continue
        low,high = part_bounds(backing)
        for plate in sign['parts']:
            if plate.get('surface'):
                continue
            a,b = part_bounds(plate)
            if min(b[0],high[0])-max(a[0],low[0]) > 1e-5 and min(b[2],high[2])-max(a[2],low[2]) > 1e-5:
                distances.append(b[1]-low[1])
    if not distances:
        return None
    distance = max(distances)
    return [distance*math.sin(yaw),-distance*math.cos(yaw),0]

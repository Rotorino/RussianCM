# CMU14 - saved fixture artwork and contact validation.
"""Measured resting positions on the same grid as each original support."""
from collections import defaultdict

# Model, initial XY relative to its neighbor, correction in 128ths of a tile,
# and vertical relationship. The offset tolerance only covers float roundoff.
FITS = {
    # CMU14 - clear the rack upright and the raised edge of a delivery lid.
    'CMU3DMapFoldedUniformCMJumpsuitTShirtGray': ('CMU3DSoroStorageRack', -0.25697, -0.02822, 0, 4, 'clear'),
    'CMU3DMapFoldedUniformRMCJumpsuitPizza': ('CMU3DMapStorageCrateDelivery', 0.456512, -0.369963, 0, 0, 'over'),
    'CMU3DMapFoldedUniformCMJumpsuitLiaisonBlue': ('CMU3DHandRMCZippoExecCloud', -0.184036, -0.27892, 0, -4, 'clear'),
    'CMU3DMapFoldedUniformCMJumpsuitLiaisonIvy': ('CMU3DStorageRack', -0.040764, -0.035736, -41, 7, 'clear'),
    'CMU3DMapFoldedUniformCMJumpsuitTShirtRed': ('CMU3DMapShowcaseRobot', 0.0, 0.0, 0, 0, 'under'),
    'CMU3DMapFoldedUniformCMJumpsuitTShirtWhite': ('CMU3DSteelTable', -0.00741, -0.10548, 0, -4, 'clear'),
    'CMU3DMapFoldedUniformCMScrubsBlue': ('CMU3DSteelTable', -0.27128, 0.202585, -2, 0, 'clear'),
    'CMU3DMapFoldedUniformClothingUniformJumpskirtJanimaidmini': ('CMU3DSteelTable', 0.0, 0.0, -21, -8, 'clear'),
    'CMU3DMapFoldedUniformRMCJumpsuitBlueWorkwearChancesGoon': ('CMU3DStorageRack', -0.222363, -0.263596, 10, 40, 'clear'),
    'CMU3DMapFoldedUniformRMCJumpsuitCivilianFrontier': ('CMU3DHybrisaRibbedWall', -0.258957, -0.406105, 10, -103, 'clear'),
    'CMU3DMapFoldedUniformRMCJumpsuitCorrespondent': ('CMU3DBlackDesk', 0.22418, 0.26096, 6, -77, 'clear'),
    'CMU3DMapFoldedUniformRMCJumpsuitCorrespondentBlack': ('CMU3DBlackDesk', 0.04709, 0.313044, 29, -84, 'clear'),
    'CMU3DMapFoldedUniformRMCJumpsuitCorrespondentOrange': ('CMU3DBlackDesk', 0.10959, 0.313044, 21, -84, 'clear'),
    'CMU3DMapFoldedUniformRMCJumpsuitCorrespondentRed': ('CMU3DBlackDesk', 0.27626, 0.29221, 0, -81, 'clear'),
    'CMU3DMapFoldedUniformRMCJumpsuitLiaisonExpensiveSuit': ('CMU3DHybrisaRibbedWall', 0.178543, -0.406105, 45, -80, 'clear'),
    'CMU3DMapFoldedUniformRMCJumpsuitLiaisonPilot': ('CMU3DHybrisaRibbedWall', 0.629636, 0.10916, 27, 61, 'clear'),
    'CMU3DMapFoldedUniformRMCJumpsuitMercenaryMiner': ('CMU3DMapShowcaseRobot', 0.0, 0.0, 0, 0, 'under'),
    'CMU3DMapFoldedUniformRMCJumpsuitOrange': ('CMU3DSteelTable', 0.0, 0.0, -20, 28, 'clear'),
    'CMU3DMapFoldedUniformRMCMarineUniformDressEnlisted': ('CMU3DMapOuterwearCMCoatDressBluesEnlisted', 0.171875, -0.140625, 3, 19, 'over'),
    'CMU3DMapFoldedUniformRMCMarshalCMBUniform': ('CMU3DMapRMCArmorSecurity', 0.0, 0.0, -41, 9, 'clear'),
    'CMU3DMapFoldedUniformRMCSwatLeaderCMBUniform': ('CMU3DLooseRMCSwatCMBUniform', -0.20313, 0.046875, 23, 17, 'over'),
}
ANCHORS = {v[0] for v in FITS.values()}


def fit_uniforms(instances, records):
    anchors = defaultdict(list)
    for e in instances:
        if e.get('matchKind') == 'exact' and e.get('modelId') in ANCHORS:
            parent = records[e['id']]['components']['Transform'].get('parent')
            anchors[parent,e['modelId']].append(e)
    layers = []
    for item in instances:
        if item.get('matchKind') != 'exact' or item.get('modelId') not in FITS:
            continue
        if abs(item.get('renderYaw',item['yaw']))>.0001:
            continue
        x,y,z = item['position']
        parent = records[item['id']]['components']['Transform'].get('parent')
        model,u,v,i,j,mode = FITS[item['modelId']]
        for host in anchors[parent,model]:
            # CMU14 - open crates have no lid to support clothing.
            if model in ('CMU3DMapStorageCrateDelivery', 'CMU3DSoroStorageRack') and abs(host.get('renderYaw', host.get('yaw',0)))>.0001:
                continue
            if model=='CMU3DMapStorageCrateDelivery' and host.get('spriteState')!='closed':
                continue
            a,b,c = host['position']
            if z!=c or abs(x-a-u)>.0001 or abs(y-b-v)>.0001:
                continue
            dx,dy,height = item.get('renderOffset',(0,0,0))
            item['renderOffset'] = [dx+i/128,dy+j/128,height]
            if mode=='under':
                layers.append((host,item))
            elif mode=='over':
                layers.append((item,host))
            break
    return layers


def settle_uniforms(layers,library,variants):
    from build_models import part_bounds
    for upper,lower in layers:
        parts = variants.get(lower.get('geometryKey'),library[lower['modelId']]['parts'])
        top = lower.get('renderOffset',(0,0,0))[2] + max(part_bounds(p)[1][2] for p in parts)
        dx,dy,h = upper.get('renderOffset',(0,0,0))
        if h < top+.002:
            upper['renderOffset'] = [dx,dy,round(top+.002,6)]
            upper['support'] = dict(entity=lower['id'],method='folded uniform contact',height=round(top,6))

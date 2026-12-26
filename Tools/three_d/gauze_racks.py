# CMU14 - saved fixture artwork and contact validation.
"""Clear the rack lip and keep the packets in their original drawing order."""
import math

PACKET = 'CMU3DMapDressingAU14HemostaticGauzePacket'
BAND = 'CMU3DAU14TourniquetInsigniaExtraCloud'
RACK = 'CMU3DStorageRack'

# Each row identifies the original rack-relative pivot, the display centre
# and the index of the item below it. Missing layers settle on the next one.
GROUPS = (
    ((PACKET, -.166183, .108771, -.07, .04, -1),
     (PACKET, .146317, .087938, .03, .01, 0),
     (PACKET, -.08285, -.099562, -.04, -.02, 1)),
    ((PACKET, -.23078, .1774, -.19, -.003, -1),
     (PACKET, .1606, .16924, .22, -.004, -1),
     (BAND, -.181854, -.18137, -.253, .012, 0),
     (BAND, .17691, -.18137, .253, -.038, 1)),
    ((PACKET, .092083, .082689, -.134, .17, -1),),
)


def settle_packets(instances, records):
    local = [item for item in instances if item.get('modelId') in (RACK, PACKET, BAND)
             and item.get('matchKind') == 'exact' and abs(item.get('renderYaw',item['yaw'])) < .0001]

    def grid(item):
        return records[item['id']]['components']['Transform'].get('parent')

    for rack in local:
        if rack['modelId'] != RACK:
            continue
        x,y,z = rack['position']
        nearby = [item for item in local if item['modelId'] != RACK and grid(item)==grid(rack)
                  and math.dist(item['position'],rack['position']) < .5]
        if not any(item['modelId']==PACKET for item in nearby):
            continue
        rx,ry,rz = rack.get('renderOffset',(0,0,0))
        for group in GROUPS:
            supports = []
            for model,u,v,dx,dy,below in group:
                support, height = (rack, .948) if below < 0 else supports[below]
                item = next((e for e in nearby if e['modelId']==model and
                             math.dist(e['position'],(x+u,y+v,z)) < .0001),None)
                if item and (model == PACKET or support is not rack):
                    a,b,_ = item['position']
                    item['renderOffset'] = [x+rx+dx-a,y+ry+dy-b,rz+height+.002]
                    item['support'] = dict(entity=support['id'],height=z+rz+height,method='gauze rack')
                    support, height = item, height+.055
                supports.append((support, height))

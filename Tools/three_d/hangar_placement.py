# CMU14 - support contact for parked map props.
"""Place parked props on the highest real grate bar under a tire or skid."""
import math
from placement import vector


def fit(instances,library,records):
    def parent(e):
        return records[e['id']]['components']['Transform'].get('parent')
    def contacts(e,limit):
        x,y,_=e['position']
        dx,dy,_=e.get('renderOffset',(0,0,0))
        yaw=e.get('renderYaw',e['yaw'])
        if abs(math.sin(2*yaw))>.0001:
            return
        c,s=round(math.cos(yaw)),round(math.sin(yaw))
        for part in library[e['modelId']]['parts']:
            a,b=vector(part['min']),vector(part['max'])
            if a[2]>limit:
                continue
            left,right=sorted((a[0]*c-a[1]*s,b[0]*c-b[1]*s))
            low,high=sorted((a[1]*c+a[0]*s,b[1]*c+b[0]*s))
            yield x+dx+left,x+dx+right,y+dy+low,y+dy+high,b[2]
    grates=[e for e in instances if (e.get('modelId'),e['prototype']) in {('CMU3DMetalCatwalk','CMCatwalk'),
            ('CMU3DPrisonCatwalk','CMCatwalkPrison')} and e.get('matchKind')=='exact' and not any(e.get('renderOffset',[]))]
    for e in instances:
        if not (e.get('modelId') or '').startswith('CMU3DShipHangar') or e.get('matchKind')!='exact':
            continue
        x,y,z=e['position']
        feet=list(contacts(e,.00001))
        best=0
        for peer in grates:
            px,py,pz=peer['position']
            if pz!=z or max(abs(px-x),abs(py-y))>4 or parent(e)!=parent(peer):
                continue
            for a,b,c,d,h in contacts(peer,.05):
                if h>best and any(min(b,r)-max(a,l)>1e-5 and min(d,t)-max(c,k)>1e-5 for l,r,k,t,_ in feet):
                    best=h
                    support=peer['id']
        if best:
            e['renderOffset']=[*e.get('renderOffset',[0,0])[:2],round(best+.002,6)]
            e['floorCladding']=dict(entity=support,height=best,method='hangar contact with grate bar')

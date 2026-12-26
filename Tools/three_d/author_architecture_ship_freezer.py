"""Fixed cooler casing and a separately directed, tintable connector."""
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

SRC='Structures/Piping/Atmospherics/thermomachine.rsi'
REF='CMUGasThermoMachineFreezer'
ID='CMU3DShipFreezer'
PIPE=ID+'Pipe'


def main():
    batch=SurfaceBatch('ship_freezer','ShipFreezer','CMU3DShipFreezerArt')
    art=Sources()
    art.frame(SRC,'freezerOff')
    batch.credit(SRC,art.metadata[SRC])
    def blocks(image,regions):
        parts=[]
        for label,l,t,r,b,low,high in regions:
            for x,y,x1,y1,crop in opaque_rects(image.crop((l,t,r,b))):
                parts.append(box(label,((l+x-16)/46,(16-t-y1)/46,low),((l+x1-16)/46,(16-t-y)/46,high),
                                 '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
        return parts
    def frame(state,i):
        parts=blocks(art.frame(SRC,state,0,i),[
            ('Back',0,0,32,8,0,.81),('Switch',0,8,12,15,0,.809),
            ('Gauge',12,8,25,15,0,.794),('Rim',25,8,30,15,0,.81),
            ('Housing',0,15,30,19,0,.806),('Loop',30,8,32,32,.32,.69),
            ('Rib',0,19,4,32,0,.8),('Left grille',4,19,13,32,0,.782),
            ('Fastener',13,19,19,32,0,.8),('Right grille',19,19,27,32,0,.782),
            ('Rib',27,19,30,32,0,.8)])
        return dict(parts=parts)
    states={}
    for state in ('freezerOff','freezerOn'):
        delays=next(e for e in art.metadata[SRC]['states'] if e['name']==state).get('delays',[[1]])[0]
        states[state]=dict(delays=delays,frames=[frame(state,i) for i in range(len(delays))])
    off=states['freezerOff']['frames'][0]['parts']
    panel=blocks(art.frame(SRC,'freezerPanelOpen'),[('Panel',0,0,32,32,.81,.829)])
    states['freezerPanelOpen']=dict(delays=[1],frames=[dict(parts=off+panel)])
    models=[dict(type='cmu3DModel',id=ID,label='Ship gas cooler',status='draft',referencePrototype=REF,
        sourcePrototypes=[REF],referenceRsi=SRC,referenceState='freezerOff',sourceDirections=1,
        sourceSpriteOffset='0,0',sourceSpriteRotates=True,placement='floor',parts=off,spriteStates=states,
        description='Inferred .81 housing and 46 pixels per tile inside the west handrail. Fixed stock casing and independent cardinal pipe. Saved state is the stock pre-power pose.')]
    for d in range(4):
        parts=blocks(art.frame(SRC,'pipe',d),[('Pipe',0,0,32,32,.8,.838)])
        models.append(dict(type='cmu3DModel',id=PIPE+str(d),label='Cooler connector '+str(d),
            status='draft',referencePrototype=REF,sourcePrototypes=[],referenceRsi=SRC,
            referenceState='pipe',sourceDirections=4,referenceDirection=d,parts=parts))
    batch.write(models)


if __name__=='__main__':
    main()

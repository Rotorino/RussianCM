"""Bush lab row and scanners. Power and scanner appearances remain stock-owned."""
from PIL import Image
from architecture_staged_batch import StagedBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_architecture_ship_mixers import shape,FOLDER
from author_ship_hulls import box

SCAN='CMUXRFScannerGovfor'
DISP='CMUChemDispenserEngineeringMedbay'
RESEARCH='CMUChemDispenserEngineeringResearch'
STIM='CMUStimmaster'
MACHINES={
    SCAN:('CMU3DShipLabScanner','reagent_analyzer','base',None),
    DISP:('CMU3DShipLabDispenser','dispenser','base','onlight'),
    STIM:('CMU3DShipLabStim','industry_dispenser','industry_mixer0_nopower','industry_mixer0_screen')
}


def scanner(batch,image):
    parts=[]
    for name,l,t,r,b,front in [('Cover',4,4,26,7,-.225),('Left',4,7,6,15,-.25),
            ('Optics',6,7,13,15,-.207),('Divider',13,7,14,15,-.25),
            ('Louvers',14,7,26,11,-.235),('Meter',14,11,26,15,-.216),
            ('Front',4,15,26,19,-.25),('Lower bay',4,19,15,27,-.265),
            ('Display',15,19,26,24,-.238),('Sample holder',26,12,30,21,-.142)]:
        for x,y,x1,y1,patch in opaque_rects(image.crop((l,t,r,b))):
            parts.append(box(name,((l+x-16)/32,front,(27-t-y1)/32),
                            ((l+x1-16)/32,.224 if l!=26 else .126,(27-t-y)/32),
                            '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XZ'))
    return parts


def dispenser(batch,image):
    result=[]
    for label,l,t,r,b,front in [('Lid',4,0,29,8,-.322),('Fascia',4,8,29,10,-.351),
            ('Control strip',4,10,21,11,-.351),('Screen',21,10,26,11,-.33),
            ('Rim',26,10,29,11,-.351),('Separator',4,11,29,13,-.351),
            ('Selectors',4,13,29,17,-.367),('Nozzles',4,17,29,20,-.354),
            ('Left column',4,20,6,24,-.354),('Tray',6,20,27,24,-.209),
            ('Right column',27,20,29,24,-.354),('Shelf',4,24,29,26,-.394),
            ('Skirt',4,26,29,32,-.355)]:
        result.append(box(label,((l-16)/32,front,(32-b)/20),((r-16)/32,.35,(32-t)/20),
                          '#FFFFFF',surface=batch.surface(image.crop((l,t,r,b))),surfaceAxis='XZ'))
    return result


def main():
    art=Sources()
    batch=StagedBatch('ship_lab','ShipLab','CMU3DShipLabArt')
    models=[]
    for ref,(name,file,base,screen) in MACHINES.items():
        src=FOLDER+file+'.rsi'
        shell=art.frame(src,base)
        meta=art.metadata[src]
        batch.credit(src,meta)
        states={}
        for entry in meta['states']:
            state=entry['name']
            if screen and state not in (base,screen):
                continue
            delays=entry.get('delays',[[1]])[0]
            frames=[]
            for i in range(len(delays)):
                image=art.frame(src,state,0,i)
                if state==screen:
                    image=Image.alpha_composite(shell,image)
                parts=scanner(batch,image) if ref==SCAN else dispenser(batch,image) if ref==DISP else shape(batch,image,True)
                if state==screen:
                    next(p for p in parts if p['label']=='Screen')['unshaded']=True
                frames.append(dict(parts=parts))
            states[state]=dict(delays=delays,frames=frames)
        note={SCAN:'Reinforced worktop support with inferred .489 depth, .043 inset optics and side sample holder.',
              DISP:'Inferred .744 deep case with a recessed .145 tray. The five status pixels alone are unshaded when lit.',
              STIM:'Same stock industrial shell and .73 inferred depth. The screen follows its own power owner.'}[ref]
        models.append(dict(type='cmu3DModel',id=name,label=name[9:],status='draft',description=note,
            referencePrototype=ref,sourcePrototypes=[ref,RESEARCH] if ref==DISP else [ref],sourceDirections=1,
            referenceRsi=src,referenceState=base,sourceSpriteOffset='0,0',useEntityRotation=ref==STIM,
            sourceSpriteRotates=ref!=SCAN,placement='surface' if ref==SCAN else 'floor',
            spriteStates=states,parts=states[base]['frames'][0]['parts']))
    batch.write(models)


if __name__=='__main__':
    main()

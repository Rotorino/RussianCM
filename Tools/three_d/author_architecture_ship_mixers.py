"""Two floor-standing ship machines with separate illuminated panels."""
from PIL import Image
from architecture_staged_batch import StagedBatch
from author_redux_coverage import Sources
from author_ship_hulls import box

UNITS={
    'RMCChemDispenserCorpsmanMedbay':('CMU3DShipMedbayDispenser','chem_master','mixer_empty','mixer_screen'),
    'RMCChemMasterIndustrial':('CMU3DShipIndustrialMixer','industry_dispenser','industry_mixer0_nopower','industry_mixer0_screen')
}
FOLDER='_RMC14/Structures/Machines/Science/'


def shape(batch,image,industrial):
    parts=[]
    def panel(name,left,top,right,bottom,front,back=.35):
        patch=image.crop((left,top,right,bottom))
        assert patch.getchannel('A').getextrema()==(255,255)
        parts.append(box(name,((left-16)/32,front,(32-bottom)/20),((right-16)/32,back,(32-top)/20),
                         '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XZ'))
    l,t,r,_=image.getbbox()
    split,x,y,x1,y1,b=(11,14,10,26,18,24) if industrial else (13,16,14,26,20,25)
    panel('Feed cover',l,t,split,y,-.311)
    panel('Fluted bay',l,y,split,y1+1,-.276)
    panel('Bay controls',l,y1+1,split,b,-.362)
    panel('Instrument hood',split,t,r,y,-.35)
    panel('Left rail',split,y,x,y1,-.35)
    panel('Screen',x,y,x1,y1,-.328)
    panel('Right rail',x1,y,r,y1,-.35)
    panel('Separator',split,y1,r,y1+1,-.35)
    panel('Tray left',split,y1+1,x,y1+3,-.35)
    panel('Tray',x,y1+1,x1,y1+3,-.281)
    panel('Tray right',x1,y1+1,r,y1+3,-.35)
    panel('Lip',split,y1+3,r,b,-.37)
    panel('Service base',l,b,r,32,-.38)
    return parts


def main():
    batch=StagedBatch('ship_mixers','ShipMixers','CMU3DShipMixerArt')
    art=Sources()
    models=[]
    for ref,(name,file,base,glow) in UNITS.items():
        src=FOLDER+file+'.rsi'
        shell=art.frame(src,base)
        batch.credit(src,art.metadata[src])
        industrial=file=='industry_dispenser'
        states={}
        for state in (base,glow):
            image=shell if state==base else Image.alpha_composite(shell,art.frame(src,glow))
            geometry=shape(batch,image,industrial)
            if state==glow:
                next(p for p in geometry if p['label']=='Screen')['unshaded']=True
            states[state]=dict(delays=[1],frames=[dict(parts=geometry)])
        models.append(dict(type='cmu3DModel',id=name,label='Industrial mixer' if industrial else 'Medbay dispenser',
            status='draft',referencePrototype=ref,sourcePrototypes=[ref],sourceDirections=1,
            referenceRsi=src,referenceState=base,sourceSpriteOffset='0,0',useEntityRotation=industrial,
            sourceSpriteRotates=True,placement='floor',spriteStates=states,parts=states[base]['frames'][0]['parts'],
            description='Inferred .73 tile deep floor case, recessed .022 glass and .069 tray. Powered layer follows the original owner.'))
    batch.write(models)


if __name__=='__main__':
    main()

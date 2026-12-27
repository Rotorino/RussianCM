"""Stock prints with the saved orientation and validated mounting targets."""
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_wall_posters import alpha_rectangles
from author_ship_hulls import box


def main():
    art=Sources()
    batch=SurfaceBatch('ship_posters','ShipPosters','CMU3DShipPosterArt')
    ref='CMPosterMissApril35'
    state='miss_april'
    src='_RMC14/Structures/Wallmounts/posters.rsi'
    image=art.frame(src,state)
    assert next(e for e in art.metadata[src]['states'] if e['name']==state)=={'name':state}
    assert set(image.getchannel('A').get_flattened_data())=={0,255}
    batch.credit(src,art.metadata[src])
    # The cabin skin lies .34125 from the saved pivot. Shift the print right
    # by .06 to clear the curved edge and leave .001 behind its paper backing.
    def paper(rect,a,b):
        l,t,r,bottom=rect
        return ((l-16)/32+.06,a,1.9+(16-bottom)/32),((r-16)/32+.06,b,1.9+(16-t)/32)
    parts=[box('Paper',*paper(rect,.33225,.34025),'#B8AD95') for rect in alpha_rectangles(image)]
    rect=image.getbbox()
    parts.append(box('Print',*paper(rect,.33025,.33225),'#FFFFFF',
                     surface=batch.surface(image.crop(rect)),surfaceAxis='XZ'))
    batch.write([dict(type='cmu3DModel',id='CMU3DShipPrint'+ref,status='draft',label=ref,
                      sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=src,referenceState=state,
                      sourceDirections=1,useEntityRotation=True,parts=parts,
                      description='Stock printed pixels and saved facing. Inferred .010 paper depth and 1.9 center height. Osprey interior skin at .34125 from saved pivot. Inferred .06 right adjustment clears the curved corner.',
                      sourceSpriteOffset='0,0',sourceSpriteRotates=True,
                      spriteStates={state:dict(delays=[1],frames=[dict(parts=parts)])})])


if __name__=='__main__':
    main()

"""Installed and loose disposal castings with their source artwork and bounded service channels."""
from copy import deepcopy

from PIL import Image, ImageFilter

from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from disposal_pipe_states import RSI, SOURCES, source_state


def casting(frame, anchored, batch):
    alpha = frame.getchannel('A')
    mask = alpha.point(lambda a: 255 if a else 0)
    projected = Image.new('RGBA', frame.size)
    parts = []
    # Tier the crown according to distance from the casting edge. Each region
    # keeps its full source RGBA, including the nearly transparent elbow pixels.
    bottom = -.50 if anchored else 0
    crown = -.006 if anchored else .44
    for width, drop in [(3,.13),(5,.055),(7,.018),(None,0)]:
        core = mask.filter(ImageFilter.MinFilter(width)) if width else Image.new('L',frame.size)
        ring = frame.copy()
        ring.putalpha(Image.frombytes('L',frame.size,bytes(
            a if m and not c else 0 for a,m,c in zip(alpha.get_flattened_data(),mask.get_flattened_data(),core.get_flattened_data()))))
        for l,t,r,b,crop in opaque_rects(ring):
            projected.paste(crop,(l,t))
            parts.append(box('cast pipe',(l/32-.5,.5-b/32,bottom),(r/32-.5,.5-t/32,crown-drop),
                             '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
        mask = core
    assert projected.getchannel('A').tobytes()==alpha.tobytes()
    assert all(a==b for a,b in zip(frame.get_flattened_data(),projected.get_flattened_data()) if a[3])
    rect = frame.getbbox()
    l,t,r,b = rect
    lo,hi = (l/32-.5,.5-b/32),(r/32-.5,.5-t/32)
    if anchored:
        parts.append(box('service channel bottom',(*lo,-.61),(*hi,-.58),'#242A2C'))
    assert len(parts)<=128
    return parts,dict(min=f'{lo[0]}, {lo[1]}',max=f'{hi[0]}, {hi[1]}')


def main():
    batch = SurfaceBatch('disposal','DisposalCastings','CMU3DDisposalCastArt')
    source,models = Sources(),[]
    for ref in ('DisposalPipe','DisposalBend','DisposalTrunk','DisposalRouter','DisposalRouterFlipped',
                'DisposalYJunction','DisposalTagger','DisposalPipeBroken'):
        for anchored in (True,False):
            state = source_state(SOURCES[ref],anchored)
            frame = source.frame(RSI,state)
            parts,opening = casting(frame,anchored,batch)
            base = ('CMU3D' if ref=='DisposalTagger' else 'CMU3DRedux')+ref
            model = dict(type='cmu3DModel',id=base+('' if anchored else 'Loose'),label=ref,status='draft',
                sourcePrototypes=[ref] if anchored else [],referencePrototype=ref,referenceRsi=RSI,
                referenceState=state,referenceDirection=0,sourceDirections=1,sourceSpriteOffset='0, 0',
                useEntityRotation=True,anchored=anchored,alternateAnchorModel=base+('Loose' if anchored else ''),
                parts=parts,spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
                description='Closed, stepped casting with the original source finish. Barrel relief and channel depth are inferred.')
            if anchored:
                model.update(floorOpening=opening,preserveSlabCladding=True)
            else:
                model['sourceSpriteRotates'] = True
            models.append(model)
    batch.credit(RSI,source.metadata[RSI])
    batch.write(models)


if __name__=='__main__':
    main()

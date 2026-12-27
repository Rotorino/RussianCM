"""Model the reinforced ore hopper and small supply crate from their source projections."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, FIXTURE_OUTPUT
from map_fixture_surfaces import FixtureSurfaces
from planet_placed_glb_check import placed_meshes

MODEL = bm.WORLD_SOURCE / 'cmu_map_storage_boxes.yml'
BOXES = (
    ('RMCOreBox', '_RMC14/Structures/Storage/orebox.rsi', ('orebox0',),
     (5,0,26,32), 14, 3, .69, .03),
    ('RMCCrateMini', '_RMC14/Structures/Storage/Crates/minicrate.rsi', ('base','closed'),
     (7,6,24,27), 15, 2, None, .012),
)


def model(pool, sources, uid, rsi, states, rect, split, rail, depth, recess):
    source = sources.frame(rsi, states[0]).copy()
    for state in states[1:]:
        source.alpha_composite(sources.frame(rsi,state))
    assert source.getbbox() == rect
    rebuilt = source.copy()
    rebuilt.paste((0,0,0,0), rect)
    left, top, right, bottom = rect
    height = (bottom-split)/32
    source_depth = depth is None
    if source_depth:
        # The oblique sprite projects the lid depth above the front wall.
        # Its bottom row fixes the front edge relative to the saved entity pivot.
        near = (16-bottom)/32
        depth = (split-top)/32
    else:
        near = -depth/2
    far = near+depth
    to_x = lambda x: (x-16)/32
    to_y = lambda y: far-(y-top)*depth/(split-top)
    to_z = lambda y: (bottom-y)/32
    color = lambda x,y: '#%02X%02X%02X' % source.getpixel((x,y))[:3]
    parts = [part('Case body',[to_x(left)+.006, near+recess, .025],
                  [to_x(right)-.006, far-.006, height-recess], color(left+1,split+2))]

    def patch(label, region, axis, lo, hi):
        crop = source.crop(region)
        assert crop.getchannel('A').getextrema() == (255,255)
        rebuilt.paste(crop,region[:2])
        surface = pool.crop(uid+label,source,region)
        if source_depth:
            # Move the print just ahead of its casting along the projection ray.
            # Equal southward and upward offsets leave the source pixel in place.
            lo = [lo[0], lo[1]-.00105, lo[2]+.00105]
            hi = [hi[0], hi[1]-.00105, hi[2]+.00105]
        parts.append(part(label,lo,hi,'#FFFFFF',surface=surface,surfaceAxis=axis))

    for name,x0,x1,raised in (('Left',left,left+rail,True),
                               ('Center',left+rail,right-rail,False),
                               ('Right',right-rail,right,True)):
        xmin,xmax=to_x(x0),to_x(x1)
        for tag,y0,y1,cap in (('Rear',top,top+2,True),
                               ('Panel',top+2,split-2,False),
                               ('Lip',split-2,split,True)):
            z = height if raised or cap else height-recess+.002
            lid_offset = height-z if source_depth else 0
            y_near, y_far = to_y(y1)+lid_offset, to_y(y0)+lid_offset
            parts.append(part(name+tag+' casting',[xmin,y_near,height-recess-.002],
                              [xmax,y_far,z],color(x0,y0)))
            print_top = z if source_depth else z+.001
            patch(name+tag+'Lid',(x0,y0,x1,y1),'XY',
                  [xmin,y_near,print_top-.001],[xmax,y_far,print_top])
        for tag,y0,y1 in (('Rim',split,split+2),('Face',split+2,bottom-2),('Foot',bottom-2,bottom)):
            front = near if raised or tag != 'Face' else near+recess-.001
            face_offset = near-front if source_depth else 0
            z_low, z_high = to_z(y1)+face_offset, to_z(y0)+face_offset
            parts.append(part(name+tag+' frame',[xmin,front,z_low],[xmax,near+recess+.001,z_high],
                              color(x0,y0)))
            print_front = front if source_depth else front-.001
            patch(name+tag+'Print',(x0,y0,x1,y1),'XZ',
                  [xmin,print_front,z_low],[xmax,print_front+.001,z_high])
    if source_depth:
        # The raised rails expose a thin face at each change in lid depth.
        # Paint both sides of that edge from the adjoining source rows.
        for row, x0, x1 in ((top+2,left+rail,right-rail),(split,left,right)):
            edge = to_y(row)-.003
            level = height+.003
            for title, paint_row, y0, y1, z0, z1 in (
                ('Lip top',row-1,edge,edge+.004,level-.00025,level),
                ('Lip front',row,edge-.00001,edge+.00002,level-recess-.001,level),
            ):
                start = x0
                for x in range(x0+1,x1+1):
                    if x < x1 and color(x,paint_row) == color(start,paint_row):
                        continue
                    parts.append(part(f'{title} {row} {start}',[to_x(start),y0,z0],
                                      [to_x(x),y1,z1],color(start,paint_row)))
                    start = x
    # Close the unseen rear and side rails. Their section follows the raised
    # front corners rather than duplicating the front label around the box.
    for x0,x1 in ((left,left+rail),(right-rail,right)):
        parts.append(part('Rear corner guard',[to_x(x0),far-.04,0],[to_x(x1),far,height],
                          color(x0+1,split+1)))
    assert rebuilt.tobytes()==source.tobytes()
    return dict(type='cmu3DModel',id='CMU3DMap'+uid,label=uid,status='draft',sourcePrototypes=[uid],
                referenceRsi=rsi,referenceState=states[0],parts=parts,
                description='Recessed lid within raised edge rails and an independently framed front. See SOURCES_MAP_STORAGE_BOXES.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('StorageBoxes',38601,38699,check)
    sources=Sources()
    entries=[model(pool,sources,*spec) for spec in BOXES]
    pool.finish()
    export_batch(MODEL,'author_map_storage_boxes.py',entries,check)
    closed = sources.frame(BOXES[1][1], 'base').copy()
    closed.alpha_composite(sources.frame(BOXES[1][1], 'closed'))
    rows, cols = np.indices((32,32))
    rays = np.c_[(cols.ravel()-15.5)/32,(rows.ravel()-15.5)/32]
    roots, trace = placed_meshes(FIXTURE_OUTPUT/'CMU3DMapRMCCrateMini.glb', standalone=True)
    expected = np.asarray(closed)
    painted = expected[:,:,3] > 0
    # Include saved pixel-grid offsets on opposite sides of the raised rail edges.
    for phase in ((0,0), (.416,.4704), (-.43296,-.499936)):
        samples = rays + (np.asarray(phase)+.00001)/32
        actual = trace(roots[None], samples, highest=True, oblique=True, srgb_factors=True)[1].reshape(expected.shape)
        assert np.array_equal(actual[:,:,3], expected[:,:,3]), f'Closed crate silhouette differs at {phase}'
        assert np.array_equal(actual[painted], expected[painted]), f'Closed crate colors differ at {phase}'

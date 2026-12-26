"""Directional diner stools, swivel chairs and the RT01 family of cabin seats."""
from hashlib import sha256
import yaml
import build_models as bm
from author_redux_coverage import part, serialize, Sources

CHAIR = 'CMU14/Structures/CM13/chairs.rsi'
CABIN = 'CMU14/Vehicles/RT01/seats.rsi'
WORLD_FILE = 'cmu_map_colony_seat_finishes.yml'
VARIANTS = (('', ''), ('Alt', 'alt_'), ('Alt2', 'alt2_'), ('Alt3', 'alt3_'))
SIDES = ('South', 'North', 'East', 'West', 'SouthEast', 'SouthWest', 'NorthEast', 'NorthWest')


def color(image, y, x=15):
    r, g, b, a = image.getpixel((x, y))
    assert a == 255
    return f'#{r:02X}{g:02X}{b:02X}'


def diner(image):
    # Chrome flared pedestal, dark spindle and two cushion bands.
    rows = [
        ('Foot', .17, 0, .035, 29), ('Foot fillet', .145, .035, .063, 28),
        ('Collar', .078, .063, .096, 23), ('Post', .05, .096, .45, 24),
        ('Bell', .11, .45, .49, 22), ('Trim', .19, .49, .515, 21),
        ('Skirt', .2, .515, .57, 19), ('Piping', .2, .57, .585, 18),
        ('Seat', .1875, .585, .625, 15)]
    return [part(label, [-r,-r,z], [r,r,top], color(image,y), 'CylinderZ')
            for label,r,z,top,y in rows]


def stool(image, narrow):
    w = (image.getbbox()[2] - image.getbbox()[0]) / 64
    d = w * .9
    metal, trim, pad = (18, 24, 21) if narrow else (15, 23, 20)
    result = []
    for x in (-w+.018, w-.063):
        for y in (-d+.018, d-.063):
            result.append(part('Leg', [x,y,0], [x+.045,y+.045,.365], color(image,metal)))
    result.extend([part('Frame', [-w,-d,.365], [w,d,.411], color(image,metal)),
                   part('Binding', [-w,-d,.411], [w,d,.431], color(image,trim)),
                   part('Pad', [-w+.012,-d+.012,.431], [w-.012,d-.012,.485], color(image,pad))])
    return result


def chair(image, swivel, crop):
    w = (image.getbbox()[2] - image.getbbox()[0]) / 64
    frame = color(image, 25)
    pieces = []
    if swivel:
        pieces.extend([part('Foot', [-.16,-.16,0], [.16,.16,.055], color(image,28), 'CylinderZ'),
                       part('Spindle', [-.049,-.049,.055], [.049,.049,.398], frame, 'CylinderZ')])
    else:
        pieces.extend([part('Plinth', [-w,-.27,0], [w,.27,.09], color(image,29)),
                       part('Base', [-w*.9,-.235,.09], [w*.9,.25,.398], color(image,28))])
    pieces.extend([part('Seat frame', [-w,-.27,.398], [w,.27,.465], frame),
                   part('Cushion', [-w*.82,-.25,.465], [w*.82,.136,.54], color(image,21)),
                   part('Seat finish', [-w*.82,-.25,.54], [w*.82,.136,.543], '#FFFFFF',
                        surface=crop(image,(11,19,20,24)),surfaceAxis='XY'),
                   part('Back shell', [-w*.91,.194,.465], [w*.91,.267,1.09], color(image,17))])
    for x in (-w, w*.82):
        pieces.append(part('Side bolster', [x,-.25,.465], [x+w*.18,.136,.609], frame))
    for i,(lo,hi) in enumerate([(14,18),(10,14),(6,10)]):
        z=.49+i*.195
        pieces.append(part('Back cushion', [-w*.81,.14,z], [w*.81,.194,z+.186], color(image,lo+1)))
        pieces.append(part('Upholstery', [-w*.81,.137,z], [w*.81,.14,z+.186], '#FFFFFF',
                           surface=crop(image,(10,lo,21,hi)),surfaceAxis='XZ'))
    return pieces


def build():
    src = Sources()
    root = bm.ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/ColonySeatFinishes'
    root.mkdir(parents=True,exist_ok=True)
    surfaces = {}

    def crop(image, rect):
        sample = image.crop(rect)
        assert sample.getchannel('A').getextrema() == (255,255)
        uid = 'CMU3DSeatFinish' + sha256(bytes(sample.size)+sample.tobytes()).hexdigest()[:20]
        if uid not in surfaces:
            sample.save(root/(uid+'.png'))
            surfaces[uid] = dict(type='cmu3DSurface', id=uid, atlasIndex=53683+len(surfaces),
                                 texture=f'/Textures/CMU14/ThreeD/ColonySeatFinishes/{uid}.png')
        return uid

    definitions = [('Navy', CHAIR, 'comfychair_bdark', ['CMUChairComfyBlueDark']),
                   ('Red', '_RMC14/Structures/Furniture/chairs.rsi', 'stool_red', ['RMCStoolRed']),
                   ('Square', 'Structures/Furniture/chairs.rsi', 'stool', ['Stool'])]
    for suffix, prefix in VARIANTS:
        definitions.append(('Cabin'+suffix, CABIN, prefix+'vehicle_seat',
                            ['CMUVehicleSeatComfy'+suffix,'CMUVehicleSeatDriver'+suffix]))
    models = []
    for label, rsi, state, owners in definitions:
        image = src.frame(rsi,state)
        count = next(v for v in src.metadata[rsi]['states'] if v['name']==state).get('directions',1)
        assert count == (1 if label=='Red' else 4)
        parts = stool(image, label=='Red') if label in ('Red','Square') else chair(image,label=='Navy',crop)
        models.append(dict(type='cmu3DModel',id='CMU3DColonySeat'+label,label=owners[0],status='draft',
                           sourcePrototypes=owners,referenceRsi=rsi,referenceState=state,sourceDirections=count,
                           description='Upholstery and hardware sampled from the source. Depth and heights inferred.',
                           parts=parts))
    names = ['CMU3DColonyDiner'+side for side in SIDES]
    for d, name in enumerate(names):
        # This eight-way state switches upholstery colors. Rotation alone loses the selected color.
        image = src.frame(CHAIR,'stool_diner',d)
        models.append(dict(type='cmu3DModel',id=name,label='Diner stool '+SIDES[d],status='draft',
                           sourcePrototypes=['CMUChairComfyStool'] if d==0 else [],
                           referencePrototype='CMUChairComfyStool',referenceRsi=CHAIR,referenceState='stool_diner',
                           referenceDirection=d,sourceDirections=8,directionalModels=names,
                           description='Cylindrical pedestal with the selected directional seat fabric.',
                           parts=diner(image)))
    credits = [f"{path}: {meta['license']}. {meta['copyright']}" for path,meta in sorted(src.metadata.items())]
    (root/'LICENSE.txt').write_text('\n'.join(credits)+'\n',encoding='utf-8')
    entries = serialize(models) + list(surfaces.values())
    (bm.WORLD_SOURCE/WORLD_FILE).write_text(yaml.safe_dump(entries,sort_keys=False,width=110),encoding='utf-8')


if __name__ == '__main__':
    build()

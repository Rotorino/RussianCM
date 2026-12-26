"""Replay the stock Almayer camera against the three Bush overrides without editing its owner."""
import argparse
from pathlib import Path
import build_models as bm
from architecture_colmartech_context import build


def candidate(out):
    out.mkdir(exist_ok=True,parents=True)
    source=bm.WORLD_SOURCE/'cmu_map_surveillance_camera.yml'
    target=out/'cmu_map_surveillance_camera.yml'
    raw=source.read_bytes()
    ending=b'\r\n' if b'\r\n' in raw else b'\n'
    anchor=b'  - RMCSurveillanceCameraAlmayer'+ending
    assert raw.count(anchor)==1 and b'CMUSurveillanceCameraBush' not in raw
    target.write_bytes(raw.replace(anchor,anchor+b'  - CMUSurveillanceCameraBush'+ending))
    return target.resolve()


def replay(out):
    source=candidate(out)
    extra=['colony_architecture_railings','cmu_map_semiotic_plates','garrison_tube_lights','garrison_utilities']
    def fixed(defaults):
        d=defaults['CMUSurveillanceCameraBush']
        assert d['SurveillanceCameraVisuals']['sprites']['InUse']=='camera1'
        d['Sprite']['layers'][0]['state']='camera1'
    build(out,str(source),'architecture-ship-mounted.json',extra)
    build(out/'fixed',str(source),'architecture-ship-mounted.json',extra,pose_setup=fixed)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    out=parser.parse_args().out
    replay(out)

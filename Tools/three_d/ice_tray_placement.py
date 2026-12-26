"""Preserve the offset between rows while seating each one-tile tray between its neighbors."""
import math


def align_tray(instance, transforms):
    from scene import finite_vector

    local = transforms.local(instance['id'])
    parent = transforms.records.get(local.get('parent'))
    if not parent or 'MapGrid' not in parent['components'] or instance.get('materialOffset'):
        return
    yaw = instance['yaw']
    if abs(math.remainder(yaw-transforms.resolve(local['parent'])[2],math.tau)) > 1e-7:
        return
    x,_ = finite_vector(local.get('pos','0,0'))
    dx = math.floor(x)+.5-x
    if 0 < abs(dx) <= .04:
        instance['materialOffset'] = [dx*math.cos(yaw),dx*math.sin(yaw)]

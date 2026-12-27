# CMU14 - saved fixture artwork and contact validation.
"""Stock APC map initialization before dynamic network load is available."""

ART='Structures/Wallmounts/apc.rsi'
OWNERS=('APCHyperCapacity','APCBasic','BaseAPC')
IDS=tuple('CMU3DMapStockApc'+d for d in ('South','North','East','West'))
STATES=('base','panel','display-full','display-lack','display-charging','display-remote','display-tripped',
        'emag-unlit','channel-on','channel-tripped','channel-disconnected')
LAYERS=[dict(state='base'),
        dict(state='panel',visible=False,map=['enum.WiresVisualLayers.MaintenancePanel']),
        dict(state='display-charging',shader='unshaded',map=['enum.ApcVisualLayers.ChargeState']),
        dict(state='channel-on',shader='unshaded',map=['enum.ApcVisualLayers.Equipment'],visible=False)]


def initial_display(sprite,defaults,saved):
    if (set(saved)-{'Transform'} or sprite.get('sprite')!=ART or sprite.get('layers')!=LAYERS or
            defaults.get('ApcVisuals')!=dict(type='ApcVisuals') or
            defaults.get('WiresPanel')!=dict(type='WiresPanel') or
            defaults.get('Apc')!=dict(type='Apc',voltage='Apc')):
        return None
    battery=defaults.get('Battery',{})
    charge=battery.get('startingCharge')
    capacity=battery.get('maxCharge')
    if capacity in (50000,200000) and charge in (0,capacity):
        return 'display-full' if charge else 'display-lack'
    return None

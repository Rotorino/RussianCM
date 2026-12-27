"""The powered lamp is painted over the equipment body by GenericVisualizer."""
RACK_RSI = '_RMC14/Structures/Machines/AIStuff/telecommunication.rsi'
SENSOR_RSI = '_RMC14/Structures/almayer_props.rsi'
TELECOM = {
    'OSServerBox': (RACK_RSI,'WY_server_off','WY_server_on'),
    'Hub': (RACK_RSI,'hub_off','hub'),
    'Broadcaster': (RACK_RSI,'broadcaster_off','broadcaster'),
    'Relay': (RACK_RSI,'relay_off','relay'),
    'SensorComputer3': (SENSOR_RSI,'sensor_comp3_off','sensor_comp3'),
    'BlackBox': (RACK_RSI,'blackbox',None),
}
MODELS = {'CMU3DMapTelecom'+name:values for name,values in TELECOM.items()}
AI_RSI = '_RMC14/Structures/Machines/AIStuff/aicoremachinery.rsi'
AI_CABINETS = {
    'Processor': (AI_RSI, 'processor_off', 'processor'),
    'Bioscan': (AI_RSI, 'bio_processor_off', 'bio_processor'),
    'Hermes': (AI_RSI, 'apollo_processor_off', 'apollo_processor'),
    'Substrate': (AI_RSI, 'substrate_off', 'substrate'),
    'CPU': (AI_RSI, 'cpu_off', 'cpu'),
    'WhiteSensor': ('_RMC14/Structures/hybrisa_computer_props.rsi', 'sensor_comp1_off', 'sensor_comp1'),
}
MODELS.update({'CMU3DMapAI' + name: values for name, values in AI_CABINETS.items()})
# CMU14 - objective processor uses the same power overlay.
MODELS['CMU3DMapObjectiveCPU'] = AI_CABINETS['CPU']
POWER_LAYER = 'enum.PowerDeviceVisualLayers.Powered'


def snapshot(model,defaults,saved,layers):
    """Inspect the serialized layers before the server updates power appearance."""
    rsi,off,on = MODELS[model['id']]
    if (model.get('referenceRsi') != rsi or len(layers)!=2 or layers[0]!={'state':off} or
            not isinstance(layers[1],dict) or set(layers[1])-{'state','map','visible'} or
            layers[1].get('state')!=on or layers[1].get('map')!=[POWER_LAYER] or
            type(layers[1].get('visible',True)) is not bool or
            {'ApcPowerReceiver','RMCPowerReceiver','GenericVisualizer'}.intersection(saved)):
        return None
    visuals = defaults.get('GenericVisualizer',{}).get('visuals',{})
    transform = visuals.get('enum.PowerDeviceVisuals.Powered',{}).get(POWER_LAYER)
    if transform != {True:{'visible':True},False:{'visible':False}}:
        return None
    return {'state':on if layers[1].get('visible',True) else off}

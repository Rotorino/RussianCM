"""Five-layer stock workstation appearances."""
RSI = 'Structures/Machines/computers.rsi'
WORKSTATIONS = {('aiupload', 'generic_keys'): ['StationAiUploadComputer'],
 ('alert-0', 'atmos_key'): ['ComputerAlert'],
 ('allocate', 'generic_keys'): ['ComputerFundingAllocation'],
 ('artifact', 'tech_key'): ['ComputerAnalysisConsole'],
 ('bounty', 'tech_key'): ['ComputerCargoBounty'],
 ('cameras', 'tech_key'): ['ComputerSurveillanceCameraMonitor',
                           'ComputerSurveillanceWirelessCameraMonitor'],
 ('comm', 'generic_keys'): ['ComputerComms'],
 ('comm_syndie', 'syndie_key'): ['SyndicateComputerComms'],
 ('crew', 'med_key'): ['ComputerCrewMonitoring'],
 ('dna', 'generic_keys'): ['ComputerCloningConsole'],
 ('generic', 'generic_keys'): ['BaseComputer',
                               'BaseComputerAiAccess',
                               'ComputerEmergencyShuttle',
                               'ComputerStationRecords',
                               'computerBodyScanner'],
 ('id', 'id_key'): ['ComputerId'],
 ('medcomp', 'med_key'): ['ComputerMedicalRecords'],
 ('mining', 'tech_key'): ['ComputerSalvageExpedition'],
 ('power_monitor', 'power_key'): ['ComputerPowerMonitoring'],
 ('rdcomp', 'rd_key'): ['ComputerResearchAndDevelopment'],
 ('request', 'generic_keys'): ['ComputerCargoOrders'],
 ('request-eng', 'generic_keys'): ['ComputerCargoOrdersEngineering'],
 ('request-med', 'generic_keys'): ['ComputerCargoOrdersMedical'],
 ('request-sci', 'generic_keys'): ['ComputerCargoOrdersScience'],
 ('request-sec', 'generic_keys'): ['ComputerCargoOrdersSecurity'],
 ('request-srv', 'generic_keys'): ['ComputerCargoOrdersService'],
 ('robot', 'rd_key'): ['ComputerRoboticsControl'],
 ('salvjob', 'generic_keys'): ['ComputerSalvageJobBoard'],
 ('service', 'service_keys'): ['ComputerMassMedia'],
 ('shuttle', 'generic_keys'): ['ComputerShuttle', 'ComputerShuttleCargo'],
 ('solar_screen', 'generic_keys'): ['ComputerRadar', 'ComputerSolarControl'],
 ('syndishuttle', 'syndie_key'): ['ComputerShuttleSyndie'],
 ('tank', 'atmos_key'): ['ComputerAtmosMonitoring'],
 ('transfer', 'generic_keys'): ['ComputerPalletConsole']}

PANEL = 'enum.WiresVisualLayers.MaintenancePanel'
LAYER_MAPS = ('computerLayerBody', 'computerLayerKeyboard', 'computerLayerScreen', 'computerLayerKeys', PANEL)
BINDINGS = {owner:pair for pair, owners in WORKSTATIONS.items() for owner in owners}


def snapshot(model, defaults, saved, layers):
    """Preview the pristine workstation with the maintenance cover closed, before live power updates."""
    owner = model.get('referencePrototype')
    pair = BINDINGS.get(owner)
    if (not pair or model.get('referenceRsi') != RSI or model.get('referenceState') != pair[0] or
            {'WiresPanel', 'WiresVisuals', 'GenericVisualizer', 'Computer', 'ApcPowerReceiver'}.intersection(saved)):
        return None
    states = ('computer', 'generic_keyboard', *pair, 'generic_panel_open')
    if (layers != [dict(map=[key], state=state) for key, state in zip(LAYER_MAPS, states)] or
            defaults.get('WiresVisuals', {}).get('visibleWhenClosed', False) is not False or
            'WiresVisuals' not in defaults or 'WiresPanel' not in defaults or
            defaults['WiresPanel'].get('open', False) is not False):
        return None
    dark_keys = {'visible':True} if owner == 'ComputerSalvageExpedition' else {'visible':True, 'shader':'shaded'}
    power = defaults.get('GenericVisualizer', {}).get('visuals', {}).get('enum.ComputerVisuals.Powered')
    lit = {'visible':True, 'shader':'unshaded'}
    if power != {'computerLayerScreen':{True:lit, False:{'visible':False}},
                 'computerLayerKeys':{True:lit, False:dark_keys}}:
        return None
    return pair[0]

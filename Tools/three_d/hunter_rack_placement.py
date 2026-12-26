"""Resolve the saved Hunter deck and hull supports used by fitted furniture."""
FLOOR = 'CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile2South'
SIDES = {'CMU3DHunterTrophyRackBottomLeft','CMU3DHunterTrophyRackBottomRight'}
SHUTTLE_DESK = 'CMU3DHunterShuttleDesk'
SHUTTLE_DECK = 'CMUYautjaStructureHunterFloorsHunterTile2West'
BED_DECK = 'CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile6North'
OFFSET_BEDS = {'CMU3DHunterOffsetBedEast', 'CMU3DHunterOffsetBedWest'}
PLINTH = 'CMU3DGalleryCMUHunterShipPlacedCMUYautjaStructureSarcophagusAncientCoffinBaseSouthOffset15x1'
HULL = 'CMUHunterShipWallTurfClosedWallHuntershipHunterBase'
SIDE_MONITORS = {'CMU3DHunterSideMonitorEast':1,'CMU3DHunterSideMonitorWest':-1}
SCREEN_MODELS = {'CMU3DHunterHullSupplyTerminal','CMU3DHunterHullSmallMonitor','CMU3DHunterLowerOverwatch',*SIDE_MONITORS}
SCREEN_HULLS = {HULL,'CMUHunterShipWallTurfClosedWallHuntershipInnerhullHunterBase',
                'CMUHunterShipWallTurfClosedWallHuntershipReinforcedHunterBase'}


def hull_locations(instances,records,prototypes):
    result=set()
    for e in instances:
        if e['prototype'] not in prototypes or not e.get('modelId') or e.get('matchKind')!='exact':
            continue
        transform=records[e['id']]['components']['Transform']
        if transform.get('anchored') is not False:
            result.add((transform.get('parent'),*e['position']))
    return result


GLASS='CMUHunterShipObjStructureWindowReinforcedToughenedRwindowEast'
GLASS_SCREEN='CMU3DHunterGroupMonitor7x23'


def resolve_transformer_mounts(instances, records):
    targets=[e for e in instances if e.get('modelId')=='CMU3DHunterPowerTransformer']
    vents=[e for e in instances if (e.get('modelId') or '').startswith('CMU3DHunterGeneratorVent')]
    if not targets and not vents:
        return
    prefix='CMUHunterShipObjStructureShuttleEngine'
    hosts={(e['prototype'],records[e['id']]['components']['Transform']['parent'],*e['position'])
           for e in instances if e['prototype'] in (prefix+'HeaterHeaterSouth',prefix+'RouterRouterSouth')
           and e.get('matchKind')=='exact' and records[e['id']]['components']['Transform'].get('anchored') is not False}
    for e in targets:
        x,y,z=e['position']
        parent=records[e['id']]['components']['Transform']['parent']
        if not all(any((prefix+ref,parent,x+col,y+dy,z) in hosts for col in (0,1))
                   for ref,dy in (('HeaterHeaterSouth',0),('RouterRouterSouth',1))):
            e.update(baseModelId=e['modelId'],modelId=None,matchKind='unmapped',
                     unsupportedState='Transformer lacks its forward heater or rear router support')
    casings={(records[e['id']]['components']['Transform']['parent'],*e['position']) for e in targets if e.get('modelId')}
    for e in vents:
        x,y,z=e['position']
        parent=records[e['id']]['components']['Transform']['parent']
        model=e['modelId']
        if 'Forward' in model:
            supported=(prefix+'RouterRouterSouth',parent,x,y-1,z) in hosts
        else:
            supported=(parent,x-(1 if model.endswith('Right') else 0),y,z) in casings
        if not supported:
            e.update(baseModelId=model,modelId=None,matchKind='unmapped',
                     unsupportedState='Generator vent lacks its saved machinery support')


def fit_bay_glass(instances, records, library):
    prefix = 'CMU3DHunterRedGlass'
    panes = {prefix+side for side in ('South','East','West')}
    if not any(e.get('modelId') in panes for e in instances):
        return
    router = 'CMUHunterShipObjStructureShuttleEngineRouterRouterSouth'
    cables = {'CMUHunterShipPlacedCableTerminalTermSouthOffset'+dx for dx in ('3x0','Neg3x0')}
    cells = {}
    for e in instances:
        model = e.get('modelId')
        if e.get('matchKind') != 'exact' or not model:
            continue
        if e['prototype'] != router and e['prototype'] not in cables and model not in panes:
            continue
        t = records[e['id']]['components']['Transform']
        if t.get('anchored') is False:
            continue
        cell = (t.get('parent'), *e['position'])
        cells.setdefault(cell, {})[model if model in panes else e['prototype']] = e
    for cell in cells.values():
        if router not in cell or prefix+'South' not in cell:
            continue
        sides = cell.keys() & {prefix+'East', prefix+'West'}
        wires = cell.keys() & cables
        if len(sides) + len(wires) != 1:
            continue
        suffix = 'CableBay' if wires else 'OxygenBay'
        keys = cell.keys() & panes
        if all(key+suffix in library for key in keys):
            for key in keys:
                cell[key]['modelId'] = key+suffix


def fit_power_arrows(instances, records, library):
    base = 'CMU3DHunterLightCMUHunterShipPlacedObjEffectHunterRuneStripesArrowStripesArrowNorthOffset'
    targets = {base+'3xNeg4':'CMU3DHunterCableNorthOffset3x0',
               base+'Neg2xNeg4':'CMU3DHunterCableNorthOffsetNeg3x0'}
    arrows = [e for e in instances if e.get('matchKind')=='exact' and e.get('modelId') in targets]
    if not arrows:
        return
    def location(e):
        return records[e['id']]['components']['Transform'].get('parent'), tuple(e['position'])
    cables = {(e['modelId'],location(e)) for e in instances
              if e.get('matchKind')=='exact' and e.get('modelId') in targets.values()
              and records[e['id']]['components']['Transform'].get('anchored') is not False}
    for e in arrows:
        original=e['modelId']
        if original+'OnSocket' in library and (targets[original],location(e)) in cables:
            e['modelId']=original+'OnSocket'


def resolve_screen_mounts(instances,records,library):
    screens=[e for e in instances if e.get('modelId') in SCREEN_MODELS or
             (e.get('modelId') or '').startswith(('CMU3DHunterPodControl','CMU3DHunterGroupMonitor','CMU3DHunterGroupTerminal','CMU3DHunterCrewHull','CMU3DHunterSideTerminal'))]
    if not screens:
        return
    walls=hull_locations(instances,records,SCREEN_HULLS)
    panes=hull_locations(instances,records,{GLASS}) if GLASS_SCREEN+'Glass' in library else set()
    for e in screens:
        x,y,z=e['position']
        hx=x+{'CMU3DHunterGroupMonitorNeg16x23':-1,'CMU3DHunterCrewHull26x27':1}.get(e['modelId'],0)
        hy = y+1
        if e['modelId'] in SIDE_MONITORS:
            hx,hy = x+SIDE_MONITORS[e['modelId']],y
        elif e['modelId'].startswith('CMU3DHunterPodControl') and e['modelId'].endswith('x0'):
            hx,hy = x+(-1 if 'Neg' in e['modelId'] else 1),y
        elif e['modelId'].startswith('CMU3DHunterSideTerminal'):
            hx,hy = x+(1 if e['modelId'].startswith('CMU3DHunterSideTerminalEast') else -1),y
        if (records[e['id']]['components']['Transform'].get('parent'),hx,hy,z) not in walls:
            e.update(baseModelId=e['modelId'],modelId=None,matchKind='unmapped',
                     unsupportedState='Hunter screen has no matching hull panel at its saved mount')
        elif e['modelId']==GLASS_SCREEN and (records[e['id']]['components']['Transform'].get('parent'),x,y,z) in panes:
            e['modelId']=GLASS_SCREEN+'Glass'


def fit_plinth_corner(instances,records,library):
    fitted = PLINTH+'HullCorner'
    if fitted not in library:
        return
    plinths=[e for e in instances if e.get('modelId')==PLINTH and e.get('matchKind')=='exact']
    if not plinths:
        return
    walls=hull_locations(instances,records,{HULL})
    for e in plinths:
        x,y,z=e['position']
        if (records[e['id']]['components']['Transform'].get('parent'),x-1,y-1,z) in walls:
            e['modelId']=fitted


def fit_globe_feet(instances,records,library):
    base = 'CMU3DHunterExhibitGlobeSouth'
    prefix = 'CMUHunterShipPlacedObjStructurePropIceColonyTigerRug'
    globes = [e for e in instances if e.get('modelId')==base and e.get('matchKind')=='exact']
    if not globes:
        return
    hides = {(records[e['id']]['components']['Transform']['parent'],*e['position'],e['prototype'])
             for e in instances if e['prototype'].startswith(prefix) and e.get('matchKind')=='exact' and
             e.get('modelId') and records[e['id']]['components']['Transform'].get('anchored') is not False}
    for e in globes:
        parent=records[e['id']]['components']['Transform']['parent']
        x,y,z=e['position']
        left=(parent,x-1,y,z,prefix+'PlainNorthOffset22x12') in hides
        white=(parent,x-1,y,z,prefix+'WhiteWestOffset13x7') in hides
        right=(parent,x+1,y,z,prefix+'PlainWestOffsetNeg7x13') in hides
        if right and (left or white):
            continue
        suffix=('EastPlain' if right else 'WestPair' if left and white else
                'WestPlain' if left else 'WestWhite' if white else '')
        if suffix and base+suffix in library:
            e['modelId']=base+suffix


def fit_ship_terminal_backs(instances,records,library):
    towers=[e for e in instances if e.get('matchKind')=='exact' and e.get('modelId')=='CMU3DShipTechweb']
    if towers:
        supports={(records[e['id']]['components']['Transform']['parent'],*e['position'],e['modelId'])
                  for e in instances if e.get('modelId') in ('CMU3DAlmayerAnimatedAIWall','CMU3DMetalCatwalk')
                  and e.get('matchKind')=='exact' and records[e['id']]['components']['Transform'].get('anchored') is not False}
        for e in towers:
            x,y,z=e['position']
            parent=records[e['id']]['components']['Transform']['parent']
            grate=(parent,x,y,z,'CMU3DMetalCatwalk') in supports
            wall=(parent,x,y+.5,z,'CMU3DAlmayerAnimatedAIWall') in supports
            suffix='Grate' if grate else 'AIWall'
            if grate!=wall and e['modelId']+suffix in library:
                e['modelId']+=suffix
    candidates={'CMU3DShipSupplySouth':('CMWallMetalAlmayer',0),
                'CMU3DShipStockTerminalIntelWest':('CMWallMetalAlmayer',1),
                'CMU3DShipStockTerminalStockSouth':('CMWallReinforcedAlmayer',0)}
    units=[e for e in instances if e.get('matchKind')=='exact' and e.get('modelId') in candidates]
    if not units:
        return
    walls={(records[e['id']]['components']['Transform']['parent'],*e['position'],e['prototype'])
           for e in instances if e.get('modelId')=='CMU3DMetalAlmayerStructuralWall' and e.get('matchKind')=='exact'
           and records[e['id']]['components']['Transform'].get('anchored') is not False}
    for e in units:
        wall,dx=candidates[e['modelId']]
        x,y,z=e['position']
        parent=records[e['id']]['components']['Transform']['parent']
        if e['modelId']=='CMU3DShipSupplySouth':
            y=round(y+.3,6)
        if (parent,x+dx,y,z,wall) in walls and e['modelId']+'Wall' in library:
            e['modelId']+='Wall'


def fit_rack_feet(instances,records,library):
    fit_ship_terminal_backs(instances,records,library)
    fit_globe_feet(instances,records,library)
    deck_by_model = {**dict.fromkeys(SIDES,FLOOR), **dict.fromkeys(OFFSET_BEDS,BED_DECK), SHUTTLE_DESK:SHUTTLE_DECK,
                     'CMU3DShipColMarTechMedical':'CMMedilinkSupplyPort',
                     'CMU3DShipColMarTechWardrobe':'RMCCarpetBeige1',
                     'CMU3DHunterBookcase':'CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile5East',
                     'CMU3DHunterBurialCase':BED_DECK,
                     'CMU3DHunterStorageClosetDouble0x0':'CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile6South',
                     'CMU3DHunterTankFuel':'CMUHunterShipObjStructureWindowReinforcedToughenedRwindowSouth',
                     'CMU3DHunterApplianceCMAutolatheAutolatheSouth':'CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterGrateAlphaSouth',
                     'CMU3DHunterApplianceRecyclerGrinderSouthOffsetNeg2x3':'CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterGrateNorth',
                     'CMU3DHunterTankWater':'CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterGrateAlphaSouth',
                     'CMU3DHunterExhibitVatSouth':'CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterGrateAlphaSouth',
                     'CMU3DHunterOxygenOffset':'CMUHunterShipPlacedGasPortMapConnectorNorth',
                     'CMU3DHunterRefrigerator':'CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterGrateNorth'}
    for entry in instances:
        model=entry.get('modelId') or ''
        if model.startswith('CMU3DHunterKitchen'):
            deck_by_model[model]='CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterGrateNorth'
    sides=[e for e in instances if e.get('matchKind')=='exact' and e.get('modelId') in deck_by_model]
    if not sides:
        return
    def location(e):
        return records[e['id']]['components']['Transform']['parent'],tuple(e['position'])
    cold_tile='CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile5East'
    decks=set(deck_by_model.values())|{cold_tile}
    floors={(e['prototype'],location(e)) for e in instances if e['prototype'] in decks and e.get('matchKind')=='exact'
            and (e['prototype'] not in {'CMUHunterShipPlacedGasPortMapConnectorNorth','CMMedilinkSupplyPort','RMCCarpetBeige1'} or
                 records[e['id']]['components']['Transform'].get('anchored') is not False)}
    for e in sides:
        fitted=e['modelId']+'RaisedDeck'
        deck=deck_by_model[e['modelId']]
        if e['modelId']=='CMU3DHunterStorageClosetDouble0x0' and (cold_tile,location(e)) in floors:
            deck=cold_tile
        if e['modelId']=='CMU3DHunterTankFuel':
            fitted=e['modelId']+'Window'
        if e['modelId']=='CMU3DShipColMarTechMedical':
            parent,(x,y,z)=location(e)
            inset=e['modelId']+'Inset'
            port=(parent,(round(x+.15,6),round(y-.25,6),z))
            if (deck,port) in floors and inset in library and records[e['id']]['components']['Transform'].get('anchored') is False:
                e['modelId']=inset
                continue
        if (deck,location(e)) in floors and fitted in library:
            e['modelId']=fitted

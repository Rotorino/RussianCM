"""Fit overlapping loose sheets, vests and cartons to their source-ordered supports."""
from collections import Counter, defaultdict
import math

from crate_lid_placement import overlap
from cut_flower_placement import source_order
from placement import map_allocation_order, vector
from sprite_states import SPECIALIST_AID_CASES

AID_CASE_PEERS = {'CMU3DMapFirstAidCase', 'CMU3DCMAdvFirstAidKitMedicalSmallCloud',
                  'CMU3DCMFirstAidO2KitMedicalSmallCloud', 'CMU3DPortableDefibrillator',
                  'CMU3DRMCBoxSterileMask', 'CMU3DRMCBoxFlashlights', 'CMU3DCMBeakerLargeMedicalSmallCloud',
                  'CMU3DClothingHeadHatWeldingWorldCloud', 'CMU3DMapCableCoilLV'}
AID_CASE_SUPPORTS = {'CMU3DMapStationRack', 'CMU3DStorageRack', 'CMU3DCMReinforcedTable',
                     'CMU3DSteelTable', 'CMU3DPrisonTable'}
EMPTY_TRAY = {'CMU3DMapEmptySurgicalTray'}
LOCKER_WEAR = {'CMU3DMapLockerWearCMArmorM3VLBallistics',
                 'CMU3DMapLockerWearCMWebbingBlack',
                 'CMU3DMapLockerWearRMCArmorHelmetM10CMBVisorSWAT',
                 'CMU3DMapLockerWearRMCArmorHelmetPMCBlack',
                 'CMU3DMapLockerWearRMCArmorTMCCAlt',
                 'CMU3DMapLockerWearRMCArmorVest',
                 'CMU3DMapLockerWearRMCHandsVeteranPMC'}
WORKWEAR = {'CMU3DMapAU14LACNBoots', 'CMU3DMapCMBootsThigh', 'CMU3DMapCMBootsJungleFilled',
            'CMU3DMapAU14JungleM10Helmet', 'CMU3DMapRMCArmorHelmetPMCCorporateHybrisa',
            'CMU3DMapRMCArmorSecurity', 'CMU3DMapRMCHelmetWelding', 'CMU3DMapRMCHoodBioWeYaAlt',
            'CMU3DMapRMCWeldingGoggles'}
WORKWEAR_PEERS = {'CMU3DMapRMCBootsRoyal', 'CMU3DRMCBootsVanBandolierWorldCloud',
                  'CMU3DHandCMWelderCloud', 'CMU3DRMCBoxFlashlights', 'CMU3DMapCMCrowbarRed',
                  'CMU3DRMCAshtrayPrintedSmallCloud', 'CMU3DSteelHandcuffs', 'CMU3DCMSheetMetal50',
                  'CMU3DMapWhiteHardhat', 'CMU3DWarningCone', 'CMU3DUtilityRMCToolboxSyndicateFilledCloud',
                  'CMU3DGreenMechanicalToolbox'}
WORKWEAR_SUPPORTS = {'CMU3DPlatformKutjevoSM', 'CMU3DRMCEntityDesertWaterShallow',
                     'CMU3DStorageRack', 'CMU3DSteelTable', 'CMU3DPrisonCatwalk', 'CMU3DPlatformEdge',
                     'CMU3DStool', 'CMU3DMapRMCSpaceHeater', 'CMU3DStrappedCargoCase', 'CMU3DRMCRecharger'}
MEDICAL_BAGS = {'CMU3DMapBodyBag', 'CMU3DMapBodyBagFolded', 'CMU3DMapBodyBagOpen', 'CMU3DMapThermalTarpFolded'}
COMPACT_FLOORS = {'CMU3DConveyorBelt','CMU3DPlatformStrataThree','CMU3DHybrisaPlatformThree',
                  'CMU3DHybrisaPlatformThreeCornerSmall'}
VEHICLE_FLOORS = {'CMU3DPlatformEdge', 'CMU3DPlatformCorner', 'CMU3DGrayStairs',
                  'CMU3DInheritedStructureCMCatwalkShivaCloud'}
STRIP_CURTAINS = {'CMU3DMapPlasticFlaps' + direction for direction in ('South','North','East','West')}
CURTAIN_SUPPORTS = {'CMU3DConveyorBelt', 'CMU3DRailroadStraight', 'CMU3DRailroadBend',
                    'CMU3DInheritedStructureCMCatwalkShivaCloud'}
OPEN_SNACKS = {'CMU3DMapOpenedRMCFoodSnackHotdog', 'CMU3DMapOpenedRMCFoodSnackBurrito'}
SNACK_SUPPORTS = {'CMU3DMapRMCSpaceHeater', 'CMU3DMicrowave', 'CMU3DSteelTable', 'CMU3DPrisonTable'}
SPENT_ENDS = {'CMU3DMapEndRMCCigaretteSpent', 'CMU3DMapEndCMTarbackCigarSpent'}
END_SUPPORTS = {'CMU3DMapPlankSingles', 'CMU3DRMCAshtrayPrintedSmallCloud',
                'CMU3DInheritedStructureRMCCatwalkHybrisaCloud', 'CMU3DHybrisaLatticeCatwalk'}
POCKET_SUPPORTS = {'CMU3DFancyWoodTable','CMU3DSteelTable','CMU3DPrisonTable','CMU3DPoorWoodTable',
                   'CMU3DMapStationRack','CMU3DRequisitionDesk','CMU3DStrappedCargoCase','CMU3DBedsheetBrown'}
POCKET_PEERS = {'CMU3DMapRMCZippoGold','CMU3DMapRMCZippo','CMU3DMapRMCLighter','CMU3DPen',
                'CMU3DCMPenClickyInheritedMiscCloud','CMU3DCMPenFountainInheritedMiscCloud',
                'CMU3DMapDrinkMug','CMU3DPlanetFoodPoppy','CMU3DRMCCigarCasePrintedSmallCloud',
                'CMU3DFolderManila','CMU3DHandRMCZippoExecCloud','CMU3DRMCAshtrayPrintedSmallCloud',
                'CMU3DRMCCigarettePackExecutiveSelectPrintedSmallCloud'}
BOUQUETS = {'CMU3DPlanetBouquetLily', 'CMU3DPlanetBouquetPoppy'}
GRAVES = {'CMU3DPlanetStoneGrave', 'CMU3DPlanetWoodenGrave'}
LIGHTERS = {'CMU3DMapRMCLighter', 'CMU3DMapRMCZippo', 'CMU3DMapRMCZippoGold'}
LIGHTER_SUPPORTS = {'CMU3DSteelTable', 'CMU3DFancyWoodTable', 'CMU3DPoorWoodTable', 'CMU3DRequisitionDesk',
                    'CMU3DMapCMChairAlt', 'CMU3DPrisonCarpet', 'CMU3DPlanetWoodenGrave',
                    'CMU3DRMCCigarCasePrintedSmallCloud', 'CMU3DRMCCigarettePackExecutiveSelectPrintedSmallCloud',
                    'CMU3DBareClipboard', 'CMU3DBedsheetBrown', 'CMU3DMapRMCWeldingGoggles'}
CANDLE_MODELS = {'CMU3DMapCandleInfinite', 'CMU3DMapCandleBlackInfinite', 'CMU3DMapCandleBlueInfinite',
                 'CMU3DMapCandleBlueSmallInfinite', 'CMU3DMapRMCCandle', 'CMU3DMapRMCCandle4'}
CANDLE_SUPPORTS = {'CMU3DFancyWoodTable', 'CMU3DPoorWoodTable', 'CMU3DSlattedWoodenBench',
                   'CMU3DColonyRMCStairsKutjevoCorner', 'CMU3DColonyRMCStairsKutjevoWest',
                   'CMU3DFlightStairsEast', 'CMU3DPlatformKutjevoSM'}
MEAL_TRAYS = {'CMU3DMapRMCTrayEmpty'} | {
    'CMU3DMap' + group + 'MarinePreparedMeal' + dish
    for group, dishes in [('CM', ('Chicken', 'Cornbread', 'Pasta', 'Pizza', 'Pork', 'Tofu')),
                          ('RMC', ('Fruitcake', 'Gingerbread', 'RCMFish', 'RCMKatsu', 'RCMMeat', 'RCMSausage', 'RCMTikka'))]
    for dish in dishes}
MEAL_PEERS = {'CMU3DBeerLiteCan', 'CMU3DFoodBurgerBigCloud', 'CMU3DLoosePlasticKnife',
              'CMU3DMapRMCFoodSnackBurritoPackaged', 'CMU3DMapSequoiaBeerCan',
              'CMU3DRMCFoodSnackCheeseburgerExtraCloud', 'CMU3DRMCForkPlastic'}
MEAL_SUPPORTS = {'CMU3DFancyWoodTable', 'CMU3DPoorWoodTable', 'CMU3DPrisonCatwalk',
                 'CMU3DPrisonTable', 'CMU3DSteelTable', 'CMU3DRequisitionDesk'}
STOCK_CARTONS = {'CMU3DMapStockCartonCardboard', 'CMU3DMapStockCartonPockets',
                 'CMU3DMapStockCartonBeaker', 'CMU3DMapStockCartonExoticCube'}
# CMU14 - sealed and opened rations rest on shelves or on one another.
STOCK_CARTONS |= {'CMU3DMapRationRMCMREWeYa', 'CMU3DMapRationRMCMREWeYaPMC',
                  'CMU3DMapRationCMUMREFSR', 'CMU3DMapRationAU14MREUPP'}
CARTON_PEERS = {'CMU3DBareClipboard', 'CMU3DCoffeeGrounds', 'CMU3DMapHF2HandScanner', 'CMU3DMapLooseTelephone',
                'CMU3DMapToxinAidCase', 'CMU3DMapUniversalRecorder', 'CMU3DPaperBin', 'CMU3DPen',
                'CMU3DRMCBoxLatexGloves', 'CMU3DRMCBoxPillCanister', 'CMU3DRMCBoxSyringe'}
CARTON_SUPPORTS = {'CMU3DStorageRack', 'CMU3DConveyorBelt', 'CMU3DFancyWoodTable',
                   'CMU3DPrisonTable', 'CMU3DSoroPrisonTable'}
# CMU14 - the flat satchel is the base of the ration stack on the Hybrisa crate.
CARTON_SUPPORTS.add('CMU3DMapCarryBagRMCSatchelPMC')
PANTRY_PACKAGES = {'CMU3DMapPantryMayo', 'CMU3DMapPantryOliveOil', 'CMU3DMapPantryRice', 'CMU3DMapPantryCornmeal'}
BAKING_FOODS = {'CMU3DMapFoodCheese', 'CMU3DMapFoodCheeseSlice', 'CMU3DMapFoodDough', 'CMU3DMapFoodDoughSlice'}
HAND_SCANNERS = {'CMU3DMapHF2HandScanner', 'CMU3DMapForensicHandScanner',
                 'CMU3DMapTrayDeviceCMTRayScanner','CMU3DMapTrayDevicetrayScanner'}
SCANNER_PEERS = {'CMU3DEmptyLightReplacerCloud',
                 'CMU3DMapFirstAidCase', 'CMU3DMapToxinAidCase', 'CMU3DCMAdvFirstAidKitMedicalSmallCloud',
                 'CMU3DBareClipboard', 'CMU3DPaperBin', 'CMU3DPen', 'CMU3DMapUniversalRecorder',
                 'CMU3DRotaryPhone', 'CMU3DRMCBoxDonut', 'CMU3DPaperSheet', 'CMU3DCMPenFountainInheritedMiscCloud'}
SCANNER_SUPPORTS = {'CMU3DHybrisaLatticeCatwalk','CMU3DPoorWoodTable',
                    'CMU3DSoroStorageRack', 'CMU3DStorageRack', 'CMU3DSteelTable',
                    'CMU3DInheritedStructureCMCatwalkShivaCloud'}

AUTHORED_SHEETS = {'CMU3DPlanetPyrotriniumSheet', 'CMU3DMapCrateSheetPlasteel', 'CMU3DMapCrateSheetAluminum'}
GAMING_DICE = {'CMU3DMapd4Dice', 'CMU3DMapd6Dice', 'CMU3DMapd8Dice', 'CMU3DMapd10Dice',
               # CMU14 - place boards on raised tables.
               # CMU14 prior: 'CMU3DMapd12Dice', 'CMU3DMapd20Dice', 'CMU3DMapDiceBag'}
               'CMU3DMapd12Dice', 'CMU3DMapd20Dice', 'CMU3DMapDiceBag', 'CMU3DMapCheckerBoard'}
GOLD_DISPLAY = {'CMU3DPlanetGoldOre1','CMU3DPlanetIngotGold','CMU3DPlanetIngotGold1','CMU3DPlanetTreasureCoinGold'}
SHEETS = AUTHORED_SHEETS | {'CMU3DCMSheetMetal', 'CMU3DCMSheetMetal10', 'CMU3DCMSheetMetal20',
                'CMU3DCMSheetMetal50', 'CMU3DMapMetal30', 'CMU3DMaterialLeisureGlass50Cloud'}
FURNITURE = {'CMU3DPrisonTable', 'CMU3DSteelCrate', 'CMU3DStorageRack', 'CMU3DMapStationRack',
             'CMU3DSteelTable', 'CMU3DMapEngineeringLocker'}
CARGO = {'CMU3DMapRMCHazardVest'+suffix for suffix in ('','Blue','Black','Yellow','TMCC')}
CARGO.update({'CMU3DMapRMCBoxLightsMixed','CMU3DMapWhiteHardhat','CMU3DMapRedHardhat'})
CARGO.update({'CMU3DMapRMCMaskGasSPP', 'CMU3DMapRMCMaskRebreather','CMU3DMapRMCMaskKutjevoRespirator',
              'CMU3DMapRMCOuterClothingExternalWebbingBrown'})
TABLETOP_PROPS = {'CMU3DShipOperations'+face for face in ('South','North','East','West')} | {
               'CMU3DShipMicrowave', 'CMU3DShipCellCharger', 'CMU3DShipRequisitionLaptop', 'CMU3DShipLabScanner', 'CMU3DShipWoodTelevision', 'CMU3DCoffeeMachineCloud', 'CMU3DMapRMCBriefcase', 'CMU3DMapRMCBriefcaseStowAway',
               'CMU3DMapRMCBoxPizza','CMU3DMapRMCBoxPizzaGalaxy','CMU3DRotaryPhone',
               'CMU3DMapFieldBinoculars','CMU3DUtilityRMCBinocularsCivCloud','CMU3DMapFieldMonocular',
               'CMU3DMapColonyFax', 'CMU3DRMCCoatSnowSurvivorWorldCloud', 'CMU3DEmptyLightReplacerCloud'}
CARGO.update(TABLETOP_PROPS)
CARGO.update({'CMU3DMapCMBootsBlack', 'CMU3DMapRMCShoesJackboots', 'CMU3DMapRMCShoesSnow'})
SEAT_FACES = {'CMU3DFoldingChair': {'seat frame', 'seat inset', 'seat inset sheen'},
              'CMU3DWoodCouchEnd': {'wood seat slat'}, 'CMU3DStool': {'seat rim','seat pad'}}
TABLES = {'CMU3DSteelTable','CMU3DBlackDesk','CMU3DFancyWoodTable','CMU3DRequisitionDesk',
          'CMU3DAlmayerTable','CMU3DCMReinforcedTable','CMU3DPoorWoodTable','CMU3DMapStationRack',
          'CMU3DInheritedStructureRMCTablePrisonBeigeCloud'}
TOOLS = {'CMU3DLooseHardhatYellow', 'CMU3DJanitorialMop', 'CMU3DHandCMCrowbarCloud',
         'CMU3DHandCMStampDeniedCloud', 'CMU3DCMPillCanisterBicaridine'}
STATIONERY = {'CMU3DPen','CMU3DCMPenClickyInheritedMiscCloud','CMU3DBareClipboard'}
CURVED_SUPPORTS = {'CMU3DPlanetRMCRockColourable6','CMU3DDecorFloorSkeleton'}
REFUSE_HEAPS = {'CMU3DDecorFloorTrashbags' + str(i) for i in range(1, 7)}
DRUM_BASES = {'CMU3DPrisonCatwalk', 'CMU3DMapHVCable'}
STEEL_DRUMS = {'CMU3DMapSteelDrum' + color for color in ('Red', 'Blue', 'Green', 'White')}
FRAME_SUPPORTS = {'CMU3DMapCMMachineFrameDestroyed':'CMU3DMapAirScrubber',
                  'CMU3DMapSmallMedicalCase':'CMU3DPrisonCatwalk',
                  'CMU3DMapRMCCrateMini':'CMU3DPrisonCatwalk',
                  'CMU3DRMCBarrelYellow':'CMU3DPrisonCatwalk',
                  'CMU3DMapRMCAirScrubberPortable':'CMU3DInheritedStructureCMCatwalkShivaCloud',
                  'CMU3DMapRMCComputerFrameUnfinished':'CMU3DTimberPallet',
                  'CMU3DRMCBoxPillCanister':'CMU3DMapHydroResearchLocker'}
FRAME_SUPPORTS.update({'CMU3DCameraTerminal' + direction: 'CMU3DFancyWoodTable'
                       for direction in ('South', 'North', 'East', 'West')})
CRT_TABLES = {'CMU3DSteelTable', 'CMU3DPoorWoodTable', 'CMU3DFancyWoodTable',
              'CMU3DInheritedStructureRMCTablePrisonBeigeCloud'}
CRT_STATIONERY = {'CMU3DPaperBin', 'CMU3DPen', 'CMU3DCMPenClickyInheritedMiscCloud',
                  'CMU3DCMPenFountainInheritedMiscCloud'}
PAPER_TRAYS = {'CMU3DPaperBin'}
DESK_PENS = CRT_STATIONERY - PAPER_TRAYS
PLANT_BAG = 'CMU3DMapPlantBag'
FOLDED_STASIS = 'CMU3DInteriorCMStasisBagFolded'
RODS = {'CMU3DMaterialLeisureMetalRods1Cloud', 'CMU3DMapLoosePlasteelRods'}
ROD_TOOLS = {'CMU3DHandCMWelderCloud', 'CMU3DHandCMWirecutterCloud', 'CMU3DReduxCMShardGlass',
             'CMU3DMapGlassShardTiny', 'CMU3DMapGlassShardSmall', 'CMU3DMapGlassShardMedium',
             'CMU3DMapSheetCardboard', 'CMU3DCMSheetMetal10', 'CMU3DMapMetal30', 'CMU3DMapCableCoilLV',
             'CMU3DHandRMCShovelCloud', 'CMU3DMiningPickaxe', 'CMU3DLooseHardhatYellow'}
ROD_SUPPORTS = {'CMU3DSteelTable', 'CMU3DAlmayerTable', 'CMU3DPrisonCatwalk', 'CMU3DHybrisaLatticeCatwalk',
                'CMU3DMetalCatwalk', 'CMU3DGrayStairs', 'CMU3DStorageRack', 'CMU3DConveyorBelt',
                'CMU3DPlatformHybrisaRock', 'CMU3DReduxRMCPlatformHybrisaRockCornerSmall', 'CMU3DPlanetRMCSoilNet'}
STASIS_SUPPORTS = {'CMU3DFaxMachine', 'CMU3DRMCBoxSyringe', 'CMU3DPaperBin', 'CMU3DSurgicalTray',
                   'CMU3DSteelTable', 'CMU3DCMReinforcedTable'}
CARGO.add(PLANT_BAG)
GARDEN_TOOLS = {PLANT_BAG, 'CMU3DHandHydroponicsToolClippersCloud', 'CMU3DHandRMCBucketCloud',
                'CMU3DLooseHatchet', 'CMU3DLooseMiniHoe', 'CMU3DLooseSpade',
                'CMU3DFieldHydroponicsToolScytheCloud', 'CMU3DStorageRack'}
FLAT_CARGO_PEERS = {'CMU3DMapCMCrowbarRed', 'CMU3DMapSheetCardboard', 'CMU3DSecureCaseSmall',
                    'CMU3DRMCSpaceCash1000'}
LIGHT_REPLACER_CURVED_PEERS = {'CMU3DFieldRMCBaseballBatMetalCloud', 'CMU3DCMBeakerLargeMedicalSmallCloud',
                              'CMU3DRMCGlassesMedicalHUDGlassesWorldCloud', 'CMU3DCleanerGrenadeCloud'}
LIGHT_REPLACER_PEERS = LIGHT_REPLACER_CURVED_PEERS | {
    'CMU3DRMCBoxFlashlights', 'CMU3DHandLantern', 'CMU3DSoapBar', 'CMU3DRMCBoxBodyBag',
    'CMU3DUtilityCMJanitorialCartCloud', 'CMU3DUtilityCMWetSignCloud', 'CMU3DRMCBoxHandcuffs',
    'CMU3DCMRollerBedSpawnFolded', 'CMU3DRMCRecharger', 'CMU3DSurgicalTray'}


def vertical_range_over_box(part, pose, box, box_pose, *, exclude_touch=False, cable=False):
    """Vertical extent of one primitive over a flat rectangular cargo part."""
    if part.get('pitch') or box.get('shape','Box') != 'Box' or box.get('pitch'):
        return None
    def center_and_size(p, placement):
        low, high = vector(p['min']), vector(p['max'])
        x,y,_,yaw = placement
        c,s = math.cos(yaw),math.sin(yaw)
        u,v,z = [(a+b)/2 for a,b in zip(low,high)]
        return (x+c*u-s*v, y+s*u+c*v, z, yaw+math.radians(p.get('yaw',0)),
                [(b-a)/2 for a,b in zip(low,high)])
    x,y,z,angle,(rx,ry,rz) = center_and_size(part, pose)
    bx,by,_,yaw,(w,h,_) = center_and_size(box, box_pose)
    c,s = math.cos(angle),math.sin(angle)
    u,v = (bx-x)*c+(by-y)*s,(by-y)*c-(bx-x)*s
    c,s = math.cos(yaw-angle),math.sin(yaw-angle)
    corners = [((u+c*a-s*b)/rx,(v+s*a+c*b)/ry) for a,b in ((-w,-h),(w,-h),(w,h),(-w,h))]
    if exclude_touch and any(max(p[axis] for p in corners) <= -1 + 1e-6 or
                             min(p[axis] for p in corners) >= 1 - 1e-6 for axis in (0, 1)):
        return None
    shape = part.get('shape','Box')
    if cable and shape == 'CylinderY':
        corners = [(v, -u) for u, v in corners]
        shape = 'CylinderX'
    edges = list(zip(corners,corners[1:]+corners[:1]))
    if shape in ('Ellipsoid','CylinderZ'):
        radius2 = 0.
        if any(a*d-b*c < 0 for (a,b),(c,d) in edges):
            radius2 = math.inf
            for (a,b),(c,d) in edges:
                dx,dy = c-a,d-b
                t = min(1,max(0,-(a*dx+b*dy)/(dx*dx+dy*dy)))
                radius2 = min(radius2,(a+t*dx)**2+(b+t*dy)**2)
        if shape == 'CylinderZ' and radius2 < 1:
            radius2 = 0.
    elif shape in ('CylinderX','Box','WedgeY','WedgeYReverse'):
        # Clip the rectangle to the two axial ends before measuring its
        # distance to the cylindrical shaft, or checking the box sides.
        ys = [b for a,b in corners if -1<=a<=1]
        for (a,b),(c,d) in edges:
            for end in (-1,1):
                if min(a,c)<end<max(a,c):
                    ys.append(b+(d-b)*(end-a)/(c-a))
        if not ys:
            return None
        if shape in ('WedgeY', 'WedgeYReverse'):
            bottom, top = max(-1, min(ys)), min(1, max(ys))
            if bottom >= top:
                return None
            return z-rz, z+rz*(top if shape == 'WedgeY' else -bottom)
        radius2 = max(0,min(ys),-max(ys))**2
        if shape == 'Box' and radius2 < 1:
            radius2 = 0.
    else:
        return None
    if radius2 >= 1:
        return None
    extent = rz*math.sqrt(1-radius2)
    return z-extent,z+extent


def separate_colony_cones(instances, records):
    """Fit close matching cones without moving the saved entities."""
    groups = defaultdict(list)
    for item in instances:
        if not (item.get('modelId') or '').startswith('CMU3DColonyCone') or abs(item['yaw']) >= .0001:
            continue
        parent = records[item['id']]['components']['Transform'].get('parent')
        groups[parent, item['position'][2]].append(item)
    for cones in groups.values():
        for item in cones:
            x, y, _ = item['position']
            peers = [other for other in cones if other is not item and other['modelId'] == item['modelId']
                     and other['position'][0] == x and 0 < abs(other['position'][1] - y) <= .125]
            if len(peers) != 1:
                continue
            peer = peers[0]
            cy = (y + peer['position'][1]) / 2
            half = .127 if y > cy else -.127
            # Use two columns when another row occupies the vertical clearance.
            crowded = any(other is not item and other is not peer
                          and abs(other['position'][0] - x) < .25
                          and abs(other['position'][1] - cy) < .39 for other in cones)
            if crowded:
                cx = math.floor(x) + min(.734375, max(.265625, x - math.floor(x)))
                dx, dy = cx + half - x, cy - y
            else:
                dx, dy = 0, cy + half - y
            ox, oy, oz = item.get('renderOffset', (0, 0, 0))
            item['renderOffset'] = [ox + dx, oy + dy, oz]


def apply(instances, library, variants, records, defaults):
    present = {e.get('modelId') for e in instances}
    # CMU14 - saved map fixtures.
    # CMU14 - saved map fixtures.
    if 'CMU3DMapWrappedPresent' in present:
        gifts = {'CMU3DMapWrappedPresent'}
        nearby = {'CMU3DRMCCigarCasePrintedSmallCloud', 'CMU3DRMCSpaceCash1000',
                  'CMU3DRMCCigarettePackExecutiveSelectPrintedSmallCloud'}
        fit_piles(instances, library, variants, records, defaults, gifts, gifts | nearby, set())
    if 'CMU3DMapPlankSingles' in present:
        from full_plank_placement import seat_full_planks
        seat_full_planks(instances)
    # CMU14 - preserve saved fixture clearances.
    if 'CMU3DMapInflatableDuck' in present:
        fit_inflatables(instances,library,variants,records)
    if 'CMU3DMapPeelTrashBananaPeel' in present:
        fit_peels(instances,records)
    # CMU14 - preserve saved fixture clearances.
    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: if 'CMU3DMapGasPort' in present:
    if 'CMU3DMapGasPort' in present or 'CMU3DMapGasMiner' in present:
        fit_port_canisters(instances,library,variants,records)
    if any(m and m.startswith('CMU3DColonyCone') for m in present):
        separate_colony_cones(instances, records)
    case = 'CMU3DStrappedCargoCase'
    if case in present:
        peers = {'CMU3DLargeWoodCrate','CMU3DFieldCMEntrenchingToolCloud','CMU3DLooseHardhatBlue'}
        fit_piles(instances, library, variants, records, defaults, {case}, {case} | peers, {'CMU3DMetalCatwalk'})
    radio = 'CMU3DHandRMCRadioHandheldColonyOffCloud'
    if radio in present and (pose := library.get(radio + 'Resting')):
        radio_groups = defaultdict(list)
        for item in instances:
            if item.get('matchKind') == 'exact' and item.get('modelId') == radio and item.get('spriteState') == 'walkietalkie':
                transform = records[item['id']]['components']['Transform']
                radio_groups[transform.get('parent'), tuple(item['position'])].append(item)
        radio_supports = {'CMU3DSteelTable', 'CMU3DStorageRack', 'CMU3DBrownStorageRack',
                          'CMU3DFancyWoodTable', 'CMU3DPoorWoodTable', 'CMU3DRequisitionDesk', 'CMU3DPrisonCatwalk'}
        supports = [item for item in instances if item.get('modelId') in radio_supports]
        toolboxes = defaultdict(list)
        for item in instances:
            if item.get('matchKind') == 'exact' and item.get('modelId') == 'CMU3DEmergencyToolbox':
                parent = records[item['id']]['components']['Transform'].get('parent')
                toolboxes[parent, tuple(item['position'])].append(item)
        for pivot, group in radio_groups.items():
            stacked = len(group) > 1
            parent, (x, y, level) = pivot
            nearby_supports = [s for s in supports if s['position'][2] == level and
                               records[s['id']]['components']['Transform'].get('parent') == parent and
                               abs(x - s['position'][0]) < 1.5 and abs(y - s['position'][1]) < 1.5]
            if not stacked and not nearby_supports:
                continue
            for item in group if stacked else ():
                frame = item['spriteFrame']
                key = f"{pose['id']}:walkietalkie:{frame}"
                parts = pose['spriteStates']['walkietalkie']['frames'][frame]['parts']
                tint = item.get('spriteStateTint', '#FFFFFF')
                if tint != '#FFFFFF':
                    upright = variants[item['geometryKey']]
                    parts = [{**part, 'color': original['color']} for part, original in zip(parts, upright, strict=True)]
                    key += ':' + tint
                variants[key] = parts
                item['geometryKey'] = key
            pile_models = {radio, 'CMU3DEmergencyToolbox'}
            nearby_tools = toolboxes[pivot] if stacked else []
            fit_piles(group + nearby_tools + nearby_supports, library, variants, records, defaults,
                      pile_models, pile_models, radio_supports)
    tool = 'CMU3DEmptyLightReplacerCloud'
    resting = library.get(tool + 'Resting')
    if resting and tool in present:
        def pivot(entity):
            return records[entity['id']]['components']['Transform'].get('parent'), tuple(entity['position'])

        foam = {pivot(e) for e in instances if e.get('modelId') == 'CMU3DRMCFoamedAluminiumMetal'
                and records[e['id']]['components']['Transform'].get('anchored',
                    defaults.get(e['prototype'], {}).get('Transform', {}).get('anchored', False))}
        tools = [e for e in instances if e.get('matchKind') == 'exact' and e.get('modelId') == tool]
        counts = Counter(pivot(e) for e in tools)
        for item in tools:
            if counts[pivot(item)] > 1 or pivot(item) in foam:
                item['geometryKey'] = resting['id']
                variants[resting['id']] = resting['parts']
    bones = {m for m in present if m and m.startswith('CMU3DMapHunterBone')}
    if bones:
        # Pinned item offsets can cross onto the neighboring wall tile.
        # Sample the displaced footprint, including raised deck trim and decals.
        stands = {m for m in present if m and m.startswith(('CMU3DHunterDeck', 'CMU3DPlanetCMUHunterShip'))}
        stands.update({'CMU3DCMUHunterShipWallTurfClosedWallHuntershipHunterBaseStructuralWall',
                       'CMU3DHunterTrophyRackCenter'})
        fit_piles(instances, library, variants, records, defaults, bones, bones, stands, supports_first=True)
        # CMU14 - settle each loose fragment.
        if any(m.startswith('CMU3DMapHunterBoneChips') for m in bones):
            from fragment_placement import settle_fragments
            settle_fragments(instances, library, variants, records, bones | stands)
    if present & GAMING_DICE:
        fit_piles(instances, library, variants, records, defaults, GAMING_DICE, GAMING_DICE,
                  {'CMU3DInheritedStructureCMTableWoodenGamblingCloud', 'CMU3DFancyWoodTable',
                   'CMU3DPoorWoodTable', 'CMU3DRequisitionDesk', 'CMU3DSteelTable', 'CMU3DAlmayerTable'}, supports_first=True)
    samples = {'CMU3DPlanetKitchenTray', 'CMU3DPlanetWeedExtract', 'CMU3DPlanetSampleJar'}
    if present & samples:
        nearby_items = {'CMU3DRMCKitchenKnifeButcherInheritedMiscCloud',
                        'CMU3DMapCounterRMCFoodDonut', 'CMU3DRMCCoffeeCupFilledDrinksExtraCloud',
                        'CMU3DMaterialLeisureRollingPinCloud', 'CMU3DMapMedKitCMScalpelPICT'}
        fit_piles(instances, library, variants, records, defaults, samples, samples | nearby_items,
                  {'CMU3DPrisonTable', 'CMU3DSoroPrisonTable', 'CMU3DAlmayerTable'})
    ore_trays = {m for m in present if m and m.startswith('CMU3DPlanetPyrotriniumTray')}
    if ore_trays:
        fit_piles(instances, library, variants, records, defaults, ore_trays, ore_trays, set())
    if present & GOLD_DISPLAY:
        fit_piles(instances, library, variants, records, defaults, GOLD_DISPLAY, GOLD_DISPLAY, {'CMU3DStorageRack'})
    if present & REFUSE_HEAPS and 'CMU3DCMSheetMetal10' in present:
        sheets = {'CMU3DCMSheetMetal10'}
        fit_piles(instances, library, variants, records, defaults, sheets, sheets, REFUSE_HEAPS, gap=0)
    hunter_items = {m for m in present if m and m.startswith(('CMU3DHunterShelf','CMU3DHunterBarProp','CMU3DHunterFreightSecureCrateStrapped'))}
    # CMU14 - keep identical loose items stacked without moving nearby props.
    for item in ('CMU3DShipWorktopTablet', 'CMU3DShipWorktopVials'):
        if item in present:
            fit_piles(instances, library, variants, records, defaults, {item}, {item}, set())
    # CMU14 - saved map fixtures.
    # CMU14 prior: if hunter_items:
    # CMU14 prior: fit_piles(instances, library, variants, records, defaults, hunter_items, hunter_items, {'CMU3DHunterStorageRack'})
    display = fit_shelf_display(instances, records) if 'CMU3DHunterTablePrisontableSouth' in present else set()
    if hunter_items:
        rack_items = [e for e in instances if e['id'] not in display] if display else instances
        fit_piles(rack_items, library, variants, records, defaults, hunter_items, hunter_items, {'CMU3DHunterStorageRack'})
    garments = {m for m in present if m and m.startswith('CMU3DMapClanWear')}
    if garments:
        from clan_wear_placement import apply as mount_garments, clear_poncho
        clear_poncho(instances, records)
        fit_piles(instances, library, variants, records, defaults, garments, garments,
                  {'CMU3DMapStationRack'}, supports_first=True)
        mount_garments(instances, library, variants, records, defaults)
    displays = {m for m in present if m and m.startswith(('CMU3DMapHunterMaterial','CMU3DMapHunterOre'))}
    if displays:
        stands = {m for m in present if m and m.startswith(('CMU3DHunterDeck', 'CMU3DPlanetCMUHunterShip'))}
        stands.update(hunter_items)
        stands.add('CMU3DHunterStorageRack')
        fit_piles(instances, library, variants, records, defaults, displays, displays, stands, supports_first=True)
    # CMU14 - keyboard carpet support.
    keyboards = {m for m in present if m and m.startswith('CMU3DMapStage')}
    if keyboards:
        fit_piles(instances, library, variants, records, defaults, keyboards, keyboards,
                  {'CMU3DPrisonCarpet', 'CMU3DPlanetCarpetChapel'}, supports_first=True)
    displays = {m for m in present if m and m.startswith('CMU3DMapFieldBed')}
    if displays:
        stands = {m for m in present if m and m.startswith(('CMU3DHunterDeck', 'CMU3DPlanetCMUHunterShip'))}
        stands.update(m for m in present if m and m.startswith('CMU3DMapHunterBone'))
        stands.update({'CMU3DHunterStorageRack', 'CMU3DSoroStorageRack', 'CMU3DCMRollerBedSpawnFolded',
                       'CMU3DRMCBoxSterileMask', 'CMU3DRMCBoxLatexGloves', 'CMU3DSurgicalTray', 'CMU3DSteelTable'})
        fit_piles(instances, library, variants, records, defaults, displays, displays, stands, supports_first=True)
    if 'CMU3DMapOpenVial' in present:
        vials = {'CMU3DMapOpenVial'}
        peers = {'CMU3DRMCVialBoxFullMedicalSmallCloud','CMU3DReduxRMCVialBoxRMCVialBoxFullMedicalSmallCloud',
                 'CMU3DRMCBoxPillCanister','CMU3DPen','CMU3DCMBeakerMedicalSmallCloud'}
        fit_piles(instances, library, variants, records, defaults, vials, vials | peers,
                  {'CMU3DRMCRecharger'}, supports_first=True)
    everyday = {m for m in present if m and m.startswith('CMU3DMapEveryday')}
    if everyday:
        peers = {'CMU3DCigarSpentPrintedSmallCloud',
                 'CMU3DMapUniversalRecorder',
                 'CMU3DCMBeakerLargeMedicalSmallCloud',
                 'CMU3DCMBeakerMedicalSmallCloud',
                 'CMU3DMapStockCartonCardboard',
                 'CMU3DPaperBin',
                 'CMU3DMapStockCartonBeaker',
                 'CMU3DRMCVialBoxFullMedicalSmallCloud',
                 'CMU3DLooseWrench'}
        peers.update(m for m in present if m and m.startswith('CMU3DField'))
        hosts = {'CMU3DFancyWoodTable',
                 'CMU3DStorageRack',
                 'CMU3DPhotocopier',
                 'CMU3DRMCRecharger',
                 'CMU3DCMFloorShallowWaterEntity',
                 'CMU3DColonyPlatformRMCPlatformHybrisaStone',
                 'CMU3DMapStationRack',
                 'CMU3DStrappedCargoCase',
                 'CMU3DPhotocopierPro',
                 'CMU3DPersonalDesktop',
                 'CMU3DMapCMTableWooden',
                 'CMU3DInheritedStructureCMCatwalkShivaCloud',
                 'CMU3DRMCEntityDesertWaterShallow',
                 'CMU3DFaxMachine',
                 'CMU3DPoorWoodTable',
                 'CMU3DDeskLamp',
                 'CMU3DSteelTable'}
        fit_piles(instances, library, variants, records, defaults, everyday, everyday | peers, hosts,
                  supports_first=True)
    galley = {m for m in present if m and m.startswith('CMU3DMapGalley')}
    if galley:
        # Resolve shelf displays first so loose tableware rests on their final surfaces.
        stands = {m for m in present if m and m.startswith(('CMU3DHunterDeck', 'CMU3DPlanetCMUHunterShip'))}
        stands.update(hunter_items)
        stands.add('CMU3DHunterStorageRack')
        fit_piles(instances, library, variants, records, defaults, galley, galley, stands, supports_first=True)
    trophies = {m for m in present if m and m.startswith('CMU3DMapHunterTrophy') and 'PeltTrophy' not in m}
    if any(m and m.startswith('CMU3DMapHunterTrophy') and 'PeltTrophy' in m for m in present):
        # Pelts use FloorObjects, below the table and tray. Keep the footprint
        # clear of the glass sill and legs only while those supports exist.
        tables = {(records[e['id']]['components']['Transform'].get('parent'), *e['position'])
                  for e in instances if e.get('modelId') == 'CMU3DHunterTablePrison1tilethickEast'}
        for e in instances:
            model = e.get('modelId') or ''
            if not model.startswith(('CMU3DMapHunterTrophyDronePelt', 'CMU3DMapHunterTrophyRunnerPelt')):
                continue
            if (records[e['id']]['components']['Transform'].get('parent'), *e['position']) not in tables:
                continue
            x, y, z = e.get('renderOffset', (0, 0, 0))
            e['renderOffset'] = [x, y + 14/32, z] if 'DronePelt' in model else [x - 2/32, y, z]
    if trophies:
        stands = {m for m in present if m and m.startswith((
            'CMU3DHunterDeck', 'CMU3DPlanetCMUHunterShip', 'CMU3DHunterTable', 'CMU3DHunterTrophyRack',
            'CMU3DGalleryCMUHunterShip', 'CMU3DMapHunterBone', 'CMU3DMapGalley'))}
        stands.update({'CMU3DCMUHunterShipWallTurfClosedWallHuntershipHunterBaseStructuralWall',
                       'CMU3DHunterRedGlassSouth'})
        fit_piles(instances, library, variants, records, defaults, trophies, trophies, stands, supports_first=True)
    counter = present & {'CMU3DMapCounterRMCFoodDonut', 'CMU3DMapCounterBrokenBottle'}
    if counter:
        stands = {'CMU3DSteelTable', 'CMU3DFancyWoodTable', 'CMU3DStrataReinforcedStructuralWall',
                  'CMU3DWoodStructuralWall', 'CMU3DMapConsoleSystemsEast', 'CMU3DTakeawayCoffee',
                  'CMU3DAmberDepartmentTerminal', 'CMU3DMapRMCFoodSnackChipsPepper'}
        fit_piles(instances, library, variants, records, defaults, counter, counter, stands, supports_first=True)
    kit = {m for m in present if m and m.startswith(('CMU3DMapHunterKit','CMU3DMapHunterAid'))}
    # CMU14 - saved map fixtures.
    # CMU14 prior: if kit:
    # CMU14 prior: stands = {m for m in present if m and m.startswith((
    # CMU14 prior: 'CMU3DHunterDeck', 'CMU3DPlanetCMUHunterShip', 'CMU3DHunterTable', 'CMU3DHunterShelf', 'CMU3DMapHunterTrophy',
    # CMU14 prior: 'CMU3DGalleryCMUHunterShip', 'CMU3DMapHunterBone', 'CMU3DMapGalley'))}
    # CMU14 prior: stands.update({'CMU3DCMUHunterShipWallTurfClosedWallHuntershipHunterBaseStructuralWall',
    # CMU14 prior: 'CMU3DHunterRedGlassEast', 'CMU3DHunterStorageRack'})
    # CMU14 prior: fit_piles(instances, library, variants, records, defaults, kit, kit, stands, supports_first=True)
    if display:
        kit.update(e['modelId'] for e in instances if e['id'] in display)
    if kit:
        stands = {m for m in present if m and m.startswith((
            'CMU3DHunterDeck', 'CMU3DPlanetCMUHunterShip', 'CMU3DHunterTable', 'CMU3DHunterShelf', 'CMU3DMapHunterTrophy',
            'CMU3DGalleryCMUHunterShip', 'CMU3DMapHunterBone', 'CMU3DMapGalley'))}
        stands.update({'CMU3DCMUHunterShipWallTurfClosedWallHuntershipHunterBaseStructuralWall',
                       'CMU3DHunterRedGlassEast', 'CMU3DHunterStorageRack'})
        fit_piles(instances, library, variants, records, defaults, kit, kit, stands,
                  supports_first=True, table_display=display)
    mortuary = {m for m in present if m and m.startswith('CMU3DHunterMortuaryDisplay')}
    if mortuary:
        fit_piles(instances, library, variants, records, defaults, mortuary, mortuary,
                  {'CMU3DHunterMortuaryCaseNorth','CMU3DHunterMortuaryCaseSouth'}, supports_first=True, gap=0)
    # CMU14 - preserve saved fixture clearances.
    scarves = {m for m in present if m and m.startswith('CMU3DMapTornScarf')}
    if scarves:
        fit_scarf_edges(instances,records,scarves)
        fit_garden_piles(instances,library,variants,records,defaults,scarves)
    # CMU14 - preserve saved fixture clearances.
    badge = 'CMU3DMapDeputyIDRiotOfficer'
    if badge in present:
        # The wall extends .04 tiles into the desk. Allow .00425 beyond
        # the 11-pixel upper tip, keeping the original entity transform.
        walls = {(records[v['id']]['components']['Transform'].get('parent'), *v['position'])
                 for v in instances if v.get('modelId')=='CMU3DReinforcedPrisonWall' and v.get('matchKind')=='exact'}
        desks = [v for v in instances if v.get('modelId')=='CMU3DBlackDesk' and v.get('matchKind')=='exact']
        for item in instances:
            if item.get('modelId')!=badge or item.get('matchKind')!='exact' or abs(item.get('renderYaw', item['yaw']))>.0001:
                continue
            x,y,z = item['position']
            parent = records[item['id']]['components']['Transform'].get('parent')
            for desk in desks:
                u,v,w = desk['position']
                if (z==w and abs(x-u)<.5 and .112<y-v<.5 and (parent,u,v+1,w) in walls and
                        records[desk['id']]['components']['Transform'].get('parent')==parent):
                    dx,dy,h = item.get('renderOffset',(0,0,0))
                    item['renderOffset'] = [dx,v+.112-y,h]
                    break
        fit_piles(instances, library, variants, records, defaults, {badge}, {badge}, set())
    # CMU14 - preserve saved fixture clearances.
    # CMU14 - Rest folded tent rolls on coincident closed steel crates.
    # CMU14 prior: if 'CMU3DMapBundledTentBig' in present:
    # CMU14 prior: fit_garden_piles(instances,library,variants,records,defaults,{'CMU3DMapBundledTentBig'})
    rolls = {'CMU3DMapBundledTentBig', 'CMU3DMapBundledTentStandard',
             'CMU3DMapBundledTentExtended', 'CMU3DMapBundledTentStandardMedical'}
    if rolls & present:
        fit_garden_piles(instances, library, variants, records, defaults, rolls | {'CMU3DSteelCrate'})
    # CMU14 - place loose magazine copies in source order above the shelf or floor.
    place_magazines(instances, library, variants, records, defaults)
    if 'CMU3DMapBosenScrap' in present:
        fit_garden_piles(instances,library,variants,records,defaults,{'CMU3DMapBosenScrap'})
    if PLANT_BAG in present:
        fit_garden_piles(instances, library, variants, records, defaults)
    if SPECIALIST_AID_CASES & present:
        fit_piles(instances, library, variants, records, defaults, SPECIALIST_AID_CASES,
                  SPECIALIST_AID_CASES | AID_CASE_PEERS, AID_CASE_SUPPORTS)
    if FOLDED_STASIS in present:
        fit_piles(instances, library, variants, records, defaults, {FOLDED_STASIS}, {FOLDED_STASIS}, STASIS_SUPPORTS)
    if 'CMU3DInteriorCMStasisBag' in present:
        bags = {'CMU3DInteriorCMStasisBag'}
        fit_piles(instances, library, variants, records, defaults, bags, bags,
                  {'CMU3DHospitalRollerBed', 'CMU3DInteriorCMRollerBedAlternate'})
    if RODS & present:
        fit_piles(instances, library, variants, records, defaults, RODS, RODS | ROD_TOOLS, ROD_SUPPORTS)
    if 'CMU3DMapSequoiaBeerCan' in present:
        beer = {'CMU3DMapSequoiaBeerCan'}
        fit_piles(instances, library, variants, records, defaults, beer, beer | {'CMU3DHandLantern'},
                  {'CMU3DChair', 'CMU3DSteelTable'})
    raw_cuts = {model for model in present if model and model.startswith('CMU3DMapRawFood')}
    if raw_cuts:
        fit_piles(instances, library, variants, records, defaults, raw_cuts, raw_cuts | {'CMU3DLooseKitchenKnife'},
                  {'CMU3DPoorWoodTable', 'CMU3DFancyWoodTable', 'CMU3DRequisitionDesk'})
    desert_hats = {'CMU3DMapAU14DesertPatrolCap', 'CMU3DMapAU14DesertFlapCap', 'CMU3DMapAU14DesertBoonieHat'}
    if present & desert_hats:
        fit_piles(instances, library, variants, records, defaults, desert_hats, desert_hats, {'CMU3DPoorWoodTable'})
    caps = {'CMU3DMapDarkCorporateCap', 'CMU3DMapDarkCorporateCapFlipped'}
    cups_and_caps = caps | {'CMU3DMapRamenCup'}
    if cups_and_caps & present:
        peers = {'CMU3DMiningPickaxe'} if caps & present else set()
        supports = {'CMU3DStorageRack', 'CMU3DSteelTable', 'CMU3DWoodCouchEnd'}
        if caps & present:
            supports.update({'CMU3DFancyWoodTable', 'CMU3DAlmayerTable', 'CMU3DFoldingChair', 'CMU3DOldGreenCRTTerminal'})
        fit_piles(instances, library, variants, records, defaults, cups_and_caps, cups_and_caps | peers,
                  supports)
        if caps & present and {'CMU3DHybrisaRibbedWall', 'CMU3DFoldingChair'} <= present:
            clear_chair_caps(instances, library, variants, records, caps)
    frames = {model for model, support in FRAME_SUPPORTS.items() if model in present and support in present}
    televisions = {model for model in present if model and model.startswith('CMU3DBlueSignalCRTTV')}
    if televisions and present & CRT_TABLES:
        fit_piles(instances, library, variants, records, defaults, televisions, televisions, CRT_TABLES)
    bases = set(FRAME_SUPPORTS.values())
    if present & STEEL_DRUMS and present & DRUM_BASES:
        frames.update(present & STEEL_DRUMS)
        bases.update(DRUM_BASES)
    if frames:
        fit_piles(instances, library, variants, records, defaults, frames, frames, bases)
    if present & AUTHORED_SHEETS:
        fit_piles(instances, library, variants, records, defaults, AUTHORED_SHEETS, SHEETS, FURNITURE)
    if present & CARGO:
        stationery = STATIONERY if 'CMU3DRotaryPhone' in present else set()
        if PLANT_BAG in present or 'CMU3DMapColonyFax' in present:
            stationery = stationery | {'CMU3DPen'}
        peers = FLAT_CARGO_PEERS | stationery
        if 'CMU3DEmptyLightReplacerCloud' in present:
            peers = peers | LIGHT_REPLACER_PEERS
        if 'CMU3DMapColonyFax' in present:
            peers = peers | {'CMU3DDigitalDeskClock'}
        fit_piles(instances, library, variants, records, defaults, CARGO, CARGO | TOOLS | peers,
                  CURVED_SUPPORTS | {'CMU3DStorageRack','CMU3DBrownStorageRack','CMU3DSoroStorageRack','CMU3DPrisonTable',
                                     *SEAT_FACES} | (TABLES if present & TABLETOP_PROPS else set()), cargo=True)
    if televisions and present & CRT_STATIONERY:
        desks = defaultdict(list)
        desk_models = televisions | CRT_STATIONERY
        for item in instances:
            if item.get('matchKind') != 'exact' or item.get('modelId') not in desk_models:
                continue
            x, y, z = item['position']
            dx, dy = item.get('renderOffset', [0, 0])[:2]
            parent = records[item['id']]['components']['Transform'].get('parent')
            desks[parent, x + dx, y + dy, z].append(item)
        for desk in desks.values():
            if len(desk) > 1 and any(item['modelId'] in televisions for item in desk):
                fit_piles(desk, library, variants, records, defaults, CRT_STATIONERY, CRT_STATIONERY, televisions)
    if present & PAPER_TRAYS and present & DESK_PENS:
        fit_piles(instances, library, variants, records, defaults, DESK_PENS, DESK_PENS, PAPER_TRAYS)
    masks = {m for m in present if m and m.startswith('CMU3DMapMarineGasMask')}
    if masks:
        peers = {'CMU3DMapRMCHazardVest','CMU3DCMBeakerMedicalSmallCloud','CMU3DHandCMWirecutterCloud'}
        fit_piles(instances, library, variants, records, defaults, masks, masks | peers,
                  {'CMU3DStorageRack', 'CMU3DSteelTable'})
    if present & PANTRY_PACKAGES:
        fit_piles(instances, library, variants, records, defaults, PANTRY_PACKAGES, PANTRY_PACKAGES,
                  {'CMU3DStorageRack'}, supports_first=True)
    if present & HAND_SCANNERS:
        fit_piles(instances, library, variants, records, defaults, HAND_SCANNERS, HAND_SCANNERS | SCANNER_PEERS,
                  SCANNER_SUPPORTS)
    if present & BAKING_FOODS:
        fit_piles(instances, library, variants, records, defaults, BAKING_FOODS,
                  BAKING_FOODS | {'CMU3DFoodContainerEggExtraCloud', 'CMU3DMapSheetCardboard'},
                  {'CMU3DStorageRack', 'CMU3DRequisitionDesk', 'CMU3DSteelTable'})
    if present & STOCK_CARTONS:
        fit_piles(instances, library, variants, records, defaults, STOCK_CARTONS,
                  STOCK_CARTONS | CARTON_PEERS, CARTON_SUPPORTS, supports_first=True)
    if present & MEAL_TRAYS:
        fit_piles(instances, library, variants, records, defaults, MEAL_TRAYS, MEAL_TRAYS | MEAL_PEERS,
                  MEAL_SUPPORTS, supports_first=True)
    packets = {m for m in present if m and m.startswith('CMU3DMapSeedPack')}
    if packets:
        clear_media_edges(instances, library, variants, records, packets,
                          {'CMU3DWoodStructuralWall','CMU3DHybrisaRibbedWall'})
        peers = {'CMU3DHandRMCBucketCloud','CMU3DRMCPlayingCardDeckPrintedSmallCloud'}
        stands = {'CMU3DInheritedStructureCMTableWoodenGamblingCloud','CMU3DPoorWoodTable',
                  'CMU3DHydroponicsTray','CMU3DStorageRack'}
        fit_piles(instances, library, variants, records, defaults, packets, packets | peers, stands,
                  supports_first=True)
    tank = 'CMU3DShipWaterCart'
    if tank in present:
        fit_piles(instances, library, variants, records, defaults, {tank}, {tank}, {'CMU3DPlatformCorner'},
                  supports_first=True)
    cooler = 'CMU3DMapWaterTankWaterCooler'
    if cooler in present and 'CMU3DWaterCoolerStacksCloud' in present:
        # A dispenser and spare jugs can share one map anchor. Put the dispenser
        # in front of the jugs without changing either source coordinate.
        from build_models import part_bounds
        def anchor(e):
            return records[e['id']]['components']['Transform'].get('parent'), tuple(e['position'])
        def bounds(e):
            return [part_bounds(p) for p in variants.get(e.get('geometryKey'),library[e['modelId']]['parts'])]
        rear = {anchor(e): min(a[1] for a,b in bounds(e)) for e in instances
                if e.get('modelId')=='CMU3DWaterCoolerStacksCloud' and e.get('matchKind')=='exact'}
        for e in instances:
            if e.get('modelId')==cooler and e.get('matchKind')=='exact' and anchor(e) in rear:
                e['renderOffset']=[0,rear[anchor(e)]-max(b[1] for a,b in bounds(e))-.002,0]
    # CMU14 - saved Hunter deck displays. Keep the rack and table weapons inside the wall edges.
    deck_items = {m for m in present if m and m.startswith('CMU3DDeckDisplay')}
    if deck_items:
        supports = {m for m in present if m and m.startswith((
            'CMU3DHunterDeck','CMU3DPlanetCMUHunterShip','CMU3DHunterTablePrison',
            'CMU3DHunterLightCMUHunterShipObjEffectHunterRuneCorner','CMU3DMapFieldBedBedroll'))}
        supports.add('CMU3DHunterStorageRack')
        moves = {
            'CMUYautjaSpikeLauncherSpikeSouthOffset0xNeg9': (0,3),
            'CMUYautjaSpikeLauncherSpikeSouthOffset9x0': (-4,0),
            'CMUYautjaSpikeLauncherSpikeSouthOffsetNeg9x0': (4,0),
            'CMUYautjaCruelStaffStaffSouthOffset0x14': (0,-3),
            'CMUYautjaDualWarScythePredscytheSouthOffset4x3': (-4,0),
        }
        def saved_cell(v):
            return records[v['id']]['components']['Transform'].get('parent'), tuple(v['position'])
        skulls = {saved_cell(v) for v in instances if v.get('modelId') ==
                  'CMU3DMapHunterBoneSkullTrophySkull2SouthOffsetNeg9xNeg3'}
        glass = {saved_cell(v) for v in instances if v.get('modelId') ==
                 'CMU3DMapGalleyBaseItemBrokenGlassSouthOffset2x8'}
        for e in instances:
            if e.get('modelId') not in deck_items:
                continue
            name = e['modelId'].removeprefix('CMU3DDeckDisplayCMUHunterShipPlaced')
            shift = moves.get(name)
            if name.startswith('CMUHunterShipSleepingHellhound') and saved_cell(e) in skulls:
                shift = (8,2)
            if name == 'AshtrayAshtrayBorkGlSouth' and saved_cell(e) in glass:
                shift = (0,-1)
            if shift:
                x,y,z = e.get('renderOffset', (0,0,0))
                e['renderOffset'] = [x+shift[0]/32, y+shift[1]/32, z]
        fit_piles(instances, library, variants, records, defaults, deck_items, deck_items,
                  supports, supports_first=True)
    # CMU14 - armory storage displays and piles of loose items.
    armory = {m for m in present if m and m.startswith(('CMU3DTimer','CMU3DArmoryPacket'))}
    if armory:
        shields = {(records[e['id']]['components']['Transform'].get('parent'), tuple(e['position']))
                   for e in instances if e.get('modelId') == 'CMU3DRiotShield' and
                   abs(e.get('renderYaw', e['yaw'])) < .0001}
        for e in instances:
            if (e.get('modelId') == 'CMU3DArmoryPacketRMCPacketGrenadeSmokeFilled' and
                    (records[e['id']]['components']['Transform'].get('parent'),tuple(e['position'])) in shields):
                # The stock pivot lies through the upright shield. Rest in front of it.
                x, y, z = e.get('renderOffset', (0,0,0))
                e['renderOffset'] = [x, y-.15625, z]
        fit_piles(instances, library, variants, records, defaults, armory, armory,
                  {'CMU3DInheritedCratesWeaponsCloud', 'CMU3DLooseRMCExplosivePlastic',
                   'CMU3DFieldCMGrenadeHighExplosiveCloud', 'CMU3DToilet',
                   'CMU3DInheritedLockersGunCabinetCloud'}, supports_first=True)
    vehicles = {m for m in present if m and m.startswith('CMU3DMapVehicle')}
    if vehicles:
        align_compact_cars(instances, library, records)
        fit_piles(instances, library, variants, records, defaults, vehicles, vehicles,
                  VEHICLE_FLOORS | COMPACT_FLOORS | {'CMU3DPrisonCatwalk'},
                  supports_first=True)
    if present & BOUQUETS:
        clear_bouquet_markers(instances, library, variants, records)
        fit_piles(instances, library, variants, records, defaults, BOUQUETS, BOUQUETS,
                  GRAVES, supports_first=True)
    if present & LIGHTERS:
        fit_piles(instances, library, variants, records, defaults, LIGHTERS, LIGHTERS,
                  LIGHTER_SUPPORTS, supports_first=True)
    packs = {m for m in present if m and m.startswith('CMU3DMapPocket')}
    if packs:
        fit_piles(instances, library, variants, records, defaults, packs, packs | POCKET_PEERS,
                  POCKET_SUPPORTS, supports_first=True)
    if present & STRIP_CURTAINS:
        fit_piles(instances, library, variants, records, defaults, STRIP_CURTAINS, STRIP_CURTAINS,
                  CURTAIN_SUPPORTS, supports_first=True)
    if present & OPEN_SNACKS:
        fit_piles(instances, library, variants, records, defaults, OPEN_SNACKS,
                  OPEN_SNACKS | {'CMU3DPaperSheet', 'CMU3DPen'}, SNACK_SUPPORTS, supports_first=True)
    if present & SPENT_ENDS:
        fit_piles(instances, library, variants, records, defaults, SPENT_ENDS, SPENT_ENDS,
                  END_SUPPORTS, supports_first=True)
    if present & CANDLE_MODELS:
        fit_piles(instances, library, variants, records, defaults, CANDLE_MODELS, CANDLE_MODELS,
                  CANDLE_SUPPORTS, supports_first=True)
    if present & EMPTY_TRAY:
        clear_media_edges(instances, library, variants, records, EMPTY_TRAY, {'CMU3DDirectionalReinforcedWindow'})
        peers = {'CMU3DMapOpenVial', 'CMU3DUtilityRMCFlashlightPenCloud', 'CMU3DMapUniversalRecorder',
                 'CMU3DCMBeakerMedicalSmallCloud', 'CMU3DRMCDropperMedicalSmallCloud'}
        fit_piles(instances, library, variants, records, defaults, EMPTY_TRAY, EMPTY_TRAY | peers,
                  {'CMU3DMapStationRack'}, supports_first=True)
    if present & LOCKER_WEAR:
        clear_media_edges(instances, library, variants, records, LOCKER_WEAR, {'CMU3DDeskLamp',
                 'CMU3DHybrisaResearchReinforcedStructuralWall',
                 'CMU3DShopCabinetAU14CashVendorLawEnforcement',
                 'CMU3DWoodenCoatStand'})
        fit_piles(instances, library, variants, records, defaults, LOCKER_WEAR, LOCKER_WEAR | {'CMU3DLooseAU14CivilianKellandMiningClothes',
                 'CMU3DMapCMHandLabeler',
                 'CMU3DMapCrateSheetPlasteel',
                 'CMU3DRiotHelmetCloud',
                 'CMU3DTaserCloud',
                 'CMU3DUtilityCMMultitoolCloud'},
                  {'CMU3DBrownStorageRack',
                 'CMU3DMapStationRack',
                 'CMU3DPrisonCarpet',
                 'CMU3DStorageRack'}, supports_first=True)
    if present & WORKWEAR:
        fit_piles(instances, library, variants, records, defaults, WORKWEAR, WORKWEAR | WORKWEAR_PEERS,
                  WORKWEAR_SUPPORTS, supports_first=True)
    if present & MEDICAL_BAGS:
        fit_piles(instances, library, variants, records, defaults, MEDICAL_BAGS, MEDICAL_BAGS,
                  {'CMU3DSteelTable', 'CMU3DBedroll', 'CMU3DInheritedStructureCMCatwalkShivaCloud'}, supports_first=True)
    dressings = {m for m in present if m and m.startswith('CMU3DMapDressing')}
    if any(m and m.startswith(('CMU3DMapUnaryVent','CMU3DMapTrinary')) for m in present):
        from air_scrubber_states import fit_unary_vents
        fit_unary_vents(instances,library,variants,records)
    if dressings:
        clear_dressing_edges(instances,library,variants,records)
        peers = {"CMU3DMapHF2HandScanner",
                 "CMU3DHandRMCRadioHandheldColonyOffCloud",
                 "CMU3DMapRMCZippo"}
        hosts = {"CMU3DSteelTable",
                 "CMU3DUtilityRMCToolboxMechanicalCloud",
                 "CMU3DInteriorCMRollerBed",
                 "CMU3DPrisonTable",
                 "CMU3DFoldingChair",
                 "CMU3DStorageRack"}
        fit_piles(instances, library, variants, records, defaults, dressings, dressings | peers, hosts,
                  supports_first=True)
        # CMU14 - preserve saved fixture clearances.
        if 'CMU3DMapDressingAU14HemostaticGauzePacket' in dressings:
            from gauze_racks import settle_packets
            settle_packets(instances, records)
    tanks = {'CMU3DMapAnestheticCMAnestheticTankFilled'} & present
    if tanks:
        clear_cylinder_edges(instances, library, variants, records, tanks)
        fit_piles(instances, library, variants, records, defaults, tanks,
                  tanks | {'CMU3DMapDressingCMMaskGasMedical'}, {'CMU3DSteelTable','CMU3DSurgicalTray'},
                  supports_first=True)
    packs = {'CMU3DMapEmptyPackCMBloodPack'} & present
    if packs:
        clear_pack_wheels(instances, records, packs)
        fit_piles(instances, library, variants, records, defaults, packs, packs,
                  {'CMU3DSteelTable','CMU3DStorageRack'}, supports_first=True)
    plates = {m for m in present if m and m.startswith('CMU3DMapPlateFoodPlate')}
    if plates:
        hosts = {'CMU3DPoorWoodTable','CMU3DFancyWoodTable','CMU3DSteelTable',
                 'CMU3DDecorFloorTrashbags2','CMU3DFullTrashBag'}
        fit_piles(instances, library, variants, records, defaults, plates,
                  plates | {'CMU3DMapRawFoodRotten'}, hosts, supports_first=True)
    # CMU14 - colony drink stock.
    if any(m and m.startswith('CMU3DMapCMDrinkCan') for m in present):
        arranged = arrange_can_stock(instances, records)
        loose = [e for e in instances if (e.get('modelId') or '').startswith('CMU3DMapCMDrinkCan') and e['id'] not in arranged]
        barriers = ['CMU3DMapRMCFoodSnackKeplarCrisps', 'CMU3DMapRMCCrateMini', 'CMU3DMapPlankSingles', 'CMU3DMapConsoleCommunicationsSouth', 'CMU3DRMCBoxBodyBag', 'CMU3DDeskLamp', 'CMU3DRMCDrinkAlcoholSakeDrinksExtraCloud', 'CMU3DDoorVariantsCMU3DSecureWindoor', 'CMU3DWallTelevision', 'CMU3DHybrisaWall', 'CMU3DBunkerStructuralWall', 'CMU3DFoodPizzaBoxCloud', 'CMU3DMapSequoiaBeerCan', 'CMU3DMapRMCBoxPizza', 'CMU3DBeerLiteCan']
        supports = ['CMU3DMapSheetCardboard', 'CMU3DFancyWoodTable', 'CMU3DPoorWoodTable', 'CMU3DRequisitionDesk', 'CMU3DPrisonTable', 'CMU3DSteelTable']
        fixed = [e for e in instances if e.get('modelId') in barriers]
        # The paired diet cans sit on the right side of the cardboard
        # sheet, between the classic cans and the pizza boxes.
        for sheet in instances:
            if sheet.get('modelId')!='CMU3DMapSheetCardboard':
                continue
            x,y,z = sheet['position']
            group = [e for e in loose if e['modelId'] in ('CMU3DMapCMDrinkCanBobdaBlueDiet',
                     'CMU3DMapCMDrinkCanBobdaCherryDiet') and e['position'][2]==z and
                     max(abs(x-e['position'][0]),abs(y-e['position'][1])) < .52 and
                     records[e['id']]['components']['Transform'].get('parent') ==
                     records[sheet['id']]['components']['Transform'].get('parent')]
            if len(group)==2:
                for e,dy in zip(sorted(group,key=lambda e:-e['position'][1]),(.125,-.125)):
                    a,b,_ = e['position']
                    e['renderOffset'] = [x+.14-a,y+dy-b,e.get('renderOffset',(0,0,0))[2]]
        tables = {e['id']: e for e in instances if e.get('modelId') in ('CMU3DPrisonTable','CMU3DSteelTable')}
        def same_grid(a,b):
            return records[a['id']]['components']['Transform'].get('parent') == records[b['id']]['components']['Transform'].get('parent')
        # A rim can catch the table while the center of mass is beyond its edge.
        for item in loose:
            x,y,z = item['position']
            for table in tables.values():
                a,b,c = table['position']
                if (table['modelId']=='CMU3DPrisonTable' and z==c and abs(x-a)<.4
                        and .5 < y-b < .56 and same_grid(item,table)):
                    item['renderOffset'] = [0,b+.4-y,item.get('renderOffset',(0,0,0))[2]]
                    break
        order = map_allocation_order(records, {e['id'] for e in loose})
        for item in sorted(loose,key=lambda e:order[e['id']]):
            clear_media_edges([item], library, variants, records, {item['modelId']}, fixed_edges=fixed)
            dx,dy,_ = item.get('renderOffset',(0,0,0))
            x,y,z = item['position']
            fixed.append(dict(item,position=[x+dx,y+dy,z]))
        models = {e['modelId'] for e in loose}
        if models:
            fit_piles(loose+[e for e in instances if e.get('modelId') in supports],library,variants,
                      records,defaults,models,models,supports,supports_first=True)
            # Equal-height decks share edge samples. Attribute the bearing
            # surface to the deck below the can center when available.
            for item in loose:
                support = item.get('support') or {}
                host = tables.get(support.get('entity'))
                if host is None or support.get('method')!='everyday prop contact':
                    continue
                x,y,z = item['position']
                dx,dy,_ = item.get('renderOffset',(0,0,0))
                for table in tables.values():
                    a,b,c = table['position']
                    if (z==c and table['modelId']==host['modelId'] and
                            max(abs(x+dx-a),abs(y+dy-b))<.5 and same_grid(item,table)):
                        support['entity'] = table['id']
                        break


    cans = {m for m in present if m and m.startswith('CMU3DMapDrinkCanDrink')}
    if cans:
        separate_can_rows(instances, records, cans)
        fit_piles(instances, library, variants, records, defaults, cans, cans,
                  {'CMU3DPoorWoodTable','CMU3DRequisitionDesk','CMU3DStorageRack'}, supports_first=True)
    if 'CMU3DMapWashbasinWall' in present:
        bowls = {'CMU3DMapWashbasinWall'}
        fit_piles(instances, library, variants, records, defaults, bowls, bowls,
                  {'CMU3DArchTableWood','CMU3DArchTable','CMU3DReinforcedTable'}, supports_first=True)
    medical = {m for m in present if m and m.startswith('CMU3DMapMedKit')}
    if medical:
        hosts = {'CMU3DStorageRack','CMU3DSteelTable','CMU3DSurgicalTray','CMU3DCMHemostatMedicalSmallCloud',
                 'CMU3DOpenBlackLaptop','CMU3DRMCSpaceCash100','CMU3DTakeawayCoffee'}
        fit_piles(instances, library, variants, records, defaults, medical, medical, hosts, supports_first=True)
    drinks = {m for m in present if m and m.startswith('CMU3DMapDrinkStock')}
    if drinks:
        barriers = {'CMU3DHybrisaWall', 'CMU3DHybrisaRibbedWall',
                    'CMU3DMetalStructuralWall', 'CMU3DMetalAlmayerStructuralWall'}
        stands = {'CMU3DPrisonCarpet', 'CMU3DBlackDesk',
                  'CMU3DMapEmptyPackCMBloodPack', 'CMU3DFancyWoodTable',
                  'CMU3DPoorWoodTable', 'CMU3DSteelTable',
                  'CMU3DPrisonTable', 'CMU3DStorageRack',
                  'CMU3DRequisitionDesk', 'CMU3DShopCabinetAU14ShopkeeperVendor',
                  'CMU3DRMCEntityDesertWaterShallow', 'CMU3DPlatformKutjevoSM',
                  'CMU3DInheritedStructureCMCatwalkShivaCloud', 'CMU3DMaterialLeisureWood50Cloud',
                  'CMU3DRMCFoodSnackCheeseburgerPackagedExtraCloud'}
        barriers.add('CMU3DRMCDrinkAlcoholWhiskeyDrinksExtraCloud')
        seat_containers(instances, library, variants, records, defaults, drinks, stands, barriers)
    eyewear = {m for m in present if m and m.startswith('CMU3DMapEyewear')}
    if eyewear:
        clear_media_edges(instances, library, variants, records, eyewear, {'CMU3DHybrisaRibbedWall'})
        clear_eyewear_casters(instances, library, variants, records)
        loose = {'CMU3DMapGaugeCMMiniTank','CMU3DMapEverydayRMCAshtrayBronze','CMU3DHandCMScrewdriverCloud',
                 'CMU3DUtilityRMCGeigerCounterCloud','CMU3DRMCBoxSyringe','CMU3DMapSmallCaseCMPillCanister',
                 'CMU3DStunBatonCloud','CMU3DBedsheetBrown'}
        stands = {'CMU3DFancyWoodTable','CMU3DFilingCabinetChestCloud','CMU3DSoroStorageRack',
                  'CMU3DMapStationBed','CMU3DBed','CMU3DPaperBin','CMU3DRMCRecharger','CMU3DSteelTable'}
        fit_piles(instances, library, variants, records, defaults, eyewear, eyewear | loose, stands,
                  supports_first=True)
    surgery = {m for m in present if m and m.startswith('CMU3DMapSurgeryTool')}
    if surgery:
        loose = medical | {'CMU3DCMHemostatMedicalSmallCloud','CMU3DCMSurgicalDrillMedicalSmallCloud',
                           'CMU3DMapRadiationAidCase','CMU3DOpenBlackLaptop'}
        stands = {'CMU3DStorageRack','CMU3DSteelTable','CMU3DRMCRecharger'}
        fit_piles(instances, library, variants, records, defaults, surgery, surgery | loose, stands,
                  supports_first=True)
    belt = {m for m in present if m and m.startswith(('CMU3DMapMedicCarry', 'CMU3DMapFieldBelt'))}
    if belt:
        hosts = {'CMU3DStorageRack','CMU3DSoroStorageRack','CMU3DSteelTable',
                 'CMU3DCMPillCanisterBicaridine','CMU3DCMRollerBedSpawnFolded','CMU3DHandRMCRadioHandheldColonyOffCloud',
                 'CMU3DMapDressingCMGauze10','CMU3DMapFirstAidCase','CMU3DMapHF2HandScanner',
                 'CMU3DRequisitionDesk'}
        barriers = {'CMU3DMapRMCSeatWhite','CMU3DShipHullRMCERTShuttleWallStandard16','CMU3DShipHullRMCWeyaWallStandard19',
                    'CMU3DReinforcedStructuralWall','CMU3DHybrisaMedicalWall'}
        edges = [e for e in instances if e.get('modelId') in barriers and e.get('matchKind')=='exact' and abs(e['yaw'])<.0001]
        for item in instances:
            if item.get('modelId') not in belt or abs(item['yaw'])>.0001:
                continue
            x,y,z = item['position']
            dx,dy,h = item.get('renderOffset',(0,0,0))
            parts = library[item['modelId']]['parts']
            left = min(vector(box['min'])[0] for box in parts)
            right = max(vector(box['max'])[0] for box in parts)
            bottom = min(vector(box['min'])[1] for box in parts)
            for edge in edges:
                ex,ey,ez = edge['position']
                if z!=ez or abs(ex-x)>1.15 or abs(ey-y)>.75 or (
                        records[edge['id']]['components']['Transform'].get('parent') != records[item['id']]['components']['Transform'].get('parent')):
                    continue
                faces = library[edge['modelId']]['parts']
                if edge['modelId']=='CMU3DMapRMCSeatWhite':
                    if abs(ex-x)<.5 and .4<y-ey<.7:
                        dy=max(dy,ey-y+max(vector(f['max'])[1] for f in faces)-bottom+.002)
                elif abs(ey-y)<.5:
                    if ex-x>.85:
                        dx=min(dx,ex-x+min(vector(f['min'])[0] for f in faces)-right-.002)
                    elif ex-x<-.85:
                        dx=max(dx,ex-x+max(vector(f['max'])[0] for f in faces)-left+.002)
            if dx or dy:
                item['renderOffset']=[dx,dy,h]
        hosts.update({'CMU3DPrisonCarpet', 'CMU3DPrisonTable', 'CMU3DBrownStorageRack'})
        peers = {'CMU3DMapPlankSingles', 'CMU3DUtilityRMCBinocularsCivCloud', 'CMU3DMapFieldBinoculars'}
        fit_piles(instances, library, variants, records, defaults, belt, belt | peers, hosts, supports_first=True)
    fuel = {m for m in present if m and m.startswith('CMU3DMapFuelCan')}
    if fuel:
        separate_rack_cans(instances, records, fuel)
        clear_media_edges(instances, library, variants, records, fuel,
                          {'CMU3DReinforcedPrisonWall', 'CMU3DMapVehicleVanDamagedSouth'})
        stands = {'CMU3DSteelTable', 'CMU3DStorageRack', 'CMU3DMapStationRack', 'CMU3DSoroStorageRack',
                  'CMU3DMetalCatwalk', 'CMU3DPrisonCatwalk', 'CMU3DReduxCableApcExtension'}
        fit_piles(instances, library, variants, records, defaults, fuel, fuel | {'CMU3DMapCMCrowbarRed'},
                  stands, supports_first=True)
    phoron = {'CMU3DMapSheetPhoron'}
    if phoron & present:
        peers = {'CMU3DMaterialLeisureMetalRods1Cloud', 'CMU3DMapCMHandLabeler'}
        stands = {'CMU3DSteelTable', 'CMU3DStorageRack', 'CMU3DAlmayerTable', 'CMU3DPrisonTable',
                  'CMU3DRequisitionDesk', 'CMU3DPrisonCatwalk', 'CMU3DOpenHopperReagentGrinder'}
        fit_piles(instances, library, variants, records, defaults, phoron, phoron | peers,
                  stands, supports_first=True)
    pins = {m for m in present if m and m.startswith('CMU3DMapLapelPin')}
    if pins:
        fit_piles(instances, library, variants, records, defaults, pins, pins,
                  {'CMU3DSteelTable', 'CMU3DFoldingChair'}, supports_first=True)
    media = {m for m in present if m and m.startswith(('CMU3DMapMusic','CMU3DMapPrintedBook'))}
    if media:
        hosts = {'CMU3DStorageRack','CMU3DSteelTable','CMU3DPrisonTable','CMU3DFancyWoodTable','CMU3DToilet','CMU3DPen','CMU3DMapUniversalRecorder'}
        hosts.update(m for m in present if m and m.startswith('CMU3DWorld') and library[m].get('placement')=='surface')
        hosts.update({'CMU3DMapStationRack','CMU3DFolderManila','CMU3DFolderYellow','CMU3DFusionFuelCell','CMU3DLooseHatchet','CMU3DMapCondimentPepper','CMU3DMapCondimentSalt','CMU3DMapPocketRMCCigarettePackWeYaGold','CMU3DOpenBlackLaptop','CMU3DPaperSheet','CMU3DPortableDefibrillator','CMU3DRMCBoxDonut','CMU3DFieldRMCBaseballBatMetalCloud','CMU3DCMPenClickyInheritedMiscCloud','CMU3DDeskLamp','CMU3DFuelTank','CMU3DPaperBin','CMU3DPersonalDesktop','CMU3DRotaryPhone'})
        clear_media_edges(instances,library,variants,records,media)
        fit_piles(instances, library, variants, records, defaults, media, media, hosts, supports_first=True)
    # CMU14 - preserve saved fixture clearances.
    if 'CMU3DMapMedicalBottleMindbreaker' in present:
        arrange_medical_bottles(instances,records)
    if {'CMU3DMapShipGlassDropper','CMU3DMapShipGrinderLarge'} <= present:
        clear_grinder_trays(instances,records)
    sprays = {'CMU3DMapGardenPlantBGoneSpray', 'CMU3DMapGardenWeedSpray'}
    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: if sprays & present:
    vessels = {m for m in present if m and m.startswith('CMU3DMapGardenChemistryBottle')}
    if (sprays | vessels) & present:
        separate_sprays(instances, records, sprays)
        # CMU14 - preserve saved fixture clearances.
        separate_garden_bottles(instances,records,vessels)
        hosts = {'CMU3DSteelTable', 'CMU3DAlmayerTable', 'CMU3DPrisonTable', 'CMU3DStorageRack',
                 'CMU3DMapPrintedBookScientistsGuidebook', 'CMU3DLooseHatchet', 'CMU3DBareClipboard',
                 'CMU3DRMCBoxShotgunBuckshot', 'CMU3DLooseMiniHoe', 'CMU3DHandCMWirecutterCloud',
                 'CMU3DRMCBoxFlashlights', 'CMU3DEmptyLightReplacerCloud'}
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: fit_piles(instances, library, variants, records, defaults, sprays, sprays, hosts, supports_first=True)
        if sprays & present:
            fit_piles(instances, library, variants, records, defaults, sprays, sprays, hosts, supports_first=True)
    diner = {m for m in present if m and m.startswith('CMU3DMapDinerFood')}
    if diner:
        hosts = {'CMU3DStorageRack','CMU3DSteelTable','CMU3DFoodPizzaBoxCloud','CMU3DMapRMCBoxPizza',
                 'CMU3DRequisitionDesk','CMU3DBed','CMU3DRMCAshtrayPrintedSmallCloud'}
        # The mushroom pizza sits behind a pair of desk lamps. Keep its
        # crust clear of their bases while retaining the saved anchor.
        lamps = [e for e in instances if e.get('modelId')=='CMU3DDeskLamp']
        for item in instances:
            if item.get('modelId')!='CMU3DMapDinerFoodPizzaMushroom' or abs(item['yaw'])>.0001:
                continue
            x,y,z = item['position']
            dx,dy,h = item.get('renderOffset',(0,0,0))
            for lamp in lamps:
                if records[lamp['id']]['components']['Transform'].get('parent') != records[item['id']]['components']['Transform'].get('parent'):
                    continue
                lx,ly,lz = lamp['position']
                if lz!=z or not 0 < y-ly < .5 or abs(lx-x)>.6:
                    continue
                for box in library[item['modelId']]['parts']:
                    for part in library[lamp['modelId']]['parts']:
                        low,high = vector(part['min']),vector(part['max'])
                        lo,hi = vector(box['min']),vector(box['max'])
                        if x+lo[0]<lx+high[0] and x+hi[0]>lx+low[0] and low[2]<hi[2]:
                            dy=max(dy,ly-y+high[1]-lo[1]+.002)
            if dy:
                item['renderOffset']=[dx,dy,h]
        fit_piles(instances, library, variants, records, defaults, diner, diner, hosts, supports_first=True)
    bags = {m for m in present if m and m.startswith('CMU3DMapCarryBag')}
    if bags:
        clear_media_edges(instances, library, variants, records, bags, {'CMU3DStrataWall'})
        peers = {'CMU3DMapCMHandLabeler','CMU3DMapDinerFoodPacketMRETrash','CMU3DMapRMCFoodPacketHotdogTrash'}
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: stands = {'CMU3DHandRMCBucketCloud','CMU3DMapStationRack','CMU3DPlanetAsh','CMU3DPoorWoodTable',
        peers.update({'CMU3DMapMedicCarryBag',
                      'CMU3DRMCBoxSyringe',
                      'CMU3DCMPenClickyInheritedMiscCloud',
                      'CMU3DHandRMCRadioHandheldColonyOffCloud',
                      'CMU3DMapEyewearRMCGlassesReagentHUDGlasses',
                      'CMU3DMapDressingCMSynthGraft',
                      'CMU3DPaperBin',
                      'CMU3DCMBeakerMedicalSmallCloud',
                      'CMU3DCMBeakerLargeMedicalSmallCloud'})
        stands = {'CMU3DSandbagBarricade','CMU3DHandRMCBucketCloud','CMU3DMapStationRack','CMU3DPlanetAsh','CMU3DPoorWoodTable',
                  'CMU3DSteelTable','CMU3DStool','CMU3DStorageRack','CMU3DWaterTank'}
        fit_piles(instances, library, variants, records, defaults, bags, bags | peers, stands,
                  supports_first=True)
    sacks = {m for m in present if m and m.startswith('CMU3DMapSack')}
    if sacks:
        peers = {"CMU3DHandRMCShovelCloud",
                 "CMU3DMapSheetCardboard",
                 "CMU3DMaterialLeisureSandbagsFull5Cloud"}
        hosts = {"CMU3DStorageRack",
                 "CMU3DBarrelBlue",
                 "CMU3DWarningCone"}
        fit_piles(instances, library, variants, records, defaults, sacks, sacks | peers, hosts,
                  supports_first=True)
    keepsakes = {m for m in present if m and (m.startswith('CMU3DMapKeepsake') or m in (
                 "CMU3DRMCSpaceCash50",
                 # CMU14 - account for the saved cash stack and its draw order.
                 "CMU3DRMCSpaceCash100",
                 "CMU3DRMCSpaceCash200",
                 "CMU3DRMCSpaceCash500"))}
    if keepsakes:
        clear_keepsake_edges(instances, library, variants, records)
        peers = {"CMU3DHandCMStampDeniedCloud",
                 "CMU3DHandCMStampApprovedCloud",
                 "CMU3DCMPenClickyInheritedMiscCloud",
                 "CMU3DBedsheetYellow",
                 "CMU3DRMCSpaceCash20",
                 # CMU14 - account for the saved cash stack and its draw order.
                 # CMU14 prior: "CMU3DRMCSpaceCash100",
                 "CMU3DRMCCigarCasePrintedSmallCloud"}
        hosts = {"CMU3DBed",
                 "CMU3DFancyWoodTable",
                 "CMU3DPoorWoodTable",
                 "CMU3DConveyorBelt",
                 "CMU3DMapColonyFax",
                 "CMU3DCMFloorShallowWaterEntity",
                 "CMU3DPrintedRMCCarpetGreyBlue8",
                 "CMU3DPrintedRMCCarpetGreyBlue5",
                 "CMU3DPrintedRMCCarpetBeige1",
                 "CMU3DOldGreenCRTTerminal",
                 "CMU3DStandingASRSTerminal",
                 "CMU3DStool",
                 "CMU3DPaperBin",
                 "CMU3DPhotocopier"}
        fit_piles(instances, library, variants, records, defaults, keepsakes, keepsakes | peers, hosts,
                  supports_first=True)


    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: if 'CMU3DMapMedicalDispenser' in present and 'CMU3DMedilinkPortCloud' in present:
    # CMU14 prior: dispensers = {'CMU3DMapMedicalDispenser'}
    dispensers = {'CMU3DMapMedicalDispenser', 'CMU3DMapMedPanelDispenser'}
    if 'CMU3DMapMedPanelDispenser' in present:
        clear_media_edges(instances, library, variants, records, {'CMU3DMapMedPanelDispenser'},
                          {'CMU3DDirectionalReinforcedWindow'})
    if dispensers & present and 'CMU3DMedilinkPortCloud' in present:
        fit_piles(instances, library, variants, records, defaults, dispensers, dispensers,
                  {'CMU3DMedilinkPortCloud'}, supports_first=True)

    if any(m and m.startswith('CMU3DMapNeon') for m in present):
        fit_neon(instances, library, variants, records)
    bottled = {m for m in present if m and m.startswith('CMU3DMapBottled')}
    if bottled:
        fit_piles(instances, library, variants, records, defaults, bottled, bottled,
                  {'CMU3DStorageRack','CMU3DMapStationBed','CMU3DMapSequoiaBeerCan'}, supports_first=True)
    gauges = {m for m in present if m and m.startswith('CMU3DMapGauge')}
    if gauges:
        stands = {'CMU3DStorageRack','CMU3DPrisonTable','CMU3DSteelTable',
                  'CMU3DRMCRecharger','CMU3DMapRMCWeldingGoggles'}
        fit_piles(instances, library, variants, records, defaults, gauges, gauges, stands, supports_first=True)
    loose_supplies = {m for m in present if m and m.startswith('CMU3DMapSundry')}
    if loose_supplies:
        clear_media_edges(instances, library, variants, records, loose_supplies,
                          {'CMU3DReinforcedHeavyAlmayerAINoLightsStructuralWall'})
        stands = {'CMU3DStorageRack','CMU3DSoroStorageRack','CMU3DPrisonTable','CMU3DRotaryPhone',
                  'CMU3DMapDressingCMSynthGraft','CMU3DCMSheetMetal10'}
        stands.update({'CMU3DSteelTable', 'CMU3DPoorWoodTable','CMU3DFancyWoodTable'})
        fit_piles(instances, library, variants, records, defaults, loose_supplies,
                  loose_supplies | {'CMU3DCoffeeGrounds'}, stands, supports_first=True)
    cakes = {m for m in present if m and m.startswith('CMU3DMapFoodCake')}
    if cakes:
        fit_piles(instances, library, variants, records, defaults, cakes, cakes,
                  {'CMU3DSteelTable','CMU3DBakedCakeCheese','CMU3DBakedPieCherry','CMU3DFoldingChair'},
                  supports_first=True)
    drops = present & {'CMU3DMapDropCMFlare', 'CMU3DMapDropRMCFlareCAS', 'CMU3DMapDropRuMCFlareWhite',
                       'CMU3DMapDropPillCanisterTricordrazine'}
    if drops:
        stands = {'CMU3DStorageRack', 'CMU3DSoroStorageRack', 'CMU3DMapCMTableWooden', 'CMU3DAlmayerTable',
                  'CMU3DSteelTable', 'CMU3DInheritedStructureCMTableWoodenGamblingCloud', 'CMU3DArchTableCounterMetal',
                  'CMU3DHandRMCShovelCloud', 'CMU3DHandRMCRadioHandheldColonyOffCloud', 'CMU3DToilet', 'CMU3DRMCSpaceCash20'}
        fit_piles(instances, library, variants, records, defaults, drops, drops, stands, supports_first=True)

    cases = {m for m in present if m and m.startswith('CMU3DMapSmallCase')}
    if cases:
        stands = {'CMU3DStorageRack', 'CMU3DSoroStorageRack', 'CMU3DPrisonTable', 'CMU3DCMReinforcedTable',
                  'CMU3DSteelTable', 'CMU3DMapCMTableWooden', 'CMU3DAlmayerTable', 'CMU3DPaperSheet',
                  'CMU3DMapSheetCardboard', 'CMU3DElectricalToolbox', 'CMU3DInteriorCMRollerBed', 'CMU3DDeskLamp',
                  'CMU3DMapAnestheticCMAnestheticTankFilled', 'CMU3DCMPenFountainInheritedMiscCloud'}
        fit_piles(instances, library, variants, records, defaults, cases, cases, stands, supports_first=True)

    printed = {m for m in present if m and m.startswith('CMU3DMapPrintBox')}
    if printed:
        stands = {'CMU3DSteelTable', 'CMU3DFancyWoodTable', 'CMU3DStorageRack', 'CMU3DMapStationRack',
                  'CMU3DSoroPrisonTable', 'CMU3DPrisonTable', 'CMU3DCMSheetMetal10', 'CMU3DMapFirstAidCase'}
        fit_piles(instances, library, variants, records, defaults, printed, printed, stands, supports_first=True)

    mugs = {m for m in present if m and m.startswith('CMU3DMapCoffeeMug')}
    if mugs:
        hosts = {"CMU3DPoorWoodTable",
                 "CMU3DFancyWoodTable",
                 "CMU3DBlackDesk",
                 "CMU3DRequisitionDesk",
                 "CMU3DMicrowave",
                 "CMU3DHandCMStampApprovedCloud",
                 "CMU3DHandCMStampDeniedCloud",
                 "CMU3DMapKeepsakeRMCStampSPP"}
        clear_coffee_edges(instances, library, variants, records, mugs)
        fit_piles(instances, library, variants, records, defaults, mugs, mugs, hosts, supports_first=True)


    station = {m for m in present if m and m.startswith('CMU3DMapStationDrink')}
    if station:
        stands = {'CMU3DConveyorBelt', 'CMU3DFancyWoodTable',
                  'CMU3DPoorWoodTable', 'CMU3DPrisonTable',
                  'CMU3DRequisitionDesk', 'CMU3DSteelTable',
                  'CMU3DBlackDesk', 'CMU3DMapCMTableWooden',
                  'CMU3DMapDinerFoodPizzaPineapple', 'CMU3DMapRMCBoxPizza',
                  'CMU3DMapRMCMarinePreparedMealRCMFish', 'CMU3DMapRMCMarinePreparedMealRCMKatsu',
                  'CMU3DMapRMCMarinePreparedMealRCMTikka', 'CMU3DRMCSpaceCash200',
                  'CMU3DCigarPrintedSmallCloud', 'CMU3DFieldRMCCeremonialSwordCloud',
                  'CMU3DFishingRodNaturalFinalCloud', 'CMU3DMapPrintedBookBartendersManual',
                  'CMU3DStunBatonCloud'}
        barriers = {'CMU3DCigarPrintedSmallCloud', 'CMU3DStunBatonCloud',
                    'CMU3DHybrisaOfficeStructuralWall', 'CMU3DHybrisaSpacePortReinforcedStructuralWall',
                    'CMU3DMapCMCrowbarRed', 'CMU3DMapDrinkStockRMCDrinkAlcoholPurpleWine',
                    'CMU3DHybrisaWall', 'CMU3DPrisonHullWall',
                    'CMU3DCounterSodaDispenser', 'CMU3DCounterBoozeDispenser',
                    'CMU3DRMCDrinkGlass', 'CMU3DMapDrinkMugBlack',
                    'CMU3DMapDrinkStockRMCDrinkAlcoholRum'}
        seat_containers(instances, library, variants, records, defaults, station, stands, barriers)


    meals = {m for m in present if m and m.startswith('CMU3DMapStationFood')}
    if meals:
        stands = {'CMU3DPrisonTable', 'CMU3DAlmayerTable', 'CMU3DFancyWoodTable',
                  'CMU3DPoorWoodTable', 'CMU3DRequisitionDesk',
                  'CMU3DSteelTable', 'CMU3DArchTable',
                  'CMU3DSoroPrisonTable', 'CMU3DStorageRack',
                  'CMU3DMapPlateFoodPlateSmall', 'CMU3DMapPlateFoodPlateSmallPlastic',
                  'CMU3DMapRMCTrayEmpty', 'CMU3DMapDinerFoodPizzaPineapple',
                  'CMU3DDecorFloorTrashbags2', 'CMU3DDecorFloorTrashbags6'}
        loose = {'CMU3DRMCFork', 'CMU3DLooseKitchenKnife',
                 'CMU3DLooseSpoon', 'CMU3DMapFoodCheeseSlice',
                 'CMU3DFoodContainerEggExtraCloud', 'CMU3DRMCFoodSnackCheeseburgerExtraCloud'}
        barriers = {'CMU3DMapCondimentSalt', 'CMU3DMapCondimentPepper', 'CMU3DHybrisaWall', 'CMU3DRMCBarrelYellow',
                    'CMU3DMapStationDrinkDrinkColaCan', 'CMU3DWeyaWaterBottle',
                    'CMU3DCoffeeGrounds', 'CMU3DTakeawayCoffee'}
        seat_containers(instances, library, variants, records, defaults, meals, stands, barriers, loose)

    engineering = {m for m in present if m and m.startswith('CMU3DMapEngineeringStock')}
    if engineering:
        stands = {'CMU3DSteelTable', 'CMU3DStorageRack',
                 'CMU3DPrisonCatwalk', 'CMU3DMapTelecomBlackBox',
                 'CMU3DSensorComputer'}
        loose = {'CMU3DMapSmallCaseCMPillCanister', 'CMU3DElectricalToolbox',
                 'CMU3DFieldCMEntrenchingToolCloud', 'CMU3DGreenMechanicalToolbox',
                 'CMU3DHandCMCrowbarCloud', 'CMU3DHandCMScrewdriverCloud',
                 'CMU3DHandCMWelderCloud', 'CMU3DHandCMWirecutterCloud',
                 'CMU3DLooseHardhatYellow', 'CMU3DMapCableCoilLV',
                 'CMU3DMapSheetCardboard', 'CMU3DPaperSheet'}
        barriers = {'CMU3DBlueFourMonitorBank', 'CMU3DSolarisReinforcedStructuralWall',
                 'CMU3DMapHybrisaDisplayWallMeterRed', 'CMU3DHybrisaResearchReinforcedStructuralWall',
                 'CMU3DStrataWall', 'CMU3DCoffeeGrounds',
                 'CMU3DMapGardenPlantBGoneSpray', 'CMU3DMapGaugeRMCES11MobileFuelCanister',
                 'CMU3DPaperBin'}
        clear_media_edges(instances, library, variants, records, engineering, barriers)
        fit_piles(instances, library, variants, records, defaults, engineering, engineering | loose, stands,
                  supports_first=True)

    utensils = {m for m in present if m and m.startswith('CMU3DMapCutlery')}
    if utensils:
        fit_piles(instances, library, variants, records, defaults, utensils,
                  utensils | {'CMU3DLoosePlasticKnife'}, {'CMU3DSoroPrisonTable'}, supports_first=True)

    loose_pills = {m for m in present if m and m.startswith('CMU3DMapPillStock')}
    if loose_pills:
        fit_piles(instances, library, variants, records, defaults, loose_pills,
                  loose_pills | {'CMU3DMapSeedPackCannabisSeeds'}, {'CMU3DPoorWoodTable'}, supports_first=True)

    devices = {m for m in present if m and m.startswith('CMU3DMapObjectiveGear')}
    if devices:
        clear_media_edges(instances, library, variants, records, devices, {'CMU3DAmberDepartmentTerminal'})
        fit_piles(instances, library, variants, records, defaults, devices,
                  devices, {'CMU3DSteelTable'}, supports_first=True)

    # CMU14 - separate loose garments using their opaque box footprints.
    garments = {m for m in present if m and m.startswith('CMU3DColonyGarment')}
    if garments:
        fit_garments(instances, library, variants, records, defaults, garments)

    # CMU14 - folded uniforms.
    uniforms = {m for m in present if m and m.startswith('CMU3DMapFoldedUniform')}
    if uniforms:
        # CMU14 - preserve saved fixture clearances.
        from folded_uniform_clearance import fit_uniforms, settle_uniforms
        uniform_layers = fit_uniforms(instances, records)
        extras = {'CMU3DMapRedHardhat', 'CMU3DBedrollFolded'}
        racks = {'CMU3DStorageRack', 'CMU3DBrownStorageRack', 'CMU3DPlanetSpiderWeb'}
        fit_piles(instances, library, variants, records, defaults, uniforms, uniforms | extras,
                  racks, supports_first=True)

    # CMU14 preserve both medical cases at a shared pivot and clear cabinet edges.
    if 'CMU3DShipWhiteMedicalCase' in present:
        chests = {'CMU3DShipWhiteMedicalCase'}
        cabinets = {m for m in present if m and m.startswith('CMU3DFireCabinetHybrisa')}
        if cabinets:
            clear_media_edges(instances, library, variants, records, chests, cabinets)
        fit_piles(instances, library, variants, records, defaults, chests, chests, set())

    if 'CMU3DMapRefuseSackTrashBag' in present:
        sacks = {'CMU3DMapRefuseSackTrashBag'}
        stands = {'CMU3DUtilityCMJanitorialCartCloud',
                  'CMU3DJanitorialMop',
                  'CMU3DHandRMCBucketJanitorialCloud',
                  'CMU3DUtilityCMWetSignCloud',
                  'CMU3DSoapBar',
                  'CMU3DStorageRack',
                  'CMU3DMapStationRack',
                  'CMU3DInheritedStructureCMCatwalkShivaCloud',
                  'CMU3DSteelTable'}
        def location(e):
            return records[e['id']]['components']['Transform'].get('parent'), *e['position']
        carts = {location(e) for e in instances if e.get('modelId') == 'CMU3DUtilityCMJanitorialCartCloud'}
        loaded = carts & {location(e) for e in instances if e.get('modelId') == 'CMU3DEmptyLightReplacerCloud'}
        for item in instances:
            if item.get('modelId') in sacks and location(item) in loaded and abs(item.get('renderYaw',item['yaw'])) < .0001:
                x,y,z = item.get('renderOffset',(0,0,0))
                item['renderOffset'] = [x-.4375,y,z]
        fit_piles(instances, library, variants, records, defaults, sacks, sacks, stands, supports_first=True)

    hearing = {m for m in present if m and m.startswith('CMU3DMapHearing')}
    if hearing:
        seat = 'CMU3DInheritedStructureCMChairOfficeWhiteCloud'
        chairs = {(records[e['id']]['components']['Transform'].get('parent'), *e['position']): e
                  for e in instances if e.get('modelId') == seat}
        for item in instances:
            if item.get('modelId') != 'CMU3DMapHearingClothingMultipleHeadphones':
                continue
            chair = chairs.get((records[item['id']]['components']['Transform'].get('parent'), *item['position']))
            if chair:
                yaw = chair.get('renderYaw', chair['yaw'])
                x,y,z = item.get('renderOffset', (0,0,0))
                item['renderOffset'] = [x+.09*math.sin(yaw), y-.09*math.cos(yaw), z]
        stands = {seat, 'CMU3DStorageRack', 'CMU3DSteelTable', 'CMU3DFieldRMCSpeedLoader357Cloud'}
        fit_piles(instances, library, variants, records, defaults, hearing, hearing, stands, supports_first=True)

    # CMU14 - preserve saved fixture clearances.
    linen = {m for m in present if m and m.startswith('CMU3DMapLinen') and m!='CMU3DMapLinenMedicalBed'}
    if linen:
        # The east-facing folding chair has its back posts at x=.20.
        # Move the .21875 cloth end one source pixel towards the seat.
        def pivot(e):
            return records[e['id']]['components']['Transform'].get('parent'), tuple(e['position'])
        seats = {pivot(e) for e in instances if e.get('modelId')=='CMU3DFoldingChair'
                 and e.get('matchKind')=='exact' and abs(math.sin(e['yaw'])+1)<.00001}
        for e in instances:
            if e.get('modelId')=='CMU3DMapLinenRMCBedsheetSoro' and pivot(e) in seats:
                x,y,z = e.get('renderOffset',(0,0,0))
                e['renderOffset'] = [x-1/32,y,z]
        fit_piles(instances, library, variants, records, defaults, linen, linen | {'CMU3DBedsheetBrown'},
                  {'CMU3DRMCBedAlt','CMU3DRMCBedDingy','CMU3DMapStationBed','CMU3DMapLinenMedicalBed',
                   'CMU3DFoldingChair'}, supports_first=True)

    gear = {m for m in present if m and m.startswith('CMU3DMapVisorsPens')}
    if gear:
        separate_visor_pairs(instances, records)
        clear_media_edges(instances, library, variants, records, gear, {'CMU3DMetalAlmayerStructuralWall'})
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: stands = {'CMU3DStorageRack','CMU3DRequisitionDesk','CMU3DStrappedCargoCase','CMU3DLargeWoodCrate'}
        stands = {'CMU3DRMCBedAlt','CMU3DStorageRack','CMU3DRequisitionDesk','CMU3DStrappedCargoCase','CMU3DLargeWoodCrate'}
        fit_piles(instances, library, variants, records, defaults, gear, gear | {'CMU3DRiotHelmetCloud'},
                  stands, supports_first=True)

    figurines = {m for m in present if m and m.startswith('CMU3DMapFigurines')}
    if figurines:
        separate_figurines(instances, records, defaults, figurines)
        fit_piles(instances, library, variants, records, defaults, figurines, figurines,
                  {'CMU3DSteelTable', 'CMU3DPrisonTable'}, supports_first=True)

    sheet_stock = {m for m in present if m and m.startswith('CMU3DMapSheetGlass')}
    if sheet_stock:
        peers = {'CMU3DInteriorRMCSheetCardboard25', 'CMU3DMapMetal30', 'CMU3DMapPlasticSmall',
                 'CMU3DMaterialLeisureGlass50Cloud', 'CMU3DPlanetIngotGold', 'CMU3DRMCSheetPlastic',
                 'CMU3DMapCrateSheetPlasteel'}
        stands = {'CMU3DMapStationRack', 'CMU3DSoroStorageRack', 'CMU3DSteelTable', 'CMU3DStorageRack', 'CMU3DPaperBin'}
        barriers = {'CMU3DAutolatheCloud', 'CMU3DWallPlastitaniumIndestructibleStructuralWall',
                    'CMU3DHybrisaSpacePortReinforcedStructuralWall'}
        # Include existing stock at the same pile so that two peers cannot be
        # lifted onto the same sheet independently or sink into the rack.
        anchors = [e for e in instances if e.get('modelId') in sheet_stock]
        local = [e for e in instances if e.get('modelId') in sheet_stock | stands | barriers or
                 e.get('modelId') in peers and any(
                     records[e['id']]['components']['Transform'].get('parent') ==
                     records[a['id']]['components']['Transform'].get('parent') and
                     e['position'][2] == a['position'][2] and
                     math.dist(e['position'][:2], a['position'][:2]) < .75 for a in anchors)]
        loose = sheet_stock | peers
        clear_media_edges(local, library, variants, records, loose, barriers)
        fit_piles(local, library, variants, records, defaults, loose, loose, stands, supports_first=True)

    # CMU14 - preserve saved fixture clearances.
    if {'CMU3DMapSupplyMaterialDurathread','CMU3DMapSupplyMaterialBones'} & present:
        separate_supply_stacks(instances,library,variants,records)

    loose_controls = [e for e in instances if e.get('looseSignalControl')]
    if loose_controls:
        obstacles = {'CMU3DMapCMSeatPilot', 'CMU3DShipHullRMCERTShuttleWallStandard21',
                     'CMU3DShipHullRMCERTShuttleWallStandard15'}
        clear_media_edges(loose_controls, library, variants, records, {e['modelId'] for e in loose_controls},
                          fixed_edges=[e for e in instances if e.get('modelId') in obstacles])
    outerwear = {m for m in present if m and m.startswith('CMU3DMapOuterwear')}
    if outerwear:
        edges = {'CMU3DStrataWall',
                  'CMU3DHybrisaRibbedWall',
                  'CMU3DReinforcedPrisonWall',
                  'CMU3DKutjevoRockBorder',
                  'CMU3DWallPlastitaniumIndestructibleStructuralWall',
                  'CMU3DDisplayRMCTargetArmored',
                  'CMU3DWoodenCoatStand',
                  'CMU3DFilingCabinet',
                  'CMU3DRMCBoxSyringe',
                  'CMU3DMapStationDrinkDrinkTeacup',
                  'CMU3DPlanetRMCTyrargoStick02',
                  'CMU3DHybrisaWall',
                  'CMU3DMapRMCRadiatorRedEast'}
        stands = {'CMU3DStorageRack',
                  'CMU3DFieldRMCMagazineLMGM60Cloud',
                  'CMU3DInheritedStructureCMChairOfficeWhiteCloud',
                  'CMU3DSteelTable',
                  'CMU3DFancyWoodTable',
                  'CMU3DPrisonCarpet',
                  'CMU3DMapStationRack',
                  'CMU3DMapVisorsPensAU14HelmetGarbRiotVisor',
                  'CMU3DMaterialLeisureRollingPinCloud',
                  'CMU3DHandRMCShovelCloud',
                  'CMU3DRMCHeadBeretTSEWorldCloud',
                  'CMU3DMapEyewearRMCGlassesAviatorsSilver',
                  'CMU3DCMHeadDressBluesWorldCloud',
                  'CMU3DLaceupShoesCloud',
                  'CMU3DMapPrintBoxBoxInflatable',
                  'CMU3DMapRMCHazardVestTMCC',
                  'CMU3DRMCBeltHolsterPistolTSEFilledL54WorldCloud',
                  'CMU3DRMCKitchenKnifeButcherInheritedMiscCloud'}
        # Center of the chair pivot reaches into the raised back. Move the
        # folded coat toward the seat front before finding its support height.
        chairs = {(records[e['id']]['components']['Transform'].get('parent'), *e['position']): e
                  for e in instances if e.get('modelId') == 'CMU3DInheritedStructureCMChairOfficeWhiteCloud'}
        for item in instances:
            if item.get('modelId') != 'CMU3DMapOuterwearRMCLabcoat':
                continue
            chair = chairs.get((records[item['id']]['components']['Transform'].get('parent'), *item['position']))
            if chair:
                yaw = chair.get('renderYaw', chair['yaw'])
                x,y,z = item.get('renderOffset', (0,0,0))
                item['renderOffset'] = [x+.12*math.sin(yaw), y-.12*math.cos(yaw), z]
        clear_media_edges(instances, library, variants, records, outerwear, edges)
        fit_piles(instances, library, variants, records, defaults, outerwear, outerwear, stands, supports_first=True)

    # CMU14 - preserve saved fixture clearances.
    goods = {m for m in present if m and m.startswith('CMU3DMapSmallGoods')}
    if goods:
        barriers = {'CMU3DHybrisaRibbedWall', 'CMU3DAmberDepartmentTerminal', 'CMU3DMapConsoleSystemsEast'}
        # CMU14 - preserve saved fixture clearances.
        # Pixel offsets measured on the jack handle, clear tabletop beside the
        # screwdriver and fax lid. Apply only at coincident, unrotated pivots.
        pda_hosts = {'CMU3DMapSundryRMCMaintenanceJack':(-1,-4),
                     'CMU3DHandCMScrewdriverCloud':(-12,6),'CMU3DFaxMachine':(0,6)}
        active_hosts = set()
        for item in instances:
            if item.get('modelId')!='CMU3DMapSmallGoodsPassengerPDA' or abs(item['yaw'])>.0001:
                continue
            parent = records[item['id']]['components']['Transform'].get('parent')
            peers = [p for p in instances if p.get('modelId') in pda_hosts and
                     abs(p.get('renderYaw',p['yaw']))<.0001 and math.dist(item['position'],p['position'])<.0001 and
                     records[p['id']]['components']['Transform'].get('parent')==parent]
            if len(peers)==1:
                active_hosts.add(peers[0]['id'])
                x,y=pda_hosts[peers[0]['modelId']]
                item['renderOffset']=[x/32,y/32,item.get('renderOffset',[0,0,0])[2]]
        separate_supply_stacks(instances, library, variants, records, small=True)
        clear_media_edges(instances, library, variants, records, goods, barriers)
        stands = {'CMU3DFancyWoodTable',
                  # CMU14 - preserve saved fixture clearances.
                  'CMU3DMapSundryRMCMaintenanceJack','CMU3DHandCMScrewdriverCloud','CMU3DFaxMachine',
                  # CMU14 - preserve saved fixture clearances.
                  'CMU3DRequisitionDesk',
                  'CMU3DSteelTable',
                  'CMU3DStorageRack',
                  'CMU3DBareClipboard',
                  'CMU3DMapOuterwearRMCCoatBomberGrey',
                  'CMU3DMapOuterwearRMCJacketCorporateBlack',
                  'CMU3DRMCShoesBlack',
                  'CMU3DCMPenClickyInheritedMiscCloud',
                  'CMU3DHandRMCRadioHandheldColonyOffCloud',
                  'CMU3DLooseWrench',
                  'CMU3DMapDropCMFlare',
                  'CMU3DMapFoodCakeOrangeSlice',
                  'CMU3DMapPrintedBookBase',
                  'CMU3DPaperSheet',
                  'CMU3DRMCBoxHandcuffs',
                  'CMU3DRMCSpaceCash100'}
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: fit_piles(instances, library, variants, records, defaults, goods, goods, stands, supports_first=True)
        contacts = [e for e in instances if e.get('modelId') not in pda_hosts or e['id'] in active_hosts]
        fit_piles(contacts, library, variants, records, defaults, goods, goods, stands, supports_first=True)
        # CMU14 - preserve saved fixture clearances.
        place_medical_rack_stock(instances, library, records)
    # CMU14 - portable tanks.
    tanks = {m for m in present if m and m.startswith('CMU3DMapPortableAir')}
    if tanks:
        tank_peers = {'CMU3DInteriorCMStasisBagFolded', 'CMU3DMapEyewearRMCGlassesReagentHUDGlasses'}
        fit_piles(instances, library, variants, records, defaults, tanks, tanks | tank_peers,
                  {'CMU3DSteelTable', 'CMU3DStorageRack'}, supports_first=True)

    # CMU14 - saved pastry and candy display.
    sweets = {m for m in present if m and m.startswith('CMU3DMapSweet')}
    if sweets:
        pocket = 'CMU3DMapSweetRMCFoodDonkpocket'
        clear_media_edges(instances, library, variants, records, {pocket},
                          {'CMU3DPottedPlant1','CMU3DMapLooseTelephone'})
        clear_media_edges(instances, library, variants, records, {'CMU3DMapSweetFoodBakedCookie'}, {'CMU3DMicrowave'})
        drops = 'CMU3DMapSweetCMUMREFoodTWELemonDropCandy'
        # Eight identical drops share one pivot. Give each a separate
        # position on the same shelf in source allocation order.
        for host in instances:
            if host.get('modelId') not in ('CMU3DMapStationRack','CMU3DSteelTable'):
                continue
            rack = host['modelId']=='CMU3DMapStationRack'
            x,y,z = host['position']
            parent = records[host['id']]['components']['Transform'].get('parent')
            group = [item for item in instances if item.get('modelId')==(drops if rack else pocket)
                     and records[item['id']]['components']['Transform'].get('parent')==parent
                     and item['position'][2]==z and abs(item.get('renderYaw',item['yaw']))<.0001
                     and max(abs(item['position'][0]-x),abs(item['position'][1]-y)) <= (0 if rack else .5)]
            if rack and len(group)==8:
                order = map_allocation_order(records,{i['id'] for i in group})
                for index,item in enumerate(sorted(group,key=lambda i:order[i['id']])):
                    item['renderOffset'] = [(index%4-1.5)*.192,(.5-index//4)*.192,item.get('renderOffset',(0,0,0))[2]]
            elif not rack and len(group)==3:
                # Separate the two overlapping pastry edges on the tabletop.
                low,mid,high = sorted(group,key=lambda i:i['position'][1])
                for item,sign in ((low,-1),(high,1)):
                    dx,dy,dz = item.get('renderOffset',(0,0,0))
                    dy += sign*max(0,.252-abs(item['position'][1]-mid['position'][1]))
                    item['renderOffset'] = [dx,dy,dz]
        fit_piles(instances,library,variants,records,defaults,sweets,
                  sweets | {'CMU3DMapStationFoodFoodBreadBun'},
                  {'CMU3DSteelTable','CMU3DMapStationRack','CMU3DFloorVentPump'},supports_first=True)

    # CMU14 - dropped toy appearance and placement.
    # CMU14 - chair and cabinet support for dropped toys.
    if 'CMU3DMapStationFixtureChairWood' in present and 'CMU3DPlanetBlackConnectedCarpet' in present:
        wood = {'CMU3DMapStationFixtureChairWood'}
        fit_piles(instances, library, variants, records, defaults, wood, wood,
                  {'CMU3DPlanetBlackConnectedCarpet'}, supports_first=True, gap=0)

    toys = {m for m in present if m and m.startswith('CMU3DMapToy')}
    if toys:
        toy_peers = {'CMU3DMapLapelPinLesbian', 'CMU3DMapLapelPinTrans', 'CMU3DMapBottledDrinkBeerBottleFull', 'CMU3DCMPenClickyInheritedMiscCloud'}
        stands = {'CMU3DMapStationFixtureChairWood', 'CMU3DShopCabinetShipChess',
                  'CMU3DMapCMChairAlt', 'CMU3DComfyChairAlpha', 'CMU3DFoldingChair', 'CMU3DChair', 'CMU3DWoodCouchEnd', 'CMU3DToilet', 'CMU3DRMCBedBunkBlue', 'CMU3DSteelTable', 'CMU3DMapStationBed', 'CMU3DBedroll', 'CMU3DBedsheetBrown', 'CMU3DPaperBin'}
        # Keep toys on the seats. Backrests and cisterns block the rear
        # edge of the cushion but cannot support the middle of a toy.
        seats = {'CMU3DMapStationFixtureChairWood', 'CMU3DMapCMChairAlt', 'CMU3DComfyChairAlpha', 'CMU3DFoldingChair', 'CMU3DChair', 'CMU3DWoodCouchEnd', 'CMU3DToilet'}
        edges = []
        backs = {}
        for host in instances:
            model = host.get('modelId')
            if model in {'CMU3DStrataWall', 'CMU3DPlanetTerrainStrataDirtyIce'}:
                edges.append(host)
            elif model in seats:
                key = ('toySeat', host['id'])
                parts = variants.get(host.get('geometryKey'),library[model]['parts'])
                backs[key] = [p for p in parts if vector(p['min'])[1] > 0 and vector(p['max'])[2] > .65]
                if backs[key]:
                    edges.append(dict(host,geometryKey=key))
        # Seat the center of mass over the blanket, clear of pillows and rails.
        for host in instances:
            if host.get('modelId') not in ('CMU3DMapStationBed','CMU3DRMCBedBunkBlue'):
                continue
            hx,hy,hz = host['position']
            for toy in instances:
                if toy.get('modelId') not in toys:
                    continue
                x,y,z = toy['position']
                if hz != z or records[host['id']]['components']['Transform'].get('parent') != records[toy['id']]['components']['Transform'].get('parent'):
                    continue
                if (host['modelId']=='CMU3DMapStationBed' and x==hx and y==hy and
                        toy['modelId'] in ('CMU3DMapToyCMPlushieBase','CMU3DMapToyPlushieAtmosian')):
                    dx,dy = -.096,-.12
                elif host['modelId']=='CMU3DRMCBedBunkBlue' and toy['modelId']=='CMU3DMapToyPlushieMoth' and math.hypot(hx-x,hy-y)<.36:
                    dx,dy = -.09,.015625
                else:
                    continue
                yaw = host.get('renderYaw',host['yaw'])
                c,s = math.cos(yaw),math.sin(yaw)
                toy['renderOffset'] = [hx-x+dx*c-dy*s,hy-y+dx*s+dy*c,toy.get('renderOffset',(0,0,0))[2]]
        clear_media_edges(instances, library, variants | backs, records, toys, fixed_edges=edges)
        fit_piles(instances, library, variants, records, defaults, toys, toys | toy_peers, stands, supports_first=True)

    # CMU14 - handwear.
    # CMU14 - workshop tools on floors, racks and catwalks.
    work_tools = {m for m in present if m and m.startswith('CMU3DMapWorkTool')}
    if work_tools:
        tool_peers = {'CMU3DHandCMScrewdriverCloud', 'CMU3DCryoxadoneBeakerSmallDrinksExtraCloud',
                      'CMU3DCMSheetMetal10', 'CMU3DMapEyewearRMCHippieGlassesMidnight',
                      'CMU3DMapRMCHelmetWelding'}
        clear_media_edges(instances, library, variants, records, work_tools,
                          {'CMU3DWallPlastitaniumIndestructibleStructuralWall'})
        fit_piles(instances, library, variants, records, defaults, work_tools, work_tools | tool_peers,
                  {'CMU3DMapStationRack', 'CMU3DInheritedStructureRMCCatwalkHybrisaCloud',
                   'CMU3DMetalCatwalk', 'CMU3DSoroStorageRack'}, supports_first=True)

    handwear = {m for m in present if m and m.startswith('CMU3DMapHandwear')}
    if handwear:
        peers = {'CMU3DMapPlankSingles', 'CMU3DFieldAU14TeleBatonCloud', 'CMU3DMapOuterwearRMCHydroApron',
                  'CMU3DMapCMCrowbarRed', 'CMU3DTaserCloud', 'CMU3DMaterialLeisureRollingPinCloud',
                  'CMU3DMapRMCWeldingGoggles', 'CMU3DGenericHeadsetCloud', 'CMU3DMapFieldBinoculars',
                  'CMU3DHandRMCShovelCloud'}
        stands = {'CMU3DSteelTable', 'CMU3DSoroPrisonTable', 'CMU3DStorageRack',
                  'CMU3DFancyWoodTable', 'CMU3DPoorWoodTable', 'CMU3DPrisonTable',
                  'CMU3DMapStationRack', 'CMU3DHydroponicsTray', 'CMU3DDeskLamp'}
        clear_media_edges(instances, library, variants, records, handwear, {'CMU3DReinforcedPrisonWall', 'CMU3DCameraTerminalNorth'})
        fit_piles(instances, library, variants, records, defaults, handwear,
                  handwear | peers, stands, supports_first=True)

    # CMU14 - saved map fixtures.
    # CMU14 prior: periodical = {m for m in present if m and m.startswith('CMU3DMapPeriodical')}
    periodical = {m for m in present if m and (m.startswith('CMU3DMapPeriodical') or m == 'CMU3DMapCarryBagPouchSmallDrop')}
    if periodical:
        stands = {'CMU3DBedsheetGreen', 'CMU3DSteelTable',
                 'CMU3DBed', 'CMU3DPrisonTable',
                 'CMU3DRequisitionDesk'}
        # CMU14 - saved map fixtures.
        # CMU14 prior: loose = {'CMU3DRMCMagazineBootsN113PrintedSmallCloud', 'CMU3DUtilityRMCBinocularsCivCloud',
        loose = {'CMU3DRMCSpaceCash1000', 'CMU3DRMCMagazineBootsN113PrintedSmallCloud', 'CMU3DUtilityRMCBinocularsCivCloud',
                 'CMU3DMapLockerWearRMCArmorVest'}
        barriers = {'CMU3DHybrisaRibbedWall', 'CMU3DPersonalDesktop'}
        clear_media_edges(instances, library, variants, records, periodical, barriers)
        fit_piles(instances, library, variants, records, defaults, periodical, periodical | loose, stands,
                  supports_first=True)

    # Some writing desks save several pens, a bin and a lamp at the same
    # pivot. Keep the bin on its shelf and move the lamp clear of the pens.
    desk_set = {'CMU3DPen','CMU3DPaperBin','CMU3DDeskLamp','CMU3DCMReinforcedTable'}
    if desk_set <= present:
        desks = defaultdict(list)
        for e in instances:
            if e.get('modelId') in desk_set and e.get('matchKind') == 'exact':
                parent = records[e['id']]['components']['Transform'].get('parent')
                desks[parent,tuple(e['position'])].append(e)
        for group in desks.values():
            if {e['modelId'] for e in group} != desk_set:
                continue
            clear_media_edges(group, library, variants, records, {'CMU3DDeskLamp'}, {'CMU3DPaperBin','CMU3DPen'})
            fit_piles(group, library, variants, records, defaults, {'CMU3DPen'}, {'CMU3DPen'},
                      {'CMU3DPaperBin','CMU3DCMReinforcedTable'}, supports_first=True)
    letterhead = {m for m in present if m and m.startswith('CMU3DMapLetterhead')}
    if letterhead:
        stands = {'CMU3DSteelTable', 'CMU3DStorageRack',
                 'CMU3DPrisonTable', 'CMU3DRequisitionDesk',
                 'CMU3DFancyWoodTable'}
        loose = {'CMU3DPen', 'CMU3DPlanetRMCPaperScrapProp'}
        barriers = {'CMU3DDirectionalReinforcedWindow', 'CMU3DPersonalDesktop',
                 'CMU3DMapRMCBriefcase', 'CMU3DShivaReinforcedFabStructuralWall',
                 'CMU3DDeskLamp'}
        # A pen and loose scrap can both lie on a printed form. Keep
        # their relative stock order, including their contact with each other.
        def desk(e):
            return records[e['id']]['components']['Transform'].get('parent'), e['position'][2]
        sheets = [e for e in instances if e.get('modelId') in letterhead and e.get('matchKind') == 'exact']
        nearby = [e for e in instances if e.get('modelId') in loose and e.get('matchKind') == 'exact' and
                  any(desk(e) == desk(p) and math.dist(e['position'],p['position']) < .4 for p in sheets)]
        # A standing radio shares the lamp side of the same desk at Fort McNeil.
        radios = [e for e in instances if e.get('modelId') == radio and e.get('matchKind') == 'exact' and
                  any(desk(e) == desk(p) and math.dist(e['position'],p['position']) < .8 for p in sheets)]
        if radios:
            lamps = [e for e in instances if e.get('modelId') == 'CMU3DDeskLamp']
            clear_media_edges(radios, library, variants, records, {radio}, fixed_edges=lamps)
        group = sheets + nearby + [e for e in instances if e.get('modelId') in stands | barriers]
        clear_media_edges(group, library, variants, records, letterhead | loose, barriers)
        fit_piles(group, library, variants, records, defaults, letterhead | loose, letterhead | loose, stands,
                  supports_first=True)

    officepaper = {m for m in present if m and m.startswith('CMU3DMapOfficePaper')}
    if officepaper:
        stands = {'CMU3DSteelTable', 'CMU3DAlmayerTable',
                 'CMU3DPoorWoodTable'}
        loose = {'CMU3DFolderRed', 'CMU3DFolderYellow'}
        barriers = {'CMU3DPersonalDesktop', 'CMU3DRotaryPhone'}
        clear_media_edges(instances, library, variants, records, officepaper, barriers)
        fit_piles(instances, library, variants, records, defaults, officepaper, officepaper | loose, stands,
                  supports_first=True)

        # The desktop occupies half of the single worktop. Fit the phone
        # and both folders beside it. Keep the book on top of the desktop.
        layout = {'CMU3DPersonalDesktop':(-7,0),'CMU3DMapPrintedBookBase':(-7,0),
                  'CMU3DRotaryPhone':(8,10),'CMU3DFolderYellow':(8,-6),
                  'CMU3DMapOfficePaperBoxFolderGreen':(8,-6)}
        desk_models = set(layout) | {'CMU3DSteelTable'}
        if desk_models <= present:
            worktops = defaultdict(list)
            for e in instances:
                if e.get('modelId') not in desk_models or e.get('matchKind') != 'exact':
                    continue
                yaw = e.get('renderYaw',e['yaw'])
                if e['modelId'] == 'CMU3DPersonalDesktop':
                    yaw += math.pi/2
                if abs(math.remainder(yaw, math.tau)) < .0001:
                    worktops[records[e['id']]['components']['Transform'].get('parent'),tuple(e['position'])].append(e)
            for group in worktops.values():
                if len(group) != len(desk_models) or {e['modelId'] for e in group} != desk_models:
                    continue
                for e in group:
                    if e['modelId'] in layout:
                        x,y = layout[e['modelId']]
                        e['renderOffset'] = [x/32,y/32,0]
                        e.pop('support',None)
                fit_piles(group, library, variants, records, defaults, set(layout), set(layout), {'CMU3DSteelTable'},
                          supports_first=True)
    # CMU14 - preserve saved fixture clearances.


    # CMU14 - preserve saved fixture clearances.
    if 'CMU3DMapProduceProcessor' in present and 'CMU3DFishingRodNaturalFinalCloud' in present:
        place_processor_equipment(instances, library, records)
    if 'CMU3DMapDialysis' in present:
        place_dialysis(instances, library, records, defaults)

    if 'CMU3DMapFoldedIV' in present:
        place_training_sets(instances, library, variants, records, 'CMU3DMapFoldedIV')

    if 'CMU3DMapCPRDummy' in present:
        place_training_sets(instances, library, variants, records)
    # CMU14 - preserve saved fixture clearances.

    if uniforms:
        settle_uniforms(uniform_layers, library, variants)

    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: if any(m and m.startswith(('CMU3DMapHeadwear','CMU3DMapUSMCDeskFlag')) for m in present):
    # CMU14 - account for the saved cash stack and its draw order.
    # CMU14 prior: if any(m and m.startswith(('CMU3DMapHeadwear','CMU3DMapUSMCDeskFlag','CMU3DMapTravelKit')) for m in present):
    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: if 'CMU3DRMCSpaceCash100' in present or any(m and m.startswith(('CMU3DMapHeadwear','CMU3DMapUSMCDeskFlag','CMU3DMapTravelKit')) for m in present):
    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: if {'CMU3DRMCSpaceCash100', 'CMU3DSoroPrisonTable'} & present or any(m and m.startswith(('CMU3DMapHeadwear','CMU3DMapUSMCDeskFlag','CMU3DMapTravelKit')) for m in present):
    if {'CMU3DRMCSpaceCash100', 'CMU3DSoroPrisonTable', 'CMU3DReduxRMCPowerCellHigh', 'CMU3DHandCMWelderCloud'} & present or any(m and m.startswith(('CMU3DMapHeadwear','CMU3DMapUSMCDeskFlag','CMU3DMapTravelKit')) for m in present):
        from headwear_placement import apply as place_headwear
        place_headwear(instances, library, variants, records, defaults)
    # CMU14 - preserve saved fixture clearances.
    if any(m and m.startswith('CMU3DMapChitinCoin') for m in present):
        place_chitin_coins(instances,records,library)

# CMU14 - preserve saved fixture clearances.
# CMU14 - preserve saved fixture clearances.




def place_chitin_coins(instances, records, library):
    # The south glazing reaches two pixels north of the pivot. Fan the two
    # columns above that edge, with the lowest source Y painted last.
    from sprite_states import vector2
    table = 'CMU3DHunterTablePrison1tileendtableWest'
    groups = defaultdict(list)
    for e in instances:
        name = e.get('modelId') or ''
        if e.get('matchKind') != 'exact' or not (name.startswith('CMU3DMapChitinCoin') or name == table):
            continue
        parent = records[e['id']]['components']['Transform'].get('parent')
        groups[parent,tuple(e['position'])].append(e)
    for group in groups.values():
        if not any(e['modelId'] == table for e in group):
            continue
        columns = defaultdict(list)
        for e in group:
            if e['modelId'] != table:
                x,y = vector2(library[e['modelId']]['groundOffset'])
                columns[x].append((y,e))
        for x,items in columns.items():
            for rank,(y,e) in enumerate(sorted(items,key=lambda p:(-p[0],p[1]['id']))):
                e['renderOffset'] = [x, (max(8.25,min(11.25,y*32)) if len(items)==1 else
                                         11.25-3*rank/(len(items)-1))/32,round(.862+.026*rank,6)]


def place_processor_equipment(instances, library, records):
    processor = 'CMU3DMapProduceProcessor'
    rod = 'CMU3DFishingRodNaturalFinalCloud'
    def location(e):
        return records[e['id']]['components']['Transform'].get('parent'), tuple(e['position'])

    contacts = [e for e in instances if e.get('modelId') in (processor, rod)
                and e.get('matchKind') == 'exact' and abs(e['yaw']) < .0001]
    hosts = {location(e): e for e in contacts if e['modelId'] == processor}
    for e in contacts:
        if e['modelId'] != rod or (host := hosts.get(location(e))) is None:
            continue
        dx, dy, h = e.get('renderOffset', (0, 0, 0))
        top = max(vector(p['max'])[2] for p in library[processor]['parts'])
        e['renderOffset'] = [dx, dy, max(h, top - .0325)]
        e['support'] = dict(entity=host['id'], height=top, method='processor cover and rear return')


def place_dialysis(instances, library, records, defaults):
    unit = 'CMU3DMapDialysis'
    lamp = 'CMU3DRMCRecharger'
    gel = 'CMU3DMapSurgeryToolCMBoneGel'
    lenses = 'CMU3DMapEyewearRMCGlassesReagentHUDGlasses'
    tank = 'CMU3DMapGaugeCMMiniTank'
    defib = 'CMU3DPortableDefibrillator'
    desk = 'CMU3DAlmayerTable'
    steel = 'CMU3DSteelTable'
    groups = defaultdict(lambda:defaultdict(list))
    for e in instances:
        name = e.get('modelId')
        if name not in (unit,lamp,gel,lenses,tank,defib,desk,steel) or e.get('matchKind')!='exact' or abs(e['yaw'])>.00001:
            continue
        x,y,z=e['position']
        transform = records[e['id']]['components']['Transform']
        x,y = vector(transform.get('pos',(x,y)))
        groups[transform.get('parent'),z,math.floor(x),math.floor(y)][name].append(e)
    order = map_allocation_order(records,{e['id'] for g in groups.values() for e in g[unit]})
    def key(e):
        return (*source_order(e,defaults[e['prototype']]['Sprite'])[:-1],order[e['id']])
    for g in groups.values():
        if not g[unit]:
            continue
        units = sorted(g[unit],key=key)
        e = units[0]
        height = e.get('renderOffset',(0,0,0))[2]
        if height<=0:
            continue
        if len(units)==2 and g[desk] and g[defib]:
            x,y,_ = g[desk][0]['position']
            for row in units:
                row['renderOffset'] = [x-row['position'][0],y-.28125-row['position'][1],height]
                height += max(vector(p['max'])[2] for p in library[unit]['parts'])+.002
        elif len(units)==1 and g[steel]:
            x,y,_ = g[steel][0]['position']
            e['renderOffset'] = [x-e['position'][0],y-e['position'][1],height]
        elif len(units)==1 and len(g[tank])==2 and len(g[lenses])==2:
            top = (max(a.get('renderOffset',(0,0,0))[2] for a in g[lenses]) +
                   max(vector(p['max'])[2] for p in library[lenses]['parts']))
            if top >= height:
                e['renderOffset'] = [.15625,-.125,top+.002]
        elif len(units)==1 and len(g[lamp])==1 and len(g[gel])==1:
            g[lamp][0]['renderOffset'] = [0,.3125,height]
            e['renderOffset'] = [0,-.28125,height]
            top = max(vector(p['max'])[2] for p in library[unit]['parts'])
            g[gel][0]['renderOffset'] = [0,-.1875,height+top+.002]


def place_training_sets(instances, library, variants, records, dummy='CMU3DMapCPRDummy'):
    """Stack packed IV stands and training molds. Keep the tall light replacer beside the cartons."""
    lamp, box = 'CMU3DEmptyLightReplacerCloud', 'CMU3DRMCBoxBodyBag'
    groups = defaultdict(list)
    for item in instances:
        model = item.get('modelId')
        if model not in (dummy,lamp,box) or item.get('matchKind') != 'exact' or abs(item['yaw'])>.00001:
            continue
        parts = variants.get(item.get('geometryKey'),library[model]['parts'])
        if model == 'CMU3DMapCPRDummy' and min(vector(p['min'])[1] for p in parts)<-.3:
            continue
        parent = records[item['id']]['components']['Transform'].get('parent')
        groups[parent,tuple(item['position'])].append((item, max(vector(p['max'])[2] for p in parts)))
    order = map_allocation_order(records,{e['id'] for group in groups.values() for e,_ in group})
    for group in groups.values():
        counts = Counter(e['modelId'] for e,_ in group)
        if not counts[dummy] or len(group)<2:
            continue
        mixed = dummy=='CMU3DMapCPRDummy' and counts[lamp]==1 and counts[box]>0
        if not mixed and counts[dummy]!=len(group):
            continue
        height = min(e.get('renderOffset',(0,0,0))[2] for e,_ in group if e['modelId']==dummy)
        if mixed and height<=0:
            continue
        shifts = {dummy:(-.25,0),lamp:(.21875,-.25),box:(.21875,.125)}
        tops = {}
        for item,h in sorted(group,key=lambda pair: order[pair[0]['id']]):
            model = item['modelId']
            x,y = shifts[model] if mixed else (0,0)
            z = tops.get(model,height)
            item['renderOffset'] = [x,y,z]
            tops[model] = round(z+h+.002,6)


def seat_containers(instances, library, variants, records, defaults, containers, stands, barriers, peers=frozenset()):
    # Stand the containers side by side. Once seated, each footprint is
    # fixed for the remaining containers in the same display.
    seated = [e for e in instances if e.get('modelId') in barriers]
    for item in sorted((e for e in instances if e.get('modelId') in containers),
                       key=lambda e: (e['modelId'].endswith('FoodSaladCaesar'), e['modelId'], -e['position'][0], e['position'][1])):
        clear_media_edges([item], library, variants, records, containers, fixed_edges=seated)
        dx,dy,_ = item.get('renderOffset',(0,0,0))
        x,y,z = item['position']
        if item['modelId']=='CMU3DMapStationFoodFoodBowlBigTrash' and (dx or dy) and not item.get('renderYaw',item['yaw']):
            # A bowl displaced by a barrel can perch on a sloping sack.
            # Center its painted footprint over the pile to bear on the knot.
            for pile in instances:
                if pile.get('modelId')!='CMU3DDecorFloorTrashbags6' or pile.get('matchKind')!='exact':
                    continue
                px,py,pz = pile['position']
                if (z==pz and max(abs(px-x-dx),abs(py-y-dy))<.25 and
                        records[pile['id']]['components']['Transform'].get('parent')==
                        records[item['id']]['components']['Transform'].get('parent')):
                    dx,dy = px-x,py-y+3/32
                    item['renderOffset'][:2] = dx,dy
                    break
        # Loose ingredients retain stock stacking. Bowls need adjacent bases.
        if not peers or item['modelId'].startswith(('CMU3DMapStationFoodFoodSoup','CMU3DMapStationFoodFoodSalad')):
            seated.append(dict(item, position=[x+dx,y+dy,z]))
    fit_piles(instances, library, variants, records, defaults, containers, containers | peers, stands,
              supports_first=True)


def clear_coffee_edges(instances, library, variants, records, mugs):
    # Move only the rendered bowl clear of the adjacent wall, screen or cup.
    # Flat desk items and the counter beneath remain independent supports.
    north = {"CMU3DMetalAlmayerStructuralWall",
                 "CMU3DCameraTerminalEast",
                 "CMU3DDrinkMugOneDrinksExtraCloud"}
    east = {"CMU3DUtilityRMCBinocularsCivCloud",
                 "CMU3DSecurityCRTTerminal",
                 "CMU3DRMCCoffeeCupFilledDrinksExtraCloud"}
    edges = [v for v in instances if v.get('modelId') in north | east and abs(v.get('renderYaw', v['yaw'])) < .0001]
    for item in instances:
        if item.get('modelId') not in mugs or abs(item['yaw']) >= .0001:
            continue
        x, y, z = item['position']
        dx, dy, h = item.get('renderOffset', (0,0,0))
        for edge in edges:
            if records[edge['id']]['components']['Transform'].get('parent') != records[item['id']]['components']['Transform'].get('parent'):
                continue
            hx, hy, hz = edge['position']
            if hz != z or abs(x-hx)>1 or abs(y-hy)>1:
                continue
            above = edge['modelId'] in north or (edge['modelId'] == 'CMU3DRMCCoffeeCupFilledDrinksExtraCloud' and hy-y > abs(hx-x))
            if (hy-y if above else hx-x) <= .1:
                continue
            for a in variants.get(item.get('geometryKey'), library[item['modelId']]['parts']):
                lo, hi = vector(a['min']), vector(a['max'])
                for b in variants.get(edge.get('geometryKey'), library[edge['modelId']]['parts']):
                    low, high = vector(b['min']), vector(b['max'])
                    bh = edge.get('renderOffset', (0,0,0))[2]
                    if h+lo[2]>=bh+high[2] or h+hi[2]<=bh+low[2]:
                        continue
                    if above and x+lo[0]<hx+high[0] and x+hi[0]>hx+low[0]:
                        dy = min(dy, hy-y+low[1]-hi[1]-.002)
                    if not above and y+lo[1]<hy+high[1] and y+hi[1]>hy+low[1]:
                        dx = min(dx, hx-x+low[0]-hi[0]-.002)
        if dx or dy:
            item['renderOffset'] = [dx,dy,h]


def clear_cylinder_edges(instances, library, variants, records, tanks):
    # West and north wall faces bound the medical counter. A tall cleaning
    # bottle stands on its south edge. Keep cylinders on the counter.
    west = {'CMU3DHybrisaMedicalWall','CMU3DSolarisReinforcedStructuralWall'}
    north = 'CMU3DHybrisaResearchReinforcedStructuralWall'
    south = 'CMU3DEmptyLightReplacerCloud'
    edges = [e for e in instances if e.get('modelId') in west | {north,south} and abs(e['yaw']) < .0001]
    for item in instances:
        if item.get('modelId') not in tanks or abs(item['yaw']) >= .0001:
            continue
        x,y,z = item['position']
        dx,dy,h = item.get('renderOffset',(0,0,0))
        for edge in sorted(edges, key=lambda v: v['modelId']==south):
            if records[edge['id']]['components']['Transform'].get('parent') != records[item['id']]['components']['Transform'].get('parent'):
                continue
            hx,hy,hz = edge['position']
            side = edge['modelId']
            if (hz!=z or abs(x-hx)>1 or abs(y-hy)>1 or
                    (side in west and x<=hx) or (side==north and y>=hy) or (side==south and y<=hy)):
                continue
            for a in variants.get(item.get('geometryKey'), library[item['modelId']]['parts']):
                lo,hi = vector(a['min']),vector(a['max'])
                for b in variants.get(edge.get('geometryKey'), library[side]['parts']):
                    low,high = vector(b['min']),vector(b['max'])
                    bh = edge.get('renderOffset',(0,0,0))[2]
                    if h+lo[2]>=bh+high[2] or h+hi[2]<=bh+low[2]:
                        continue
                    if side in west and y+lo[1]<hy+high[1] and y+hi[1]>hy+low[1]:
                        dx = max(dx,hx-x+max(.5,high[0])-lo[0]+.002)
                    if x+dx+lo[0]<hx+high[0] and x+dx+hi[0]>hx+low[0]:
                        if side==north:
                            dy = min(dy,hy-y+min(-.5,low[1])-hi[1]-.002)
                        if side==south:
                            dy = max(dy,hy-y+high[1]-lo[1]+.002)
        if dx or dy:
            item['renderOffset'] = [dx,dy,h]


def clear_keepsake_edges(instances, library, variants, records):
    # Upright ribs extend past the cell edge. A closed pleated curtain also
    # reaches into the last row of the centred 500-dollar bundle.
    blockers = [e for e in instances if e.get('modelId') in (
        'CMU3DHybrisaRibbedWall', 'CMU3DCurtainRMCCurtainRedClosed') and abs(e['yaw']) < .0001]
    for e in instances:
        stamp = e.get('modelId') == 'CMU3DMapKeepsakeAU14StampApproved'
        if not stamp and e.get('modelId') != 'CMU3DRMCSpaceCash500':
            continue
        if abs(e.get('renderYaw',e['yaw'])) >= .0001:
            continue
        x,y,z = e['position']
        parts = variants.get(e.get('geometryKey'),library[e['modelId']]['parts'])
        dx,dy,h = e.get('renderOffset',(0,0,0))
        for host in blockers:
            if records[host['id']]['components']['Transform'].get('parent') != records[e['id']]['components']['Transform'].get('parent'):
                continue
            hx,hy,hz = host['position']
            if hz != z:
                continue
            edges = library[host['modelId']]['parts']
            if stamp and host['modelId'] == 'CMU3DHybrisaRibbedWall' and .5 <= hx-x < 1 and abs(hy-y)<.5:
                dx = min(dx,hx-x+min(vector(p['min'])[0] for p in edges)-max(vector(p['max'])[0] for p in parts)-.002)
            if not stamp and host['modelId'] == 'CMU3DCurtainRMCCurtainRedClosed' and abs(hx-x)<.0001 and abs(hy-y)<.0001:
                dy = max(dy,max(vector(p['max'])[1] for p in edges)-min(vector(p['min'])[1] for p in parts)+.002)
        if dx or dy:
            e['renderOffset'] = [dx,dy,h]


def clear_chair_caps(instances, library, variants, records, cap_models):
    """Keep a cap on its chair when the adjacent wall panel extends beyond its tile."""
    from layout import back_wall_mount_offset

    def pose(item):
        x, y, _ = item['position']
        dx, dy, height = item.get('renderOffset', (0, 0, 0))
        return x + dx, y + dy, height, item.get('renderYaw', item['yaw'])

    def parts(item):
        return variants.get(item.get('geometryKey'), library[item['modelId']]['parts'])

    chairs = {item['id']: item for item in instances if item.get('modelId') == 'CMU3DFoldingChair'}
    caps = [(item, chairs[host]) for item in instances if item.get('modelId') in cap_models
            and (host := (item.get('support') or {}).get('entity')) in chairs]
    if not caps:
        return
    walls = [item for item in instances if item.get('modelId') == 'CMU3DHybrisaRibbedWall']
    for cap, chair in caps:
        x, y, height, yaw = pose(cap)
        # The solid bill and crown follow the painted texels. The rectangular finishes
        # include transparent corners that can extend farther than the material.
        solid = [part for part in parts(cap) if not part.get('surface')]
        chair_pose = pose(chair)
        for wall in walls:
            if (records[wall['id']]['components']['Transform'].get('parent') !=
                    records[cap['id']]['components']['Transform'].get('parent')):
                continue
            wx, wy, wz, wall_yaw = pose(wall)
            if abs(wx - x) > 1 or abs(wy - y) > 1:
                continue
            offset = back_wall_mount_offset(solid, yaw, parts(wall), wall_yaw,
                                            (wx - x, wy - y), height_offset=height - wz, clearance=.002)
            if not offset or math.hypot(*offset[:2]) >= .5 / 32:
                continue
            moved = (x + offset[0], y + offset[1], height, yaw)
            gaps = (height + vector(box['min'])[2] - chair_pose[2] - contact[1]
                    for box in solid for support in parts(chair)
                    if (contact := vertical_range_over_box(support, chair_pose, box, moved, exclude_touch=True)))
            if abs(min(gaps, default=math.inf) - .002) < 1e-5:
                dx, dy, _ = cap['renderOffset']
                cap['renderOffset'] = [round(dx + offset[0], 6), round(dy + offset[1], 6), height]
                break
# CMU14 - preserve saved fixture clearances.


# CMU14 - preserve saved fixture clearances.
def place_medical_rack_stock(instances, library, records):
    # The top platform is occupied by a row of tanks. Stack at most two on each open shelf.
    def cell(item):
        return (records[item['id']]['components']['Transform'].get('parent'),
                *map(math.floor,item['position'][:2]))
    items = [e for e in instances if e.get('modelId') in
             ('CMU3DMapSmallGoodsCMHypospray','CMU3DMapSmallGoodsCMHyposprayWithVial')
             and e.get('matchKind')=='exact' and abs(e.get('renderYaw',e['yaw']))<.0001]
    if not items:
        return
    tanks = {cell(e) for e in instances if e.get('modelId')=='CMU3DMapGaugeCMMiniTank'}
    for rack in instances:
        if (rack.get('modelId')!='CMU3DStorageRack' or abs(rack.get('renderYaw',rack['yaw']))>.0001 or
                cell(rack) not in tanks):
            continue
        stock = sorted((e for e in items if cell(e)==cell(rack)),
                       key=lambda e:e.get('renderOffset',[0,0,0])[2])
        shelves = sorted((vector(p['max'])[2] for p in library[rack['modelId']]['parts']
                          if p['label']=='open shelf'),reverse=True)
        if len(stock)>2*len(shelves):
            continue
        x,y,_=rack['position']
        for i,e in enumerate(stock):
            if i%2==0:
                host,top=rack,shelves[i//2]
            a,b,_=e['position']
            z=round(top+.002,6)
            e['renderOffset']=[x-a,y-b+.075,z]
            e['support']=dict(entity=host['id'],height=top,method='open medical rack shelf')
            host,top=e,round(z+max(vector(p['max'])[2] for p in library[e['modelId']]['parts']),6)


def separate_supply_stacks(instances, library, variants, records, *, small=False):
    """Slide a loose stack clear of the adjacent sheet by the nearest whole source pixel."""
    movable = {'CMU3DMapSupplyMaterialBones','CMU3DMapSupplyMaterialDurathread'}
    fixed = {'CMU3DMapSupplyMaterialDiamond','CMU3DMapSheetGlassSheetClockworkGlass','CMU3DMapSheetGlassSheetPaper'}
    if small:
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: movable = {'CMU3DMapSmallGoods'+name for name in ('Sunglasses','ShipKey','ColonyKey','WeYaKey')}
        movable = {'CMU3DMapSmallGoods'+name for name in ('Sunglasses','ShipKey','ColonyKey','WeYaKey','ZipTie','UnlitRoll','CMHypospray','CMHyposprayWithVial')}
        fixed = {'CMU3DBareClipboard','CMU3DCMPenClickyInheritedMiscCloud','CMU3DMapDropCMFlare',
                 # CMU14 - preserve saved fixture clearances.
                 # CMU14 prior: 'CMU3DHandRMCRadioHandheldColonyOffCloud','CMU3DPaperSheet','CMU3DRMCSpaceCash100','CMU3DSteelTable'}
                 'CMU3DHandRMCRadioHandheldColonyOffCloud','CMU3DPaperSheet','CMU3DRMCSpaceCash100','CMU3DSteelTable','CMU3DRequisitionDesk','CMU3DPrisonTable'}
    radius = 10 if small else 5
    steps = sorted((i*i+j*j,i,j) for i in range(-radius,radius+1) for j in range(-radius,radius+1)
                   if i*i+j*j<=(100 if small else 29))
    def footprint(item):
        x,y,_ = item['position']
        dx,dy,z = item.get('renderOffset',(0,0,0))
        for part in variants.get(item.get('geometryKey'),library[item['modelId']]['parts']):
            # The raised facets stay entirely inside the opaque body.
            if part['label'].startswith('Facet '):
                continue
            if small and item['modelId']=='CMU3DSteelTable' and part['label']!='worn surface scratch':
                continue
            l,b,lo = vector(part['min'])
            r,t,hi = vector(part['max'])
            # CMU14 - preserve saved fixture clearances.
            # CMU14 prior: if small and item['modelId']=='CMU3DSteelTable' and abs(item.get('renderYaw',item['yaw']))>.0001:
            # CMU14 prior: l,b,r,t = -r,-t,-l,-b
            if small and item['modelId']=='CMU3DPrisonTable' and part['label']!='corner rivet':
                continue
            if small and item['modelId']=='CMU3DRequisitionDesk' and not part['label'].endswith('border rivet'):
                continue
            if small and item['modelId']=='CMU3DSteelTable':
                for _ in range(round(item.get('renderYaw',item['yaw'])/(math.pi/2))%4):
                    l,b,r,t = -t,l,-b,r
            yield (x+dx+l,y+dy+b,z+lo,x+dx+r,y+dy+t,z+hi)
    piles = [e for e in instances if e.get('modelId') in movable|fixed and
             e.get('matchKind')=='exact' and (abs(e.get('renderYaw',e['yaw']))<.0001 or
             # CMU14 - preserve saved fixture clearances.
             # CMU14 prior: small and e['modelId']=='CMU3DSteelTable' and abs(abs(e.get('renderYaw',e['yaw']))-math.pi)<.0001)]
             # CMU14 prior: for item in piles:
             small and e['modelId']=='CMU3DSteelTable' and abs(math.remainder(e.get('renderYaw',e['yaw']),math.pi/2))<.0001)]
    for item in sorted(piles,key=lambda e:e['position'][:2]):
        if item['modelId'] not in movable:
            continue
        parent = records[item['id']]['components']['Transform'].get('parent')
        # CMU14 - preserve saved fixture clearances.
        # At this measured spacing the lower-Y fabric pile draws over
        # the timber. Its base straddles the full stack's highest planks.
        if not small and item['modelId']=='CMU3DMapSupplyMaterialDurathread' and item.get('spriteState')=='durathread_3':
            x,y,z=item['position']
            dx,dy,h=item.get('renderOffset',(0,0,0))
            for wood in instances:
                if (wood.get('modelId')!='CMU3DMapSupplyMaterialWoodPlank' or wood.get('spriteState')!='wood_3' or
                        wood.get('matchKind')!='exact' or abs(wood.get('renderYaw',wood['yaw']))>=.0001 or
                        records[wood['id']]['components']['Transform'].get('parent')!=parent):
                    continue
                u,v,w=wood['position']
                ox,oy,height=wood.get('renderOffset',(0,0,0))
                if math.dist((x+dx-u-ox,y+dy-v-oy,z+h-w-height),(.09027,-.402778,0))<.0001:
                    top=max(vector(part['max'])[2] for part in variants[wood['geometryKey']])
                    item['renderOffset']=[dx,dy,w+height+top+.002-z]
                    item['support']=dict(entity=wood['id'],height=w+height+top,method='timber pile')
                    break
            if (item.get('support') or {}).get('method')=='timber pile':
                continue
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: nearby = [box for peer in piles if peer['modelId'] in fixed and
        nearby = [box for peer in piles if (peer['modelId'] in fixed or
                  small and item['modelId']==peer['modelId']=='CMU3DMapSmallGoodsZipTie' and
                  peer['position'][:2]<item['position'][:2]) and
                  records[peer['id']]['components']['Transform'].get('parent')==parent and
                  math.dist(item['position'],peer['position'])<1.25 for box in footprint(peer)]
        if not nearby:
            continue
        limits = [(u-r-.001,v-t-.001,w-l+.001,q-b+.001) for l,b,lo,r,t,hi in footprint(item)
                  for u,v,a,w,q,h in nearby if (small and abs(a-lo)<.9) or a<hi and lo<h]
        for _,i,j in steps:
            if any(l<i/32<r and b<j/32<t for l,b,r,t in limits):
                continue
            if i or j:
                dx,dy,z = item.get('renderOffset',(0,0,0))
                item['renderOffset'] = [dx+i/32,dy+j/32,z]
            # CMU14 - preserve saved fixture clearances.
            break


def arrange_medical_bottles(instances, records):
    """Resolve each original quarter-row slot independently of removed neighbors."""
    racks = defaultdict(list)
    bottles = []
    for e in instances:
        if e.get('matchKind')!='exact' or abs(e.get('renderYaw',e['yaw']))>.0001:
            continue
        if e.get('modelId') == 'CMU3DStorageRack':
            racks[records[e['id']]['components']['Transform'].get('parent')].append(e)
        elif e.get('modelId') == 'CMU3DMapMedicalBottleMindbreaker':
            bottles.append(e)
    for e in bottles:
        x,y,z=e['position']
        for rack in racks[records[e['id']]['components']['Transform'].get('parent')]:
            u,v,w=rack['position']
            col=round((x-u)*8)+1
            row=round((v+.25-y)/.375)
            if (not 0<=col<4 or row not in (0,1) or
                    math.dist((x-u,y-v,z-w),((col-1)/8,.25-.375*row,0))>.0001):
                continue
            dx,dy,h=e.get('renderOffset',(0,0,0))
            e['renderOffset']=[dx+u-x+(-.16 if col<2 else .192),dy+v-y+.186-.124*(2*row+col%2),h]
            break


# CMU14 - keep separate shelves and floor piles independent.
def fit_garments(instances, library, variants, records, defaults, garments):
    layers = {}
    for item in instances:
        if item.get('modelId') in garments and item.get('matchKind') == 'exact':
            z = item.get('renderOffset', (0, 0, 0))[2]
            layers.setdefault(z, []).append(item)
    for layer in layers.values():
        if len(layer) > 1:
            fit_piles(layer, library, variants, records, defaults, garments, garments, set())


def pile_sprite(item, records, defaults):
    stock = defaults[item['prototype']]
    saved = records[item['id']]['components']
    sprite = {'drawdepth': 'Objects', **stock['Sprite'], **saved.get('Sprite', {})}
    # RMCSpriteVisualizerSystem applies the component's explicit order every frame.
    override = {**stock.get('SpriteSetRenderOrder', {}), **saved.get('SpriteSetRenderOrder', {})}
    if override.get('renderOrder') is not None:
        sprite['renderOrder'] = int(override['renderOrder']) & 0xffffffff
    return sprite
# CMU14 - preserve saved fixture clearances.


def clear_grinder_trays(instances,records):
    # The tray reaches 0.18 tiles south. Keep the empty pipette and both
    # bottles at their saved positions. Round the housing move to source pixels.
    groups=defaultdict(list)
    for item in instances:
        if (item.get('modelId') in ('CMU3DMapShipGlassDropper','CMU3DMapShipGrinderLarge') and
                item.get('matchKind')=='exact' and abs(item.get('renderYaw',item.get('yaw',0)))<=.0001 and
                (item.get('support') or {}).get('entity') is not None):
            groups[records[item['id']]['components']['Transform'].get('parent'),item['support']['entity']].append(item)
    for group in groups.values():
        for machine in group:
            if machine['modelId']!='CMU3DMapShipGrinderLarge':
                continue
            x,y,z=machine['position']
            move=0
            for other in group:
                if other['modelId']!='CMU3DMapShipGlassDropper':
                    continue
                u,v,w=other['position']
                if z==w and abs(u-x)<.1 and .16<y-v<.27375:
                    move=max(move,math.ceil((.18+3/32+.002-(y-v))*32)/32)
            if move:
                dx,dy,h=machine.get('renderOffset',(0,0,0))
                machine['renderOffset']=[dx,dy+move,h]


def separate_garden_bottles(instances,records,vessels):
    groups=defaultdict(list)
    for e in instances:
        if e.get('matchKind')!='exact' or abs(e.get('renderYaw',e['yaw']))>.0001:
            continue
        if e.get('modelId') in vessels:
            parent=records[e['id']]['components']['Transform'].get('parent')
            groups[parent,e['modelId']].append(e)
    def move(e,x,y):
        dx,dy,h=e.get('renderOffset',(0,0,0))
        e['renderOffset']=[dx+x,dy+y,h]
    for (parent,name),items in groups.items():
        if name.endswith('UnstableMutagen') and len(items)==2:
            a,b=sorted(items,key=lambda e:e['position'][1])
            x,y,z=a['position']
            u,v,w=b['position']
            if z==w and abs(x-u)<.12 and .12<v-y<.25:
                shift=(.26-(v-y))/2
                move(a,0,-shift)
                move(b,0,shift)
        if not name.endswith('EZNutrient'):
            continue
        for host in instances:
            rack=host.get('modelId')=='CMU3DStorageRack'
            if not rack and host.get('modelId')!='CMU3DSteelTable':
                continue
            if records[host['id']]['components']['Transform'].get('parent')!=parent or abs(host['yaw'])>.0001:
                continue
            row=[e for e in items if e['position']==host['position']]
            if len(row) not in (3,4):continue
            order=map_allocation_order(records,{e['id'] for e in row})
            # Tools occupy the upper deck. The second shelf spans .578 to .920.
            slots=[(-.23,.11),(.03125,.11),(.2925,.11),(.03125,-.11)] if rack else [(-.26,.402),(.03125,.402),(.32,.402)]
            for e,(x,y) in zip(sorted(row,key=lambda e:order[e['id']]),slots):
                move(e,x,y)
                if rack:
                    e['renderOffset'][2]=.58
                    e['support']=dict(entity=host['id'],height=.578,method='open rack middle shelf')


def separate_sprays(instances, records, sprays):
    """Fit coincident bottles and stagger the four-pump row clear of other rack contents."""
    groups = defaultdict(list)
    selected = sprays | {'CMU3DStorageRack', 'CMU3DPrisonTable', 'CMU3DRMCBoxFlashlights', 'CMU3DHandCMWirecutterCloud'}
    for e in instances:
        if e.get('matchKind') != 'exact' or abs(e.get('renderYaw', e['yaw'])) > .0001:
            continue
        if e.get('modelId') not in selected:
            continue
        x, y, z = e['position']
        parent = records[e['id']]['components']['Transform'].get('parent')
        groups[parent, math.floor(x), math.floor(y), z].append(e)
    for group in groups.values():
        bottles = [e for e in group if e['modelId'] in sprays]
        stands = [e for e in group if e['modelId'] in ('CMU3DStorageRack', 'CMU3DPrisonTable')]
        if len(stands) != 1 or len({e['modelId'] for e in bottles}) != 1:
            continue
        stand, = stands
        if len(bottles) == 2 and bottles[0]['position'] == bottles[1]['position'] == stand['position']:
            order = map_allocation_order(records, {e['id'] for e in bottles})
            bottles.sort(key=lambda e: order[e['id']])
            # Stagger the pair on the cutter shelf so the left foot meets
            # a solid handle instead of the empty pixels around its tines.
            cutter = any(e['modelId'] == 'CMU3DHandCMWirecutterCloud' for e in group)
            shifts = [(-.18, .09375 if cutter else 0), (.18, -.09375 if cutter else 0)]
        elif (len(bottles) == 4 and bottles[0]['modelId'] == 'CMU3DMapGardenPlantBGoneSpray'
              and stand['modelId'] == 'CMU3DStorageRack'):
            bottles.sort(key=lambda e: e['position'][0])
            x, y, _ = stand['position']
            boxes = any(e.get('modelId') == 'CMU3DRMCBoxFlashlights' for e in group)
            # Bias the row east by a quarter pixel for the projecting left nozzle.
            shifts = [(x + 1/128 + (i - 1.5) * .22 - e['position'][0],
                       y + (.174 if i % 2 else .088) - (.12 if boxes else 0) - e['position'][1])
                      for i, e in enumerate(bottles)]
        else:
            continue
        for e, (dx, dy) in zip(bottles, shifts):
            x, y, z = e.get('renderOffset', (0, 0, 0))
            e['renderOffset'] = [x + dx, y + dy, z]


def separate_rack_cans(instances, records, fuel):
    """Two identical upright cans fit in the two depth rows of the station shelf."""
    pairs = defaultdict(list)
    racks = set()
    for e in instances:
        model = e.get('modelId')
        if model not in fuel and model != 'CMU3DMapStationRack':
            continue
        if e.get('matchKind') != 'exact' or abs(e.get('renderYaw', e['yaw'])) > .0001:
            continue
        key = (records[e['id']]['components']['Transform'].get('parent'), *e['position'])
        if model in fuel:
            pairs[key].append(e)
        else:
            racks.add(key)
    for key in racks:
        pair = pairs.get(key, [])
        if len(pair) != 2 or pair[0]['modelId'] != pair[1]['modelId']:
            continue
        order = map_allocation_order(records, {e['id'] for e in pair})
        for e, dy in zip(sorted(pair, key=lambda item: order[item['id']]), (.084, -.133)):
            x, y, z = e.get('renderOffset', (0, 0, 0))
            e['renderOffset'] = [x, y + dy, z]


def fit_neon(instances, library, variants, records):
    """Seat the projected bracket on a side wall or a panel on a broad wall."""
    from build_models import part_bounds
    mounts = {'CMU3DHybrisaOfficeStructuralWall','CMU3DEngineeringReinforcedWall','CMU3DHybrisaRibbedWall',
              'CMU3DHybrisaWall','CMU3DHybrisaEngineeringWall','CMU3DHybrisaSpacePortStructuralWall',
              'CMU3DBunkerStructuralWall','CMU3DReinforcedStructuralWall','CMU3DPrisonHullWall'}
    walls = [e for e in instances if e.get('modelId') in mounts and e.get('matchKind')=='exact']

    def bounds(entity):
        parts = variants.get(entity.get('geometryKey'),library[entity['modelId']]['parts'])
        yaw = entity.get('renderYaw',entity['yaw'])
        c,s = math.cos(yaw), math.sin(yaw)
        for part in parts:
            if entity['modelId'].startswith('CMU3DMapNeon') and part.get('surface'):
                continue
            a,b = part_bounds(part)
            points = [(u*c-v*s,u*s+v*c) for u in (a[0],b[0]) for v in (a[1],b[1])]
            x,y = zip(*points)
            yield (min(x),min(y),a[2]),(max(x),max(y),b[2])

    def parent(e):
        return records[e['id']]['components']['Transform'].get('parent')

    for sign in instances:
        if not (sign.get('modelId') or '').startswith('CMU3DMapNeon') or sign.get('matchKind')!='exact':
            continue
        x,y,z = sign['position']
        housing = list(bounds(sign))
        # The wide casino fascia spans two consecutive wall bays. Align it to
        # the shared seam instead of projecting its right edge into the airlock.
        if sign['modelId']=='CMU3DMapNeonNightCasino' and all(
                any(parent(w)==parent(sign) and w['position'][2]==z and
                    abs(w['position'][0]-x-dx)<.001 and abs(w['position'][1]-y)<.001 for w in walls)
                for dx in (-1,0)):
            move = -.5-(min(a[0] for a,b in housing)+max(b[0] for a,b in housing))/2
            sign['renderOffset'] = [move,0,0]
            housing = [((a[0]+move,a[1],a[2]),(b[0]+move,b[1],b[2])) for a,b in housing]
        choices = []
        for wall in walls:
            wx,wy,wz = wall['position']
            dx,dy = wx-x,wy-y
            if z != wz or parent(wall)!=parent(sign) or abs(dx)+abs(dy)>1.001:
                continue
            if abs(dx)<.001 and abs(dy)<.001:
                rank,axis,direction = 0,1,1
            elif abs(abs(dx)-1)<.001 and abs(dy)<.001:
                rank,axis,direction = 1,0,1 if dx>0 else -1
            elif abs(dx)<.001 and abs(abs(dy)-1)<.001:
                rank,axis,direction = 2,1,1 if dy>0 else -1
            else:
                continue
            delta = (dx,dy,0)
            limits = []
            for lo,hi in bounds(wall):
                for a,b in housing:
                    if any(b[k] <= lo[k]+delta[k] or a[k] >= hi[k]+delta[k] for k in (1-axis,2)):
                        continue
                    limits.append(delta[axis]+lo[axis]-b[axis] if direction>0 else a[axis]-delta[axis]-hi[axis])
            if limits:
                shift = direction*(min(limits)-.002)
                if axis == 1:
                    shift -= direction * .002
                choices.append((rank,abs(shift),axis,shift))
        if choices:
            _,_,axis,shift = min(choices)
            offset = list(sign.get('renderOffset',(0,0,0)))
            offset[axis] += shift
            sign['renderOffset'] = offset


def clear_eyewear_casters(instances, library, variants, records):
    def parent(item):
        return records[item['id']]['components']['Transform'].get('parent')

    def parts(item):
        return variants.get(item.get('geometryKey'), library[item['modelId']]['parts'])

    chairs = [e for e in instances if e.get('modelId')=='CMU3DOfficeChairDark' and e.get('matchKind')=='exact']
    for item in instances:
        if item.get('modelId')!='CMU3DMapEyewearRMCGlassesReagentHUDGlasses' or item.get('matchKind')!='exact':
            continue
        x,y,z = item['position']
        near = [h for h in chairs if parent(item)==parent(h) and h['position'][2]==z and
                math.dist(h['position'],item['position'])<1.25]
        if not near:
            continue
        ox,oy,oz = item.get('renderOffset',(0,0,0))

        def intersects(dx,dy):
            pose = (x+dx,y+dy,oz,item.get('renderYaw',item['yaw']))
            for h in near:
                host = (*h['position'],h.get('renderYaw',h['yaw']))
                for part in parts(h):
                    for box in parts(item):
                        span = vertical_range_over_box(part,host,box,pose,exclude_touch=True)
                        if span and span[0]<oz+vector(box['max'])[2] and span[1]>oz+vector(box['min'])[2]:
                            return True
            return False

        if intersects(ox,oy):
            for i,j in ((0,1),(0,-1),(1,0),(-1,0)):
                if not intersects(ox+i/64,oy+j/64):
                    item['renderOffset'] = [ox+i/64,oy+j/64,oz]
                    break


def clear_media_edges(instances, library, variants, records, media, barriers=None, *, fixed_edges=None):
    from build_models import part_bounds
    nearest_first = barriers is not None or fixed_edges is not None
    barriers = barriers or {'CMU3DBankerLamp','CMU3DBlueSignalCRTTVNorth',
                'CMU3DSolarisReinforcedStructuralWall','CMU3DStrataWall'}

    def extent(item, parts=None):
        if parts is None:
            parts = variants.get(item.get('geometryKey'),library[item['modelId']]['parts'])
        yaw = item.get('renderYaw',item['yaw'])
        c,s = math.cos(yaw), math.sin(yaw)
        x,y,_ = item['position']
        points = [(x+u*c-v*s,y+u*s+v*c) for p in parts for a,b in [part_bounds(p)]
                  for u in (a[0],b[0]) for v in (a[1],b[1])]
        return tuple((min(axis),max(axis)) for axis in zip(*points))

    edges = ([e for e in instances if e.get('modelId') in barriers and e.get('matchKind')=='exact']
             if fixed_edges is None else [e for e in fixed_edges if e.get('matchKind')=='exact'])
    for item in instances:
        if item.get('modelId') not in media:
            continue
        x,y,z = item['position']
        offset = list(item.get('renderOffset',(0,0,0)))
        bounds = extent(item)
        # At a wall corner, seat against the nearer wall before testing a
        # diagonal neighbor. A lateral adjustment there can hit a nearby sign.
        adjacent = sorted(edges, key=lambda e: math.dist(e['position'], item['position'])) if nearest_first else edges
        # CMU14 - colony drink stock.
        constrained = (item['modelId'].startswith('CMU3DMapCMDrinkCan') or item.get('looseSignalControl') or item['modelId'].startswith('CMU3DMapOuterwear') or media == {'CMU3DDeskLamp'} or item['modelId'].startswith(('CMU3DMapStationDrink','CMU3DMapStationFood',
                                                    'CMU3DMapEngineeringStock','CMU3DMapPeriodical','CMU3DMapOfficePaper')) or
                       any(m.startswith('CMU3DMapLetterhead') for m in media))
        limits = [] if constrained else None
        for edge in adjacent:
            ex,ey,ez = edge['position']
            if z!=ez or max(abs(ex-x),abs(ey-y))>1.25 or (
                    records[edge['id']]['components']['Transform'].get('parent') != records[item['id']]['components']['Transform'].get('parent')):
                continue
            # Compare the hem with the foot of the teacup. The handle and
            # wide rim overhang it and would push the gown off the counter.
            if (limits is not None and item['modelId']=='CMU3DMapOuterwearClothingOuterHospitalGown' and
                    edge['modelId']=='CMU3DMapStationDrinkDrinkTeacup'):
                for hem in variants.get(item.get('geometryKey'),library[item['modelId']]['parts']):
                    if hem['label'].endswith(' finish'):
                        continue
                    cloth = extent(item,[hem])
                    for foot in variants.get(edge.get('geometryKey'),library[edge['modelId']]['parts']):
                        if vector(foot['min'])[2] >= vector(hem['max'])[2]+.002:
                            continue
                        limits.append([(lo-cloth[i][1]-offset[i]-.002,hi-cloth[i][0]-offset[i]+.002)
                                       for i,(lo,hi) in enumerate(extent(edge,[foot]))])
                continue
            obstacle = extent(edge)
            shifts = [(lo-bounds[i][1]-offset[i]-.002,hi-bounds[i][0]-offset[i]+.002)
                      for i,(lo,hi) in enumerate(obstacle)]
            if limits is not None:
                limits.append(shifts)
                continue
            if any(lo>=0 or hi<=0 for lo,hi in shifts):
                continue
            distance,axis = min(((v,i) for i,pair in enumerate(shifts) for v in pair),key=lambda p:abs(p[0]))
            offset[axis]+=distance
        if limits:
            # Find the nearest point outside all nearby footprints.
            # Resolving peers one at a time can push a carton into a wall.
            def clear(point):
                return all(any(v<=lo or v>=hi for v,(lo,hi) in zip(point,rect)) for rect in limits)
            if not clear((0,0)):
                xs,ys = [{0} | {v for rect in limits for v in rect[axis]} for axis in range(2)]
                valid = [(dx,dy) for dx in xs for dy in ys if clear((dx,dy))]
                if valid:
                    dx,dy = min(valid,key=lambda p:(round(math.hypot(*p),4),abs(p[1]),p))
                    offset[0]+=dx
                    offset[1]+=dy
        if any(offset):
            item['renderOffset']=offset


def separate_visor_pairs(instances, records):
    # Two loose shields and two identical helmets share each Metro rack pivot.
    # Two columns keep the duplicate displays independently visible.
    helmet, visor = 'CMU3DRiotHelmetCloud', 'CMU3DMapVisorsPensAU14HelmetGarbRiotVisor'
    groups = defaultdict(list)
    for item in instances:
        if item.get('modelId') in (helmet,visor) and item.get('matchKind')=='exact':
            parent = records[item['id']]['components']['Transform'].get('parent')
            groups[parent,tuple(item['position'])].append(item)
    for group in groups.values():
        if Counter(e['modelId'] for e in group)!={helmet:2,visor:2} or any(
                abs(e.get('renderYaw',e['yaw']))>.0001 for e in group):
            continue
        order = map_allocation_order(records,{e['id'] for e in group})
        for key in (helmet,visor):
            pair = sorted((e for e in group if e['modelId']==key),key=lambda e:order[e['id']])
            for item, shift in zip(pair,(-.236,.236)):
                dx,dy,dz = item.get('renderOffset',(0,0,0))
                item['renderOffset'] = [dx+shift,dy,dz]


def separate_figurines(instances, records, defaults, figurines):
    # Separate the two printed plinths at each shared display pivot. Put the
    # later visible toy in front while keeping both feet on the tabletop.
    groups = defaultdict(list)
    for item in instances:
        if item.get('modelId') in figurines and item.get('matchKind')=='exact':
            parent = records[item['id']]['components']['Transform'].get('parent')
            groups[parent,tuple(item['position'])].append(item)
    for group in groups.values():
        if len(group)!=2 or any(abs(item.get('renderYaw',item['yaw']))>.0001 for item in group):
            continue
        allocation = map_allocation_order(records, {e['id'] for e in group})
        def order(e):
            return (*source_order(e, defaults[e['prototype']]['Sprite'])[:-1],allocation[e['id']])
        for item, shift in zip(sorted(group,key=order), (.1,-.1)):
            dx,dy,dz = item.get('renderOffset',(0,0,0))
            item['renderOffset'] = [dx,dy+shift,dz]


# CMU14 - preserve saved fixture clearances.
# CMU14 prior: def fit_garden_piles(instances, library, variants, records, defaults):
def fit_scarf_edges(instances,records,scarves):
    def parent(e):
        return records[e['id']]['components']['Transform'].get('parent')
    candidates = [e for e in instances if e.get('matchKind')=='exact' and e.get('modelId') in
                  {'CMU3DStorageRack','CMU3DBrownStorageRack','CMU3DPoorWoodTable','CMU3DMapCandleInfinite','CMU3DWoodStructuralWall'}]
    for e in instances:
        if e.get('matchKind')!='exact' or e.get('modelId') not in scarves or abs(e.get('renderYaw',e['yaw']))>.0001:
            continue
        x,y,z=e['position']
        dx,dy,h=e.get('renderOffset',(0,0,0))
        if dx or dy:
            continue
        near={p['modelId']:(p['position'][0]-x,p['position'][1]-y) for p in candidates
              if parent(p)==parent(e) and p['position'][2]==z and
              abs(p['position'][0]-x)<.8 and abs(p['position'][1]-y)<.5}
        if abs(h-.95)<.0001 and any(near.get(k)==(0,0) for k in ('CMU3DStorageRack','CMU3DBrownStorageRack')):
            # The fringe reaches 11 pixels south. Keep it behind the front beam.
            e['renderOffset']=[0,11/32-.275+.002,h]
        table=near.get('CMU3DPoorWoodTable')
        if table and abs(h-.862)<.0001 and table==near.get('CMU3DMapCandleInfinite'):
            a,b=table
            if -.5<a<-.25 and -.25<b<0 and math.dist(near.get('CMU3DWoodStructuralWall',(0,0)),(a+1,b))<.0001:
                # Leave .002 tiles at the wall. The north fringe clears the candle.
                e['renderOffset']=[a+.5-9/32-.002,b+.394,.867]
                if e.get('support'):
                    e['support'].update(height=.867,method='raised seams and nail heads')


# CMU14 - preserve saved fixture clearances.
# CMU14 prior: def fit_garden_piles(instances, library, variants, records, defaults, scarves=None):
def place_magazines(instances, library, variants, records, defaults):
    # CMU14 - use the two declared magazine layers.
    # CMU14 prior: magazines = {'CMU3DMapMagazineNail', 'CMU3DMapMagazineM16', 'CMU3DMapMagazinePDW90'}
    magazines = {item['modelId'] for item in instances
                 # CMU14 - match the client's mixed supply piles, including items on racks.
                 # CMU14 prior: if (item.get('modelId') or '').startswith('CMU3DMapMagazine')}
                 if (item.get('modelId') or '').startswith(('CMU3DMapMagazine', 'CMU3DMapModular')) or
                 item.get('modelId') in {'CMU3DMapShotgunHG3712', 'CMU3DRMCBoxShotgunBuckshot',
                                        'CMU3DRMCBoxShotgunBeanbag', 'CMU3DRMCBoxShotgunSlugs'}}
    if not magazines:
        return
    fit_garden_piles(instances, library, variants, records, defaults, magazines)



def fit_garden_piles(instances, library, variants, records, defaults, stack_models=None):
    """Released crate contents retain a common pivot, yaw and stock draw order."""
    from build_models import part_bounds
    # CMU14 - preserve saved fixture clearances.
    method = 'coincident garden tools'
    if stack_models and 'CMU3DMapBundledTentBig' in stack_models:
        method = 'rolled tents'
    # CMU14 - use the two declared magazine layers.
    # CMU14 prior: elif stack_models and 'CMU3DMapMagazineM16' in stack_models:
    elif stack_models and any(key.startswith(('CMU3DMapModular', 'CMU3DRMCBoxShotgun', 'CMU3DMapShotgun')) for key in stack_models):
        method = 'stacked supplies'
    elif stack_models and any(key.startswith('CMU3DMapMagazine') for key in stack_models):
        method = 'stacked magazines'
    elif stack_models:
        method = 'stacked scrap' if 'CMU3DMapBosenScrap' in stack_models else 'folded scarves'
    piles = defaultdict(list)
    for item in instances:
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: if item.get('matchKind') != 'exact' or item.get('modelId') not in GARDEN_TOOLS:
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: if item.get('matchKind') != 'exact' or item.get('modelId') not in (scarves or GARDEN_TOOLS):
        if item.get('matchKind') != 'exact' or item.get('modelId') not in (stack_models or GARDEN_TOOLS):
            continue
        # CMU14 - Rest folded tent rolls on coincident closed steel crates.
        if item['modelId'] == 'CMU3DSteelCrate':
            storage = defaults.get(item['prototype'], {}).get('EntityStorage', {})
            saved = records[item['id']]['components'].get('EntityStorage', {})
            if saved.get('open', storage.get('open', False)):
                continue
        x, y, z = item['position']
        dx, dy, _ = item.get('renderOffset', (0, 0, 0))
        parent = records[item['id']]['components']['Transform'].get('parent')
        piles[parent, x + dx, y + dy, z, item.get('renderYaw', item['yaw'])].append(item)
    garden_piles = [pile for pile in piles.values()
                    # CMU14 - preserve saved fixture clearances.
                    # CMU14 prior: if len(pile) > 1 and any(item['modelId'] == PLANT_BAG for item in pile)]
                    # CMU14 - preserve saved fixture clearances.
                    # CMU14 prior: if len(pile) > 1 and (scarves or any(item['modelId'] == PLANT_BAG for item in pile))]
                    if len(pile) > 1 and (stack_models or any(item['modelId'] == PLANT_BAG for item in pile))]
    if not garden_piles:
        return
    allocation = map_allocation_order(records, {item['id'] for pile in garden_piles for item in pile})

    def order(item, tiebreak):
        sprite = pile_sprite(item, records, defaults)
        # CMU14 - Rest folded tent rolls on coincident closed steel crates.
        # CMU14 prior: return (*source_order(item, sprite)[:-1], tiebreak[item['id']])
        return (item['modelId'] != 'CMU3DSteelCrate', *source_order(item, sprite)[:-1], tiebreak[item['id']])

    for pile in garden_piles:
        # Client IDs depend on observer arrival. Compare them only within a
        # pile fully observed by the same capture. Other saves use map order.
        observed = {e['id']: records[e['id']]['observedClientUid'] for e in pile
                    if 'observedClientUid' in records[e['id']]}
        tiebreak = observed if len(observed) == len(pile) else allocation
        placed = []
        for item in sorted(pile, key=lambda e: order(e, tiebreak)):
            model = item['modelId']
            key = (model, item.get('geometryKey'))
            parts = variants.get(key[1], library[model]['parts'])
            bounds = [part_bounds(p) for p in parts]
            dx, dy, height = item.get('renderOffset', (0, 0, 0))
            # CMU14 - Rest folded tent rolls on coincident closed steel crates.
            if model == 'CMU3DSteelCrate':
                placed.append((key, item['id'], height, bounds))
                continue
            for other_key, host, base, faces in placed:
                # CMU14 - preserve saved fixture clearances.
                # CMU14 prior: if (key == other_key and model != PLANT_BAG) or model == 'CMU3DStorageRack':
                # CMU14 - preserve saved fixture clearances.
                # CMU14 prior: if (not scarves and key == other_key and model != PLANT_BAG) or model == 'CMU3DStorageRack':
                if (not stack_models and key == other_key and model != PLANT_BAG) or model == 'CMU3DStorageRack':
                    continue
                contact, top = max(((base + high[2] - low[2], base + high[2]) for low, upper in bounds for lower, high in faces
                               if low[0] < high[0] and upper[0] > lower[0] and
                                  low[1] < high[1] and upper[1] > lower[1]), default=(-math.inf, 0))
                if contact + .002 > height:
                    height = round(contact + .002, 6)
                    item['renderOffset'] = [dx, dy, height]
                    # CMU14 - preserve saved fixture clearances.
                    # CMU14 prior: item['support'] = dict(entity=host, method='coincident garden tools', height=round(top, 6))
                    # CMU14 - preserve saved fixture clearances.
                    # CMU14 prior: item['support'] = dict(entity=host, method='folded scarves' if scarves else 'coincident garden tools', height=round(top, 6))
                    item['support'] = dict(entity=host, method=method, height=round(top, 6))
            placed.append((key, item['id'], height, bounds))


def align_compact_cars(instances, library, records):
    # The legacy compact models use a quarter-tile lane correction. Only
    # align a neighboring row where its actual pivot intrudes into this lane.
    def center(item):
        x,y,z = item['position']
        dx,dy,_ = item.get('renderOffset',(0,0,0))
        return records[item['id']]['components']['Transform'].get('parent'),z,x+dx,y+dy

    foreground = [e for e in instances if e.get('matchKind')=='exact' and
                  e.get('modelId') in ('CMU3DStool','CMU3DBarrelBlue')]
    blockers = [center(e)+(e['modelId']=='CMU3DPlanetTerrainCave',) for e in instances
                if e.get('matchKind')=='exact' and (e['modelId']=='CMU3DPlanetTerrainCave' or
                    e['modelId'].startswith('CMU3DRMCPropVehicleMonoSupron'))]
    for e in instances:
        if (e.get('matchKind')!='exact' or not e['modelId'].startswith('CMU3DMapVehicleMonoSupron') or
                abs(e.get('renderYaw',e['yaw']))>.0001):
            continue
        parent,z,x,y = center(e)
        depth = max(-vector(p['min'])[1] for p in library[e['modelId']]['parts'])
        shift = 0
        for grid,deck,bx,by,rock in blockers:
            if (grid,deck)!=(parent,z) or abs(bx-x)>=(1.45 if rock else 1.85):
                continue
            gap = y-by
            if .5 <= gap < .5 + depth:
                shift = max(shift,.502+depth-gap if rock else min(.25,1-gap))
        if shift:
            dx,dy,dz = e['renderOffset']
            e['renderOffset'] = [dx,dy+shift,dz]
            e['compactClearance'] = shift
        if '_damage' not in library[e['modelId']]['referenceState']:
            continue
        # A lower sprite edge draws the foreground prop over the wreck. Keep
        # the saved transform and apply only a local presentation displacement.
        for peer in foreground:
            if peer['modelId']=='CMU3DStool' and 'Strap' in records[peer['id']].get('componentTypes',()):
                continue
            grid,deck,bx,by = center(peer)
            if (grid,deck)!=(parent,z) or abs(peer.get('renderYaw',peer['yaw']))>.0001:
                continue
            dx,dy,dz = peer.get('renderOffset',(0,0,0))
            px,py = bx-x,by-y-shift
            if not -.8<py<0 or abs(px)>=1.35:
                continue
            parts = library[peer['modelId']]['parts']
            if peer['modelId']=='CMU3DStool' and abs(px)<1:
                back = max(vector(p['max'])[1] for p in parts)
                dy -= max(0,depth+back+py+.002)
            elif peer['modelId']=='CMU3DBarrelBlue' and 1<=abs(px) and py>-.7:
                edge = max(vector(p['max'])[0] if px>0 else -vector(p['min'])[0]
                           for p in library[e['modelId']]['parts'])
                radius = max(-vector(p['min'])[0] if px>0 else vector(p['max'])[0] for p in parts)
                dx += math.copysign(max(0,edge+radius-abs(px)+.002),px)
            else:
                continue
            peer['renderOffset'] = [dx,dy,dz]


def clear_pack_wheels(instances, records, packs):
    # A loose pouch sharing the stand's floor pivot is separate from its
    # attached bag. The four casters end at X=.038 and Y=.023 across the
    # spokes. Nest the body (7 px half-width) just northeast of both.
    wheels = [v for v in instances if v.get('modelId') in ('CMU3DIVStand','CMU3DInteriorCMRollerBedAlternate')
              and abs(v['yaw']) < .0001]
    for item in instances:
        if item.get('modelId') not in packs or item.get('renderOffset',(0,0,0))[2] > 0:
            continue
        x,y,z = item['position']
        for edge in wheels:
            if records[edge['id']]['components']['Transform'].get('parent') != records[item['id']]['components']['Transform'].get('parent'):
                continue
            hx,hy,hz = edge['position']
            if hz!=z:
                continue
            if edge['modelId']=='CMU3DIVStand':
                if abs(x-hx)<.0001 and abs(y-hy)<.0001 and abs(item['yaw'])<.0001:
                    item['renderOffset'] = [.038+7/32+.002, .023+11/32+.002, 0]
            elif (abs(abs(item['yaw'])-math.pi)<.0001 and abs(x-hx-.4)<.038 and
                  .25 < y-hy < .244+10/32+.002):
                item['renderOffset'] = [0,hy-y+.244+10/32+.002,0]


# CMU14 - colony drink stock.
def arrange_can_stock(instances, records):
    # A full rack has six places per tier. Keep the existing shorter
    # Bobda cans on the upper tier of mixed displays.
    prefix = 'CMU3DMapCMDrinkCan'
    legacy = {'CMU3DBobdaBlueCloud','CMU3DBobdaCherryCloud','CMU3DBobdaClassicCloud'}
    hosts = {'CMU3DStorageRack','CMU3DSteelTable'}
    arranged = set()
    cells = defaultdict(list)
    def cell(e):
        x,y,z = e['position']
        return records[e['id']]['components']['Transform'].get('parent'),z,math.floor(x),math.floor(y)
    for e in instances:
        mid = e.get('modelId') or ''
        if (mid.startswith(prefix) or mid in legacy) and abs(e.get('renderYaw',e['yaw'])) < .0001:
            cells[cell(e)].append(e)
    for host in instances:
        if host.get('modelId') not in hosts:
            continue
        group = cells.get(cell(host),())
        rack = host['modelId']=='CMU3DStorageRack'
        count = len(group)
        old = sum(e['modelId'] in legacy for e in group)
        if (rack and (count not in (6,9,11,12,15) or abs(host.get('renderYaw',host['yaw']))>.0001) or
                not rack and count not in (3,6) or old != (3 if rack and count==9 else 0)):
            continue
        x,y,_ = host['position']
        if (abs(x%1-.5)>.0001 or abs(y%1-.5)>.0001 or
                any(e.get('support',{}).get('entity',host['id']) != host['id'] for e in group)):
            continue
        order = map_allocation_order(records,{e['id'] for e in group})
        queue = sorted(group,key=lambda e:(e['modelId'] in legacy,-e['position'][1],order[e['id']]))
        surface = [.95 if rack else .867]*6
        bases = [None]*6
        for start in range(0,count,3):
            row = sorted(queue[start:start+3],key=lambda e:e['position'][0])
            for column,e in enumerate(row):
                slot = (start+column)%6
                previous = e['modelId'] in legacy
                dx = (column-1)*.286 + (0 if previous else .015625)
                dy = (.125 if slot<3 else -.125) if rack else (.24 if count==6 and slot<3 else -.04 if count==6 else 0)
                a,b,_ = e['position']
                height = surface[slot]
                e['renderOffset'] = [x+dx-a,y+dy-b,height-(.008 if previous else 0)]
                e['support'] = dict(entity=host['id'] if start<6 else bases[slot],height=height-.002,
                                    method='can display tier')
                arranged.add(e['id'])
                bases[slot] = e['id']
                surface[slot] += (.65625 if 'Bobda' in e['modelId'] else .5)+.002
    return arranged


def separate_can_rows(instances, records, cans):
    # Keep the row centers within the supporting surface edges. Only the
    # two-by-three tabletop displays use this clearance. A lone can stays put.
    candidates = [v for v in instances if v.get('modelId') in cans and abs(v['yaw'])<.0001]
    pitch = 9/32+.002
    for item in candidates:
        x,y,z = item['position']
        group = [e for e in candidates if e['modelId']==item['modelId'] and e['position'][2]==z
                 and abs(e['position'][0]-x)<.7 and abs(e['position'][1]-y)<.43
                 and records[e['id']]['components']['Transform'].get('parent') ==
                     records[item['id']]['components']['Transform'].get('parent')]
        if len(group)!=6:
            continue
        group.sort(key=lambda v:v['position'][1])
        xs = [e['position'][0] for e in group]
        ys = [e['position'][1] for e in group]
        if (max(xs)-min(xs)>=.7 or ys[-1]-ys[0]>=.43 or ys[2]-ys[0]>.05 or
                ys[5]-ys[3]>.05 or ys[3]-ys[2]<.12):
            continue
        upper = y>=ys[3]
        row = sorted(xs[3:] if upper else xs[:3])
        if min(row[1]-row[0],row[2]-row[1])<.10:
            continue
        cx,cy = sum(row)/3, sum(ys)/6
        for table in instances:
            if table.get('modelId') not in ('CMU3DPoorWoodTable','CMU3DStorageRack'):
                continue
            if records[table['id']]['components']['Transform'].get('parent') != records[item['id']]['components']['Transform'].get('parent'):
                continue
            tx,ty,tz = table['position']
            if tz!=z or abs(tx-cx)>=.5 or abs(ty-cy)>=.5:
                continue
            cx,cy = tx,ty
            break
        dx = cx + (row.index(x)-1)*max(pitch,(row[2]-row[0])/2) - x
        gap = .252 if item['prototype']=='DrinkGrapeCan' else max(pitch,(sum(ys[3:])-sum(ys[:3]))/3)
        dy = cy + (1 if upper else -1)*gap/2 - y
        item['renderOffset'] = [dx,dy,item.get('renderOffset',(0,0,0))[2]]


def clear_dressing_edges(instances,library,variants,records):
    # The mask shares a tabletop with an upright light replacer and two
    # cylinders to its north. Keep it on the table, just east of the handle.
    edges = [v for v in instances if v.get('modelId') in
             ('CMU3DEmptyLightReplacerCloud','CMU3DPlanetTerrainSolaris') and abs(v['yaw'])<.0001]
    for item in instances:
        mask = item.get('modelId')=='CMU3DMapDressingCMMaskGasMedical'
        if not mask and item.get('modelId')!='CMU3DMapDressingCMGauze1':
            continue
        if abs(item['yaw'])>=.0001:
            continue
        x,y,z = item['position']
        dx,dy,h = item.get('renderOffset',(0,0,0))
        for edge in edges:
            if records[edge['id']]['components']['Transform'].get('parent') != records[item['id']]['components']['Transform'].get('parent'):
                continue
            hx,hy,hz = edge['position']
            if hz!=z or abs(x-hx)>1 or abs(y-hy)>1:
                continue
            if mask:
                if edge['modelId']!='CMU3DEmptyLightReplacerCloud' or x<=hx or y<=hy:
                    continue
            elif edge['modelId']!='CMU3DPlanetTerrainSolaris' or y>=hy:
                continue
            for a in variants.get(item.get('geometryKey'),library[item['modelId']]['parts']):
                lo,hi=vector(a['min']),vector(a['max'])
                for b in variants.get(edge.get('geometryKey'),library[edge['modelId']]['parts']):
                    low,high=vector(b['min']),vector(b['max'])
                    bh=edge.get('renderOffset',(0,0,0))[2]
                    if h+lo[2]>=bh+high[2] or h+hi[2]+(.176 if mask else 0)<=bh+low[2]:
                        continue
                    if mask and y+lo[1]<hy+high[1] and y+hi[1]>hy+low[1]:
                        dx=max(dx,hx-x+high[0]-lo[0]+.002)
                    elif not mask and x+lo[0]<hx+high[0] and x+hi[0]>hx+low[0]:
                        dy=min(dy,hy-y+low[1]-hi[1]-.002)
        if dx or dy:
            item['renderOffset']=[dx,dy,h]


# CMU14 - saved map fixtures.
# CMU14 prior: def fit_piles(instances, library, variants, records, defaults, primary_models, pile_models, supports, cargo=False, supports_first=False, gap=.002):
def fit_piles(instances, library, variants, records, defaults, primary_models, pile_models, supports, cargo=False, supports_first=False, gap=.002, table_display=None):
    outerwear = any(m.startswith('CMU3DMapOuterwear') for m in primary_models)
    fuel_cans = any(m.startswith('CMU3DMapFuelCan') for m in primary_models)
    stock_display = any(m.startswith(('CMU3DMapClanWear','CMU3DMapHunterMaterial','CMU3DMapHunterOre')) for m in primary_models)
    vehicle = any(m.startswith(('CMU3DMapVehicle','CMU3DShipWaterCart')) for m in primary_models)
    periodical = any(m.startswith("CMU3DMapPeriodical") for m in primary_models)
    letterhead = any(m.startswith("CMU3DMapLetterhead") for m in primary_models)
    officepaper = any(m.startswith("CMU3DMapOfficePaper") for m in primary_models)
    engineering = any(m.startswith("CMU3DMapEngineeringStock") for m in primary_models)
    # CMU14 - include placed uniform, handwear and air tank groups in the everyday contact pass.
    # CMU14 everyday = primary_models == {'CMU3DPen'} or any(m in ('CMU3DMapGardenPlantBGoneSpray', 'CMU3DMapGardenWeedSpray', 'CMU3DMapSheetPhoron', 'CMU3DMapOpenVial') or m.startswith(('CMU3DMapRefuseSack','CMU3DMapVisorsPens','CMU3DMapHearing','CMU3DMapFigurines','CMU3DMapSheetGlass','CMU3DMapObjectiveGear','CMU3DMapPillStock','CMU3DMapCutlery','CMU3DMapLetterhead','CMU3DMapPeriodical','CMU3DMapEngineeringStock','CMU3DMapFuelCan','CMU3DMapLapelPin','CMU3DMapMusic','CMU3DMapPrintedBook','CMU3DMapWashbasinWall','CMU3DMapMedicCarry','CMU3DMapMedKit','CMU3DMapDinerFood','CMU3DMapDrinkCanDrink','CMU3DMapPlateFoodPlate','CMU3DMapEmptyPack','CMU3DMapAnesthetic','CMU3DMapCoffeeMug','CMU3DMapSack','CMU3DMapDressing','CMU3DMapEveryday','CMU3DMapKeepsake','CMU3DRMCSpaceCash'))
    # CMU14 - dropped toy appearance and placement.
    # CMU14 everyday = primary_models == {'CMU3DPen'} or any(m in ('CMU3DMapGardenPlantBGoneSpray', 'CMU3DMapGardenWeedSpray', 'CMU3DMapSheetPhoron', 'CMU3DMapOpenVial') or m.startswith(('CMU3DMapPortableAir','CMU3DMapHandwear','CMU3DMapFoldedUniform','CMU3DMapRefuseSack','CMU3DMapVisorsPens','CMU3DMapHearing','CMU3DMapFigurines','CMU3DMapSheetGlass','CMU3DMapObjectiveGear','CMU3DMapPillStock','CMU3DMapCutlery','CMU3DMapLetterhead','CMU3DMapPeriodical','CMU3DMapEngineeringStock','CMU3DMapFuelCan','CMU3DMapLapelPin','CMU3DMapMusic','CMU3DMapPrintedBook','CMU3DMapWashbasinWall','CMU3DMapMedicCarry','CMU3DMapMedKit','CMU3DMapDinerFood','CMU3DMapDrinkCanDrink','CMU3DMapPlateFoodPlate','CMU3DMapEmptyPack','CMU3DMapAnesthetic','CMU3DMapCoffeeMug','CMU3DMapSack','CMU3DMapDressing','CMU3DMapEveryday','CMU3DMapKeepsake','CMU3DRMCSpaceCash'))
    # CMU14 - workshop tools on floors, racks and catwalks.
    # CMU14 - chair and cabinet support for dropped toys.
    # CMU14 - saved pastry and candy display.
    # CMU14 - colony drink stock.
    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: everyday = primary_models == {'CMU3DPen'} or any(m in ('CMU3DMapGardenPlantBGoneSpray', 'CMU3DMapGardenWeedSpray', 'CMU3DMapSheetPhoron', 'CMU3DMapOpenVial') or m.startswith(('CMU3DMapCMDrinkCan','CMU3DMapSweet','CMU3DMapStationFixtureChairWood','CMU3DMapWorkTool','CMU3DMapToy','CMU3DMapPortableAir','CMU3DMapHandwear','CMU3DMapFoldedUniform','CMU3DMapRefuseSack','CMU3DMapVisorsPens','CMU3DMapHearing','CMU3DMapFigurines','CMU3DMapSheetGlass','CMU3DMapObjectiveGear','CMU3DMapPillStock','CMU3DMapCutlery','CMU3DMapLetterhead','CMU3DMapPeriodical','CMU3DMapEngineeringStock','CMU3DMapFuelCan','CMU3DMapLapelPin','CMU3DMapMusic','CMU3DMapPrintedBook','CMU3DMapWashbasinWall','CMU3DMapMedicCarry','CMU3DMapMedKit','CMU3DMapDinerFood','CMU3DMapDrinkCanDrink','CMU3DMapPlateFoodPlate','CMU3DMapEmptyPack','CMU3DMapAnesthetic','CMU3DMapCoffeeMug','CMU3DMapSack','CMU3DMapDressing','CMU3DMapEveryday','CMU3DMapKeepsake','CMU3DRMCSpaceCash'))
    everyday = primary_models == {'CMU3DPen'} or any(m in ('CMU3DMapGardenPlantBGoneSpray', 'CMU3DMapGardenWeedSpray', 'CMU3DMapSheetPhoron', 'CMU3DMapOpenVial') or m.startswith(('CMU3DMapSmallGoods','CMU3DMapCMDrinkCan','CMU3DMapSweet','CMU3DMapStationFixtureChairWood','CMU3DMapWorkTool','CMU3DMapToy','CMU3DMapPortableAir','CMU3DMapHandwear','CMU3DMapFoldedUniform','CMU3DMapRefuseSack','CMU3DMapVisorsPens','CMU3DMapHearing','CMU3DMapFigurines','CMU3DMapSheetGlass','CMU3DMapObjectiveGear','CMU3DMapPillStock','CMU3DMapCutlery','CMU3DMapLetterhead','CMU3DMapPeriodical','CMU3DMapEngineeringStock','CMU3DMapFuelCan','CMU3DMapLapelPin','CMU3DMapMusic','CMU3DMapPrintedBook','CMU3DMapWashbasinWall','CMU3DMapMedicCarry','CMU3DMapFieldBelt','CMU3DMapMedKit','CMU3DMapDinerFood','CMU3DMapDrinkCanDrink','CMU3DMapPlateFoodPlate','CMU3DMapEmptyPack','CMU3DMapAnesthetic','CMU3DMapCoffeeMug','CMU3DMapSack','CMU3DMapDressing','CMU3DMapEveryday','CMU3DMapKeepsake','CMU3DRMCSpaceCash'))
                   for m in primary_models)
    # CMU14 - colony garments have the same stepped box surfaces as folded uniforms.
    # CMU14 use the same ordering as other loose cargo.
    everyday = everyday or 'CMU3DShipWhiteMedicalCase' in primary_models
    everyday = everyday or any(m.startswith('CMU3DColonyGarment') for m in primary_models)
    # CMU14 - keyboard carpet support.
    keyboard = any(m.startswith('CMU3DMapStage') for m in primary_models)
    field_bed = any(m.startswith('CMU3DMapFieldBed') for m in primary_models)
    galley = any(m.startswith('CMU3DMapGalley') for m in primary_models)
    bottled = any(m.startswith('CMU3DMapBottled') for m in primary_models)
    gauges = any(m.startswith('CMU3DMapGauge') for m in primary_models)
    sundry = any(m.startswith('CMU3DMapSundry') for m in primary_models)
    cakes = any(m.startswith('CMU3DMapFoodCake') for m in primary_models)
    dispenser = 'CMU3DMapMedicalDispenser' in primary_models
    dropped = any(m.startswith('CMU3DMapDrop') for m in primary_models)
    small_cases = any(m.startswith('CMU3DMapSmallCase') for m in primary_models)
    eyewear = any(m.startswith('CMU3DMapEyewear') for m in primary_models)
    bags = any(m.startswith('CMU3DMapCarryBag') for m in primary_models)
    meals = any(m.startswith('CMU3DMapStationFood') for m in primary_models)
    drinks = any(m.startswith(('CMU3DMapDrinkStock','CMU3DMapStationDrink')) for m in primary_models)
    instruments = any(m.startswith('CMU3DMapSurgeryTool') for m in primary_models)
    seed_packets = any(m.startswith('CMU3DMapSeedPack') for m in primary_models)
    printed_boxes = any(m.startswith('CMU3DMapPrintBox') for m in primary_models)
    counter_goods = any(m in ('CMU3DMapCounterBrokenBottle', 'CMU3DMapCounterRMCFoodDonut') for m in primary_models)
    # CMU14 - saved map fixtures.
    # CMU14 prior: bone_display = any(m.startswith(('CMU3DMapHunterBone', 'CMU3DMapHunterTrophy', 'CMU3DMapHunterKit', 'CMU3DMapHunterAid')) for m in primary_models)
    bone_display = any(m.startswith(('CMU3DMapHunterBone', 'CMU3DMapHunterTrophy', 'CMU3DMapHunterKit', 'CMU3DMapHunterAid', 'CMU3DHunterShelfDisplay')) for m in primary_models)
    mask_pile = any(m.startswith('CMU3DMapMarineGasMask') for m in primary_models)
    strapped_pile = primary_models == {'CMU3DStrappedCargoCase'}
    def pose(e):
        x,y,_ = e['position']
        dx,dy,dz = e.get('renderOffset', (0,0,0))
        return x+dx,y+dy,dz,e.get('renderYaw', e['yaw'])

    def cell(e):
        parent = records[e['id']]['components']['Transform'].get('parent')
        x,y,_,_ = pose(e)
        return parent,e['position'][2],math.floor(x),math.floor(y)

    def nearby(e):
        parent,z,x,y = cell(e)
        reach = 2 if vehicle and (e['modelId'].startswith('CMU3DMapVehicleMonoSupron') or
                                  e['modelId'] == 'CMU3DMapVehicleLoaderTruckBlackFilledF') else 1
        for i in range(x-reach,x+reach+1):
            for j in range(y-reach,y+reach+1):
                yield from cells.get((parent,z,i,j), ())

    def order(e):
        sprite = pile_sprite(e, records, defaults)
        # CMU14 - preserve saved fixture clearances.
        if (e['modelId']=='CMU3DBedsheetBrown' and 'CMU3DMapLinenMedicalBed' in supports):
            # Brown linen has no offset visualizer. The server ignores saved
            # Sprite offsets, so equal pivots sort by prototype allocation.
            sprite['offset'] = defaults[e['prototype']]['Sprite'].get('offset', [0, 0])
        # CMU14 - saved map fixtures.
        # CMU14 - saved map fixtures.
        # CMU14 prior: if 'CMU3DMapWrappedPresent' in primary_models or (periodical and e['modelId'] == 'CMU3DRMCSpaceCash1000'):
        if 'CMU3DMapWrappedPresent' in primary_models or (periodical and e['modelId'] in (
                'CMU3DRMCSpaceCash1000', 'CMU3DMapCarryBagPouchSmallDrop')):
            sprite['offset'] = defaults[e['prototype']]['Sprite'].get('offset', [0, 0])
        if (bags or meals or sundry or engineering or periodical or letterhead or officepaper) and e['modelId'] in primary_models:
            # Client-only Sprite offsets cannot break a stock pivot tie.
            sprite['offset'] = defaults[e['prototype']]['Sprite'].get('offset', [0, 0])
        # CMU14 - saved map fixtures.
        # CMU14 prior: return (supports_first and e['modelId'] not in supports, *source_order(e, sprite)[:-1], allocation[e['id']])
        return (supports_first and (e['modelId'] not in supports or bool(table_display and e['id'] in table_display)), *source_order(e, sprite)[:-1], allocation[e['id']])

    def geometry(e):
        if dropped and e.get('spriteState') == 'flare_flame':
            # Fire is emissive art, never a supporting surface.
            return library[e['modelId']]['parts']
        # CMU14 - a raised flap changes the support height of the next packet.
        if e['modelId'].startswith('CMU3DMapRation') and e.get('spriteState') == 'open':
            return library[e['modelId']]['spriteStates']['open']['frames'][0]['parts']
        if fuel_cans and e['modelId'] == 'CMU3DReduxCableApcExtension' and 'spriteState' in e:
            pose = library[e['modelId']]['spriteStates'][e['spriteState']]
            return pose['frames'][e.get('spriteFrame', 0)]['parts']
        return variants.get(e.get('geometryKey'), library[e['modelId']]['parts'])

    def contacts(item, host):
        pair = (item['modelId'], host['modelId'])
        if pair[0].startswith('CMU3DMapHunterKitLantern'):
            # The gallery hangs overhead. Two white rug corners are transparent
            # across the whole lantern footprint at these relative offsets.
            if (pair[1].startswith('CMU3DGalleryCMUHunterShip') and
                    all(vector(p['min'])[2]+pose(host)[2] > .75 for p in geometry(host))):
                return
            dx, dy = (a-b for a,b in zip(pose(item)[:2],pose(host)[:2]))
            if abs(dx-.7812) < .0001 and (
                    pair[1]=='CMU3DPlanetCMUHunterShipPlacedObjStructurePropIceColonyTigerRugWhiteSouthOffset15x12'
                    and abs(dy+.4688) < .0001 or
                    pair[1]=='CMU3DPlanetCMUHunterShipPlacedObjStructurePropIceColonyTigerRugWhiteWestOffset9x22'
                    and abs(dy-.5938) < .0001):
                return
        # CMU14 - preserve saved fixture clearances.
        # The tabletop pass already checks the dropped mask's pivot. Do not
        # lift it from the floor when only the rim projects under a table.
        if pair == ('CMU3DMapOuterwearRMCMaskSWAT', 'CMU3DSteelTable'):
            return
        if item['modelId'].startswith('CMU3DDeckDisplay'):
            for box in geometry(item):
                for part in geometry(host):
                    z = vertical_range_over_box(part, pose(host), box, pose(item), exclude_touch=True)
                    if z is not None:
                        yield z[1], vector(box['min'])[2]
            return
        if item['modelId'].startswith(('CMU3DTimer','CMU3DArmoryPacket')):
            for box in geometry(item):
                for part in geometry(host):
                    if host['modelId'] == 'CMU3DInheritedLockersGunCabinetCloud' and part.get('label') != 'bottom pan':
                        continue
                    z = vertical_range_over_box(part, pose(host), box, pose(item), exclude_touch=True)
                    if z is not None:
                        yield z[1], vector(box['min'])[2]
            return
        if vehicle:
            # CMU14 - the loaded truck uses solid tire sections with opaque paint.
            cargo_loader = item['modelId'] == 'CMU3DMapVehicleLoaderTruckBlackFilledF'
            if host['modelId'] == 'CMU3DPrisonCatwalk' and not cargo_loader:
                return
            if host['modelId'] in COMPACT_FLOORS and not item['modelId'].startswith('CMU3DMapVehicleMonoSupron'):
                return
            if host['modelId'] not in supports:
                return
            # Test individual solids, excluding transparent gaps in the painted panels.
            for box in geometry(item):
                if box.get('surface') and not cargo_loader:
                    continue
                for part in geometry(host):
                    z = vertical_range_over_box(part, pose(host), box, pose(item), exclude_touch=True)
                    if z is not None:
                        yield z[1], vector(box['min'])[2]
            return
        if primary_models is LIGHTERS or primary_models is BOUQUETS:
            # Use the stable lower casting. A lit flame or an open lid is not a support.
            for box in geometry(item):
                if vector(box['min'])[2] != 0 or box.get('surface'):
                    continue
                for part in geometry(host):
                    if (part['label'] == 'Flame' or
                            host['modelId'] == 'CMU3DMapCMChairAlt' and part['label'] != 'Hinged fabric seat' or
                            host['modelId'] in GRAVES and not part['label'].startswith('Burial soil')):
                        continue
                    z = vertical_range_over_box(part, pose(host), box, pose(item), exclude_touch=True)
                    if z is not None:
                        yield z[1], 0
            return
        if primary_models is CANDLE_MODELS:
            # Only the stable wax base bears weight. Keep placement independent of flame phase.
            if host['modelId'] not in supports:
                return
            for box in geometry(item):
                if vector(box['min'])[2] != 0:
                    continue
                for part in geometry(host):
                    if host['modelId'] == 'CMU3DSlattedWoodenBench' and part['label'] != 'wooden seat plank':
                        continue
                    z = vertical_range_over_box(part, pose(host), box, pose(item), exclude_touch=True)
                    if z is not None:
                        yield z[1], 0
            # CMU14 - preserve saved fixture clearances.
            return
        if pair[0].startswith('CMU3DMapLinen') or pair[1].startswith('CMU3DMapLinen'):
            for box in geometry(item):
                for part in geometry(host):
                    if pair[1]=='CMU3DFoldingChair' and part['label'] not in ('seat frame','seat inset','seat inset sheen'):
                        continue
                    z = vertical_range_over_box(part, pose(host), box, pose(item), exclude_touch=True)
                    if z is not None:
                        yield z[1], vector(box['min'])[2]
            return
        # CMU14 prior: if (everyday or field_bed or stock_display or bone_display or bottled or gauges or sundry or cakes or dispenser or dropped or small_cases or eyewear or bags or meals or drinks or instruments or seed_packets or printed_boxes or counter_goods or primary_models is STRIP_CURTAINS or primary_models is PANTRY_PACKAGES or
        if (keyboard or everyday or field_bed or stock_display or bone_display or bottled or gauges or sundry or cakes or dispenser or dropped or small_cases or eyewear or bags or meals or drinks or instruments or seed_packets or printed_boxes or counter_goods or primary_models is STRIP_CURTAINS or primary_models is PANTRY_PACKAGES or
                primary_models is STOCK_CARTONS or galley):
            if (pair == ('CMU3DMapVisorsPensAU14HelmetGarbRiotVisor','CMU3DRiotHelmetCloud') and
                    math.dist(pose(item)[:2], pose(host)[:2]) < .0001 and
                    abs(pose(item)[3]-pose(host)[3]) < .0001):
                # The broad shield spans the pitched crown, including its apex.
                # Match the 8 latitude rings of the portable ellipsoid.
                for patch in geometry(host):
                    if patch.get('shape') == 'Ellipsoid' and patch.get('pitch'):
                        a,b = vector(patch['min']),vector(patch['max'])
                        angle = math.radians(patch['pitch'])
                        span = max((b[0]-a[0])*abs(math.sin(angle))*math.sin(i*math.pi/8) +
                                   (b[2]-a[2])*math.cos(angle)*math.cos(i*math.pi/8) for i in range(9))
                        yield (a[2]+b[2]+span)/2, 0
            # The shifted greenglow's northeast corner (column 31, rows 0..10)
            # is transparent. Its full decal quad reaches the next roll diagonally.
            if field_bed and pair[1] == 'CMU3DPlanetCMUHunterShipPlacedObjEffectDecalCleanableDirtGreenglowGreenglowSouthOffset1x11':
                x,y,_,yaw = pose(item)
                hx,hy,_,hyaw = pose(host)
                if yaw == hyaw == 0 and x-hx >= 1 and y-hy >= 1:
                    return
            if ((everyday or sundry or eyewear or bags or meals or drinks or instruments or seed_packets) and
                    pair[0] not in primary_models and item['id'] not in kit_peers and pair[1] in primary_models):
                # Test curved loose peers against the rectangular source pixels
                # even when the peer sorts above the bowl or book.
                for box in geometry(host):
                    for part in geometry(item):
                        z = vertical_range_over_box(part, pose(item), box, pose(host), exclude_touch=True)
                        if z is not None:
                            yield vector(box['max'])[2], z[0]
                return
            if not any(m in primary_models for m in pair) and not (
                    engineering and item["id"] in kit_peers):
                return
            for box in geometry(item):
                for part in geometry(host):
                    z = vertical_range_over_box(part, pose(host), box, pose(item), exclude_touch=True,
                                                cable=(fuel_cans and pair[1] == 'CMU3DReduxCableApcExtension' or
                                                       pair[0].startswith(('CMU3DMapHearing','CMU3DMapRefuseSack'))))
                    if z is not None:
                        yield z[1], vector(box['min'])[2]
            return
        if (outerwear or supports is SNACK_SUPPORTS or supports is END_SUPPORTS or supports is POCKET_SUPPORTS or
                primary_models is GAMING_DICE or primary_models is SPECIALIST_AID_CASES or primary_models is HAND_SCANNERS or
                primary_models is BAKING_FOODS or primary_models is MEAL_TRAYS or
                primary_models is MEDICAL_BAGS or primary_models is WORKWEAR or primary_models is LOCKER_WEAR or primary_models is EMPTY_TRAY):
            above, below = (m in primary_models for m in pair)
            if not (above or below):
                return
            device, other = (item, host) if above else (host, item)
            # The centered webbing spans the helmet crown. Its tilted patches
            # rise beyond the unrotated bounds of the horizontal top cap.
            if (pair == ('CMU3DMapLockerWearCMWebbingBlack', 'CMU3DRiotHelmetCloud') and
                    math.dist(pose(item)[:2], pose(host)[:2]) < .0001):
                for patch in geometry(host):
                    if patch.get('shape') == 'Ellipsoid' and patch.get('pitch'):
                        a, b = vector(patch['min']), vector(patch['max'])
                        angle = math.radians(patch['pitch'])
                        span = math.hypot((b[0]-a[0])*math.sin(angle), (b[2]-a[2])*math.cos(angle))
                        yield (a[2]+b[2]+span)/2, 0
            for box in geometry(device):
                if box['label'].endswith(' finish'):
                    continue
                for part in geometry(other):
                    if other['modelId'] in primary_models and part['label'].endswith(' finish'):
                        continue
                    z = vertical_range_over_box(part, pose(other), box, pose(device), exclude_touch=True)
                    if z is not None:
                        # Workwear rests on the upper shell of closed supports. A storage
                        # rack still permits items between its separate shelves.
                        if (not outerwear and primary_models is not LOCKER_WEAR and other['modelId'] in supports and supports is not SNACK_SUPPORTS and
                                supports is not END_SUPPORTS and supports is not POCKET_SUPPORTS and
                                (primary_models is not GAMING_DICE and primary_models is not WORKWEAR or other['modelId'] == 'CMU3DStorageRack') and
                                pose(other)[2]+z[0] >= pose(device)[2]+vector(box['max'])[2]+.001):
                            continue
                        yield (z[1]+(.001 if below else 0), vector(box['min'])[2]) if above else (vector(box['max'])[2]+.001, z[0])
            return
        if strapped_pile:
            upper_case,lower_case = (m == 'CMU3DStrappedCargoCase' for m in pair)
            if not (upper_case or lower_case):
                return
            box_item, other = (item, host) if upper_case else (host, item)
            if other['modelId'] == 'CMU3DLargeWoodCrate' and pose(item)[:2] != pose(host)[:2]:
                return
            if other['modelId'] == 'CMU3DLargeWoodCrate' and records[other['id']]['components'].get('EntityStorage',{}).get('open'):
                return
            for box in geometry(box_item):
                for part in geometry(other):
                    interval = vertical_range_over_box(part, pose(other), box, pose(box_item), exclude_touch=True)
                    if interval is not None:
                        if upper_case:
                            yield interval[1], vector(box['min'])[2]
                        else:
                            yield vector(box['max'])[2], interval[0]
            return
        if 'CMU3DMapSequoiaBeerCan' in pair:
            upper_can = pair[0] == 'CMU3DMapSequoiaBeerCan'
            can, other = (item, host) if upper_can else (host, item)
            can_top = pose(can)[2] + max(vector(p['max'])[2] for p in geometry(can))
            for box in geometry(can):
                for part in geometry(other):
                    if upper_can and pair[1] == 'CMU3DSteelTable' and pose(host)[2] + vector(part['min'])[2] > can_top:
                        continue
                    interval = vertical_range_over_box(part, pose(other), box, pose(can), exclude_touch=True)
                    if interval is not None:
                        if upper_can:
                            yield interval[1], vector(box['min'])[2]
                        else:
                            yield vector(box['max'])[2], interval[0]
            return
        stacked_vests = mask_pile and pair == ('CMU3DMapRMCHazardVest', 'CMU3DMapRMCHazardVest')
        upper_box = stacked_vests or pair[0].startswith(('CMU3DMapAU14Desert','CMU3DMapMarineGasMask'))
        if upper_box or pair[1].startswith('CMU3DMapMarineGasMask'):
            boxed, other = (item, host) if upper_box else (host, item)
            for box in geometry(boxed):
                for part in geometry(other):
                    if (pair[0].startswith('CMU3DMapMarineGasMask') and pair[1] in ('CMU3DSteelTable','CMU3DStorageRack')
                            and pose(host)[2] + vector(part['min'])[2] > pose(item)[2] + vector(box['max'])[2]):
                        continue
                    interval = vertical_range_over_box(part, pose(other), box, pose(boxed), exclude_touch=True)
                    if interval is not None:
                        if upper_box:
                            yield interval[1], vector(box['min'])[2]
                        else:
                            yield vector(box['max'])[2], interval[0]
            return
        if mask_pile:
            return
        cap_above, cap_below = (m.startswith('CMU3DMapDarkCorporateCap') for m in pair)
        if cap_above or cap_below:
            cap, other = (item, host) if cap_above else (host, item)
            for box in geometry(cap):
                if box.get('surface'):
                    continue
                for part in geometry(other):
                    if cap_above and cap_below and part.get('surface'):
                        continue
                    if other is host and pair[1] == 'CMU3DWoodCouchEnd' and part['label'] != 'wood seat slat':
                        continue
                    height = vertical_range_over_box(part, pose(other), box, pose(cap), exclude_touch=True)
                    if height is not None:
                        if cap_above:
                            yield height[1] + (.001 if cap_below else 0), vector(box['min'])[2]
                        else:
                            yield vector(box['max'])[2] + .001, height[0]
            return
        cuts = any(m.startswith('CMU3DMapRawFood') for m in pair)
        if cuts or primary_models == RODS:
            # CMU14 - two coil sizes can rest on a single rod bundle.
            if (primary_models == RODS and pair == ('CMU3DMapCableCoilLV', 'CMU3DMapCableCoilLV') and
                    pose(item)[:2] == pose(host)[:2] and pose(item)[3] == pose(host)[3]):
                yield max(vector(part['max'])[2] for part in geometry(host)), 0
                return
            if not cuts and not RODS.intersection(pair):
                return
            upper_relief = pair[0].startswith('CMU3DMapRawFood') or pair[0] in RODS
            relief, other = (item, host) if upper_relief else (host, item)
            relief_pose, other_pose = pose(relief), pose(other)
            if pair[0] == pair[1] and relief_pose[:2] == other_pose[:2] and relief_pose[3] == other_pose[3]:
                yield max(vector(part['max'])[2] for part in geometry(host) if part.get('label') != 'fly'), 0
                return
            other_relief = other['modelId'].startswith('CMU3DMapRawFood') or other['modelId'] in RODS
            for box in geometry(relief):
                if box.get('surface') or box.get('label') == 'fly':
                    continue
                for part in geometry(other):
                    if (other_relief or other['modelId'] == 'CMU3DLooseKitchenKnife') and (part.get('surface') or part.get('label') == 'fly'):
                        continue
                    interval = vertical_range_over_box(part, other_pose, box, relief_pose, exclude_touch=True)
                    if interval is not None:
                        # Each painted finish extends .001 above its solid footprint.
                        if upper_relief:
                            yield interval[1] + (.001 if other_relief else 0), vector(box['min'])[2]
                        else:
                            yield vector(box['max'])[2] + .001, interval[0]
            return
        if supports == REFUSE_HEAPS:
            if host['modelId'] in REFUSE_HEAPS:
                for part in geometry(host):
                    for box in geometry(item):
                        interval = vertical_range_over_box(part, pose(host), box, pose(item))
                        if interval is not None:
                            yield interval[1], vector(box['min'])[2]
            return
        if (LIGHT_REPLACER_PEERS.intersection(pair) and 'CMU3DEmptyLightReplacerCloud' not in pair and
                not (item['modelId'] == FOLDED_STASIS and host['modelId'] == 'CMU3DSurgicalTray')):
            return
        if 'CMU3DDigitalDeskClock' in pair and 'CMU3DMapColonyFax' not in pair:
            return
        if PLANT_BAG in pair and any(model not in (PLANT_BAG, 'CMU3DPen') for model in pair):
            return
        if item['modelId'] in STEEL_DRUMS and host['modelId'] not in DRUM_BASES:
            return
        if item['modelId'] in FRAME_SUPPORTS and FRAME_SUPPORTS[item['modelId']] != host['modelId']:
            return
        if item['modelId'].startswith('CMU3DBlueSignalCRTTV') and host['modelId'] not in CRT_TABLES:
            return
        x,y,_,yaw = pose(item)
        hx,hy,_,angle = pose(host)
        if (x-hx)**2+(y-hy)**2 >= 2:
            return
        if supports == PAPER_TRAYS:
            if host['modelId'] not in PAPER_TRAYS or (pose(item)[2] + max(
                    vector(part['max'])[2] for part in geometry(item)) < pose(host)[2]):
                return
        tool_above = item['modelId'] in TOOLS or item['modelId'] in STATIONERY or item['modelId'] in LIGHT_REPLACER_CURVED_PEERS
        tool_below = host['modelId'] in TOOLS or host['modelId'] in CURVED_SUPPORTS or host['modelId'] in STATIONERY or host['modelId'] in LIGHT_REPLACER_CURVED_PEERS
        if (tool_above or tool_below) and primary_models != CRT_STATIONERY and supports != PAPER_TRAYS:
            tool, carton = (item, host) if tool_above else (host, item)
            if carton['modelId'] not in CARGO:
                return
            stationery = tool['modelId'] in STATIONERY
            if stationery and carton['modelId'] != 'CMU3DRotaryPhone' and (
                    tool['modelId'] != 'CMU3DPen' or carton['modelId'] not in (PLANT_BAG, 'CMU3DMapColonyFax')):
                return
            pen = stationery and tool['modelId'] != 'CMU3DBareClipboard'
            for part in geometry(tool):
                if pen and part.get('surface'):
                    continue
                for box in geometry(carton):
                    if stationery and box.get('surface'):
                        continue
                    interval = vertical_range_over_box(part, pose(tool), box, pose(carton))
                    if interval is not None:
                        # Phone solids stop .001 below their matching source-pixel finish.
                        yield ((vector(box['max'])[2]+(.001 if stationery else 0),interval[0]) if tool_above else
                               (interval[1]+(.001 if pen else 0),vector(box['min'])[2]))
            return
        c,s = math.cos(angle),math.sin(angle)
        u,v = c*(x-hx)+s*(y-hy), c*(y-hy)-s*(x-hx)
        table_top = None
        if cargo and host['modelId'] in TABLES:
            if item['modelId'] not in TABLETOP_PROPS:
                return
            table = library[host['modelId']]
            table_top = next((vector(p['max'])[2] for p in table['parts']
                              if p['label'] == table.get('supportSurface')),None)
            if table_top is None:
                return
        for face in geometry(host):
            if host['modelId'] in SEAT_FACES and face['label'] not in SEAT_FACES[host['modelId']]:
                continue
            if face.get('shape','Box') != 'Box' or face.get('yaw') or face.get('pitch'):
                continue
            low, high = vector(face['min']),vector(face['max'])
            if table_top is not None and high[2] < table_top:
                continue
            cx,cy = (low[0]+high[0])/2,(low[1]+high[1])/2
            for part in geometry(item):
                # CMU14 - shared edges between counter items give no vertical support.
                counter_pair = all(e['modelId'].startswith('CMU3DHunterShelfCounter') for e in (item, host))
                if overlap(part,u-cx,v-cy,yaw-angle,(high[0]-low[0])/2,(high[1]-low[1])/2,
                           edge_tolerance=1e-6 if counter_pair else 0.):
                    yield high[2],vector(part['min'])[2]

    cells = defaultdict(list)
    primary = []
    for e in instances:
        model = e.get('modelId')
        preview_heap = (model in REFUSE_HEAPS and
                        e['prototype'] == 'SalvageSpawnerTrashbags' and e.get('matchKind') == 'scenery-preview')
        preview_shard = (e['prototype'] == 'CMShardGlass' and e.get('matchKind') == 'scenery-preview')
        preview_lighter = e.get('matchKind') == 'scenery-preview' and model == 'CMU3DMapRMCLighter'
        if (e.get('matchKind') != 'exact' and not (preview_heap or preview_shard or preview_lighter)) or model not in pile_models and model not in supports:
            continue
        if 'Sprite' not in defaults.get(e.get('prototype'),{}):
            continue
        if model == 'CMU3DSteelCrate' and records[e['id']]['components'].get('EntityStorage',{}).get('open'):
            continue
        cells[cell(e)].append(e)
        # CMU14 - saved map fixtures.
        # CMU14 prior: if model in primary_models:
        if model in primary_models and (not table_display or model not in supports or e['id'] in table_display):
            primary.append(e)
    # The toolkit, cardboard, toolbox and small case can share one rack
    # pivot. Resolve the upper layers against one another as well as the kit.
    kit_peers = set()
    if engineering:
        for kit in primary:
            if kit['modelId'] != 'CMU3DMapEngineeringStockRMCEngineerKit':
                continue
            group = [e for e in nearby(kit) if e['position'] == kit['position']]
            if not any(e['modelId'] == 'CMU3DStorageRack' for e in group):
                continue
            for e in group:
                if e['modelId'] in ('CMU3DMapSheetCardboard','CMU3DElectricalToolbox','CMU3DMapSmallCaseCMPillCanister'):
                    kit_peers.add(e['id'])
                    # Discard the standalone case-on-toolbox height before
                    # resolving the entire rack in stock draw order.
                    e['renderOffset'] = [*e.get('renderOffset',(0,0,0))[:2], 0]
                    e.pop('support',None)
        primary.extend(e for peers in cells.values() for e in peers if e['id'] in kit_peers)
    candidates = {e['id']:e for e in primary}
    if pile_models-primary_models:
        for stack in primary:
            for other in nearby(stack):
                if other['modelId'] in pile_models-primary_models and next(contacts(other,stack),None) is not None:
                    candidates[other['id']] = other
    allocation = map_allocation_order(records, {e['id'] for peers in cells.values() for e in peers})
    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: if any(m.startswith('CMU3DMapRawFood') for m in primary_models):
    # CMU14 prior: # A connected capture can cover only some cuts at a shared pivot.
    badges = 'CMU3DMapDeputyIDRiotOfficer' in primary_models
    if badges or any(m.startswith('CMU3DMapRawFood') for m in primary_models):
        # A connected capture can cover only part of a tied row or pile.
        # Keep their map-order slots and assign those slots in observed order.
        captured = defaultdict(list)
        for e in primary:
            uid = e['id']
            if 'observedClientUid' in records[uid]:
                parent = records[uid]['components']['Transform'].get('parent')
                # CMU14 - preserve saved fixture clearances.
                # CMU14 prior: captured[parent, tuple(e['position']), order(e)[:-1]].append(uid)
                pivot = tuple(e['position'][1:] if badges else e['position'])
                captured[parent, pivot, order(e)[:-1]].append(uid)
        for uids in captured.values():
            slots = sorted(allocation[uid] for uid in uids)
            ordered = sorted(uids, key=lambda uid: records[uid]['observedClientUid'])
            allocation.update(zip(ordered, slots))
    orders = {e['id']:order(e) for peers in cells.values() for e in peers}
    if bottled:
        # Three upright bottles on the same shelf need a small clearance
        # between the two rows before vertical stacking is considered.
        for rack in (h for hosts in cells.values() for h in hosts if h['modelId']=='CMU3DStorageRack'):
            x,y,_,angle = pose(rack)
            row = [e for e in nearby(rack) if e['modelId'] in primary_models and
                   abs(pose(e)[3])<.0001 and abs(pose(e)[0]-x)<.25 and abs(pose(e)[1]-y)<.25]
            if len(row)==3 and abs(angle)<.0001:
                lower,upper,_ = sorted(row,key=lambda e:pose(e)[1])
                if pose(lower)[1]<y<pose(upper)[1] and pose(lower)[1]>pose(upper)[1]-.26:
                    lower['renderOffset'] = [0,pose(upper)[1]-.26-pose(lower)[1],pose(lower)[2]]
        groups = defaultdict(list)
        for bottle in candidates.values():
            groups[(cell(bottle)[0],*pose(bottle)[:2])].append(bottle)
        for group in groups.values():
            x,y,_,_ = pose(group[0])
            if any(abs(pose(v)[3])>.0001 for v in group):
                continue
            if len(group)==3:
                slots = (-.28,0,.28)
            elif len(group)==1 and any(h['modelId']=='CMU3DMapSequoiaBeerCan' and
                                       pose(h)[:2]==(x,y) for h in nearby(group[0])):
                slots = (.28,)
            else:
                continue
            for bottle,dx in zip(sorted(group,key=lambda e:orders[e['id']]),slots):
                bottle['renderOffset'] = [dx,0,pose(bottle)[2]]
    if gauges:
        groups = defaultdict(list)
        for vessel in candidates.values():
            groups[(cell(vessel)[0], *pose(vessel)[:2], vessel['modelId'])].append(vessel)
        for group in groups.values():
            x,y,_,angle = pose(group[0])
            if any(abs(pose(v)[3])>.0001 for v in group):
                continue
            supports_here = [h for h in nearby(group[0]) if h['modelId'] in supports and
                             abs(pose(h)[0]-x)<.3 and abs(pose(h)[1]-y)<.3 and abs(pose(h)[3])<.0001]
            stands = {h['modelId']:h for h in supports_here}
            if len(group) in (3,6) and 'CMU3DStorageRack' in stands:
                x,y,_,_ = pose(stands['CMU3DStorageRack'])
                slots = [(dx+1/64,dy) for dy in ((.12,-.12) if len(group)==6 else (0,))
                         for dx in (-.29,0,.29)]
            elif len(group)==2 and 'CMU3DPrisonTable' in stands:
                slots = [(-.16,0),(.16,0)]
            elif len(group)==1 and 'CMU3DRMCRecharger' in stands:
                slots = [(0,.3)]
            elif len(group)==1 and 'CMU3DMapRMCWeldingGoggles' in stands:
                slots = [(0,-.27)]
            else:
                continue
            for vessel,(dx,dy) in zip(sorted(group,key=lambda e:orders[e['id']]),slots):
                a,b,_ = vessel['position']
                vessel['renderOffset'] = [x+dx-a,y+dy-b,pose(vessel)[2]]
    if dropped:
        # Fit the two saved rows of bottles and the five overlapping portable
        # lights onto the upper shelf. Retain the order within each row.
        for rack in (h for hosts in cells.values() for h in hosts if h['modelId']=='CMU3DStorageRack'):
            x,y,_,yaw = pose(rack)
            if abs(yaw) > .0001:
                continue
            groups = defaultdict(list)
            for e in nearby(rack):
                px,py,_,angle = pose(e)
                if e['modelId'] in primary_models and abs(angle) < .0001 and abs(px-x)<.31 and abs(py-y)<.35:
                    groups[e['prototype']].append(e)
            for owner,group in groups.items():
                ordered = sorted(group,key=lambda e:(-pose(e)[1],pose(e)[0]))
                if owner=='CMFlare' and len(group)==5 and all(pose(e)[1]>y+.2 for e in group):
                    slots = [(.045,.281)]*2 + [(.045,.155)]*3
                elif (owner,len(group)) in (('AU14DrugDealerDrugBottle',8),('PillCanisterTricordrazine',4)):
                    n = len(group)//2
                    if sum(pose(e)[1]>y for e in group)!=n:
                        continue
                    ordered = [v for row in (ordered[:n],ordered[n:]) for v in sorted(row,key=lambda e:pose(e)[0])]
                    xs = (-.125,.125) if n==2 else (-.2,.025,.25,.25)
                    slots = [(cx,cy) for cy in (.219,-.095) for cx in xs]
                else:
                    continue
                for e,(cx,cy) in zip(ordered,slots):
                    ex,ey,_ = e['position']
                    e['renderOffset'] = [x+cx-ex,y+cy-ey,pose(e)[2]]
    if small_cases:
        for e in primary:
            x,y,_,yaw = pose(e)
            if abs(yaw) > .0001:
                continue
            near = list(nearby(e))
            dx,dy,dz = e.get('renderOffset', (0,0,0))
            for h in near:
                hx,hy,_,hyaw = pose(h)
                if h['modelId'] in ('CMU3DStorageRack','CMU3DSoroStorageRack') and abs(hyaw) < .0001:
                    if abs(x-hx) > .3 or abs(y-hy) > .25:
                        continue
                    if e['modelId'].endswith('CMPackFlare'):
                        if (abs(x-hx) < .0001 and abs(y-hy) < .0001 and
                                (h['modelId'] != 'CMU3DSoroStorageRack' or e.get('spriteState') != 'm94_e')):
                            e['renderOffset'] = [dx,dy+1/32,dz]
                    elif (e.get('spriteState') == 'open' and -.125 < x-hx < -.096 and y-hy > .18):
                        # The cap reaches nine pixels west when open.
                        e['renderOffset'] = [dx+1/32,dy,dz]
                    elif e['prototype'] == 'CMPillCanisterTricordrazine':
                        # Four bottles span more than the rack depth. Seat them
                        # in two columns, keeping the front pair above the rear.
                        group = [v for v in near if v['prototype']==e['prototype'] and
                                 abs(v['position'][0]-hx)<.3 and abs(v['position'][1]-hy)<.25]
                        if len(group)==4 and len({(v['position'][0]>hx,v['position'][1]>hy) for v in group})==4:
                            e['renderOffset'] = [dx+hx-x+math.copysign(.22,x-hx),dy+hy-y+(.06 if y>hy else 0),dz]
                    elif -.12 < y-hy < -.08 and next(contacts(e,h),None):
                        e['renderOffset'] = [dx,dy+3/32,dz]
                    break
                if (h['modelId'] in ('CMU3DInteriorCMRollerBed','CMU3DDeskLamp')
                        and next(contacts(e,h),None) is not None):
                    for step in range(1,6):
                        e['renderOffset'] = [dx+step/32,dy,dz]
                        if next(contacts(e,h),None) is None:
                            break
                    else:
                        e['renderOffset'] = [dx,dy,dz]
                    break
    if printed_boxes:
        # The 19-pixel carton reaches 10 pixels south and 7 north. Move
        # centered boxes just inside the lip or clear of the raised wires.
        for e in primary:
            if e['modelId'] == 'CMU3DMapPrintBoxBoxMouthSwab' or abs(pose(e)[3]) > .0001:
                continue
            for host in nearby(e):
                rack = host['modelId']
                if rack not in ('CMU3DStorageRack','CMU3DMapStationRack') or abs(pose(host)[3]) > .0001:
                    continue
                x,y,_,_ = pose(e)
                hx,hy,_,_ = pose(host)
                if abs(x-hx) > .1 or not -.0001 <= y-hy < .0575:
                    continue
                steps = math.ceil((10/32-.255-(y-hy))*32) if rack == 'CMU3DStorageRack' else -1
                if rack == 'CMU3DMapStationRack' and abs(y-hy) > .0001:
                    continue
                dx,dy,dz = e.get('renderOffset', (0,0,0))
                e['renderOffset'] = [dx,dy+steps/32,dz]
                break
    if cakes:
        for e in sorted(candidates.values(), key=lambda item: pose(item)[1]):
            x,y,_,_ = pose(e)
            solids = [h for h in nearby(e) if h['modelId'] in ('CMU3DBakedPieCherry','CMU3DFoldingChair')
                      or h['modelId'] == e['modelId'] == 'CMU3DMapFoodCakeVanillaSlice' and pose(h)[1] > y]
            def touches():
                return any(top > (.86 if h['modelId']=='CMU3DFoldingChair' else 0)
                           for h in solids for top,_ in contacts(e,h))
            if touches():
                ox,oy,oz = e.get('renderOffset', (0,0,0))
                for _,dx,dy in sorted((i*i+j*j,i,j) for i in range(-8,9) for j in range(-8,9)
                                      if 0 < i*i+j*j <= 64):
                    e['renderOffset'] = [ox + dx/32, oy + dy/32, oz]
                    if not touches():
                        break
                else:
                    e['renderOffset'] = [ox,oy,oz]
    if counter_goods:
        # Find the nearest clear pixel before raising a dropped item over an
        # entire wall or a cup rim. Keep coincident prints in their stock pile.
        for e in sorted(candidates.values(), key=lambda item: pose(item)[1]):
            x,y,_,_ = pose(e)
            solids = [h for h in nearby(e) if h['modelId'] in (
                'CMU3DStrataReinforcedStructuralWall', 'CMU3DWoodStructuralWall', 'CMU3DMapConsoleSystemsEast')
                or h['modelId'] == 'CMU3DTakeawayCoffee' and math.dist((x,y), pose(h)[:2]) > .2
                or h['modelId'] == e['modelId'] == 'CMU3DMapCounterBrokenBottle' and pose(h)[1] < y]
            if solids and any(next(contacts(e,h), None) for h in solids):
                ox,oy,oz = e.get('renderOffset', (0,0,0))
                for _,dx,dy in sorted((i*i+j*j,i,j) for i in range(-5,6) for j in range(-5,6)
                                      if 0 < i*i+j*j <= 29):
                    e['renderOffset'] = [ox + dx/32, oy + dy/32, oz]
                    if not any(next(contacts(e,h), None) for h in solids):
                        break
                else:
                    e['renderOffset'] = [ox,oy,oz]
    for e in sorted(candidates.values(), key=lambda e: orders[e['id']]):
        height = pose(e)[2]
        best = height
        mini_crate = e['modelId'] == 'CMU3DMapRMCCrateMini'
        for host in nearby(e):
            # CMU14 - saved map fixtures.
            # CMU14 prior: if host is e or (host['modelId'] in pile_models and host['id'] not in candidates):
            if host is e or (host['modelId'] in pile_models and host['id'] not in candidates and
                            not (table_display and host['modelId'] in supports)):
                continue
            if orders[host['id']] >= orders[e['id']]:
                continue
            # CMU14 - preserve saved fixture clearances.
            if (host['modelId']=='CMU3DRMCBedAlt' and 'CMU3DRequisitionDesk' in supports and
                    not e['modelId'].startswith('CMU3DMapVisorsPensRMCHelmetGarbNetting')):
                continue
            # Exactly coincident copies have the same unmodified source print.
            # Keep them at their shared height even when a mapper saved many copies.
            if cargo and e['modelId'] not in (PLANT_BAG, 'CMU3DRMCCoatSnowSurvivorWorldCloud', 'CMU3DEmptyLightReplacerCloud') and host.get('geometryKey') == e.get('geometryKey') and host['modelId'] == e['modelId']:
                x,y,_,yaw = pose(e)
                hx,hy,_,hyaw = pose(host)
                if (x,y,yaw) == (hx,hy,hyaw):
                    continue
            hz = pose(host)[2]
            # A mop on the neighboring rack overhangs a lower cart.
            if (e['modelId']=='CMU3DMapRefuseSackTrashBag' and host['modelId']=='CMU3DJanitorialMop' and
                    hz > height + .8 and math.dist(pose(e)[:2],pose(host)[:2]) > .65):
                continue
            for top,bottom in contacts(e,host):
                rest = hz+top-bottom+(0 if mini_crate else gap)
                if rest > best:
                    best = rest
                    e['support'] = dict(entity=host['id'],height=round(hz+top,6),
                                        method='Hunter display contact' if e['modelId'].startswith('CMU3DDeckDisplay') else
                                               'armory item contact' if e['modelId'].startswith(('CMU3DTimer','CMU3DArmoryPacket')) else
                                               'everyday prop contact' if everyday else
                                               # CMU14 - keyboard carpet support.
                                               'keyboard contact' if keyboard else
                                               'field bed contact' if field_bed else
                                               'material display contact' if stock_display else
                                               'bottle support' if bottled else
                                               'canister support' if gauges else
                                               'loose supply contact' if sundry else
                                               'dessert contact' if cakes else
                                               'medical supply port' if dispenser else
                                               'dropped supply contact' if dropped else
                                               'small container contact' if small_cases else
                                               'bag contact' if bags else
                                               'meal contact' if meals else
                                               'drink contact' if drinks else
                                               'eyewear contact' if eyewear else
                                               'instrument contact' if instruments else
                                               'seed packet contact' if seed_packets else
                                               'printed carton contact' if printed_boxes else
                                               'counter contact' if counter_goods else
                                               'hunter supplies' if e['modelId'].startswith('CMU3DMapHunterAid') else
                                               'bone display contact' if bone_display else
                                               'strip curtain clearance' if primary_models is STRIP_CURTAINS else
                                               'open snack contact' if supports is SNACK_SUPPORTS else
                                               'spent litter contact' if supports is END_SUPPORTS else
                                               'pocket container contact' if supports is POCKET_SUPPORTS else
                                               'galley contact' if galley else
                                               'burial soil contact' if primary_models is BOUQUETS else
                                               'lighter base contact' if primary_models is LIGHTERS else
                                               # CMU14 - place boards on raised tables.
                                               'board contact' if e['modelId'] == 'CMU3DMapCheckerBoard' else
                                               'gaming dice contact' if primary_models is GAMING_DICE else
                                               'tank platform contact' if e['modelId']=='CMU3DShipWaterCart' else
                                               'vehicle floor contact' if vehicle else
                                               'tray contact' if primary_models is EMPTY_TRAY else
                                               'workwear contact' if outerwear or primary_models is WORKWEAR or primary_models is LOCKER_WEAR else
                                               'medical bag contact' if primary_models is MEDICAL_BAGS else
                                               'candle base contact' if primary_models is CANDLE_MODELS else
                                               'meal tray contact' if primary_models is MEAL_TRAYS else
                                               'stock carton contact' if primary_models is STOCK_CARTONS else
                                               'pantry package contact' if primary_models is PANTRY_PACKAGES else
                                               'medical case contact' if primary_models is SPECIALIST_AID_CASES else
                                               'baking ingredient contact' if primary_models is BAKING_FOODS else
                                               'hand scanner contact' if primary_models is HAND_SCANNERS else
                                               'strapped case contact' if strapped_pile else
                                               'headgear footprint' if e['modelId'].startswith(('CMU3DMapAU14Desert','CMU3DMapMarineGasMask')) else
                                               'can footprint' if e['modelId'] == 'CMU3DMapSequoiaBeerCan' else
                                               'television desk footprint' if primary_models == CRT_STATIONERY else
                                               'paper tray footprint' if supports == PAPER_TRAYS else
                                               'cap footprint' if e['modelId'].startswith('CMU3DMapDarkCorporateCap') else
                                               'cup footprint' if e['modelId'] == 'CMU3DMapRamenCup' else
                                               'cut footprint' if e['modelId'].startswith('CMU3DMapRawFood') else
                                               'rod footprint' if primary_models == RODS else
                                               'stasis bag footprint' if e['modelId'] in (FOLDED_STASIS, 'CMU3DInteriorCMStasisBag') else
                                               'sarcophagus cover' if supports_first and host['modelId'] in supports else
                                               'locker roof' if e['modelId'] == 'CMU3DRMCBoxPillCanister' else
                                               'machine base footprint' if e['modelId'] in FRAME_SUPPORTS or e['modelId'] in STEEL_DRUMS or
                                                   e['modelId'].startswith('CMU3DBlueSignalCRTTV') else
                                               # CMU14 - saved map fixtures.
                                               # CMU14 prior: 'loose cargo footprint' if cargo else 'sheet footprint')
                                               'loose cargo footprint' if cargo else 'present contact' if 'CMU3DMapWrappedPresent' in primary_models else 'sheet footprint')
        if best > height:
            dx, dy = e.get('renderOffset', [0,0])[:2]
            if mini_crate:
                # The front print projects along equal southward and upward distances.
                dy = round(dy - (best - height), 6)
            e['renderOffset'] = [dx, dy, round(best,6)]

    # CMU14 - use the rigid support order when placing the loose cloth.
    # Settle folded mesh only after rigid pile order is fixed. A rectangle
    # bridges every support below it. Preserve ink order wherever runs cross.
    if any(m.startswith('CMU3DMapVisorsPensRMCHelmetGarbNetting') for m in primary_models):
        from cloth_cover_placement import settle
        for item in sorted(candidates.values(), key=lambda e: orders[e['id']]):
            if not item['modelId'].startswith('CMU3DMapVisorsPensRMCHelmetGarbNetting') or abs(pose(item)[3])>.00001:
                continue
            hosts = [h for h in nearby(item) if orders[h['id']] < orders[item['id']] and
                     (h['modelId'] in ('CMU3DRequisitionDesk','CMU3DRMCBedAlt') or
                      h['modelId'].startswith('CMU3DMapVisorsPensRMCHelmetGarbNetting'))]
            if not any(h['modelId'] in ('CMU3DRequisitionDesk','CMU3DRMCBedAlt') for h in hosts):
                continue
            if any(abs(pose(h)[3])>.00001 for h in hosts):
                continue
            landed = settle(pose(item), geometry(item), [(pose(h),geometry(h)) for h in hosts])
            if landed:
                key = f"{item['modelId']}:settled:{item['id']}"
                variants[key] = landed
                item['geometryKey'] = key


def clear_bouquet_markers(instances, library, variants, records):
    # At the saved quarter turn the leftmost source edge faces the marker.
    graves = [e for e in instances if e.get('modelId') in GRAVES and abs(e['yaw']) < .0001]
    for e in instances:
        if e.get('modelId') not in BOUQUETS or abs(math.sin(e.get('renderYaw', e['yaw']))+1) > 1e-8:
            continue
        x, y, z = e['position']
        dx, dy, h = e.get('renderOffset', (0, 0, 0))
        for grave in graves:
            gx, gy, gz = grave['position']
            if gz != z or abs(gx-x) >= .25 or not 0 <= gy-y < .5:
                continue
            if records[grave['id']]['components']['Transform'].get('parent') != records[e['id']]['components']['Transform'].get('parent'):
                continue
            parts = variants.get(grave.get('geometryKey'), library[grave['modelId']]['parts'])
            marker = min(vector(p['min'])[1] for p in parts if p['label'].startswith(('Inscribed', 'Timber')))
            left = min(vector(p['min'])[0] for p in library[e['modelId']]['parts'])
            dy = min(dy, gy-y+marker+left-.002)
        if dy:
            e['renderOffset'] = [dx, dy, h]
# CMU14 - preserve saved fixture clearances.
    # CMU14 - preserve saved fixture clearances.


def fit_inflatables(instances, library, variants, records):
    # Only fit the unrotated layout and source neighbors seen in the saves.
    from build_models import part_bounds
    duck = 'CMU3DMapInflatableDuck'
    wall = 'CMU3DHybrisaRibbedWall'
    platform = 'CMU3DColonyPlatformRMCPlatformKutjevo'
    sack = 'CMU3DFullTrashBag'
    water = {'CMU3DRMCEntityDesertWaterShallow','CMU3DRMCEntityDesertWaterDeep','CMU3DCMFloorShallowWaterEntity'}
    known = water | {duck,wall,platform,sack}
    candidates = [e for e in instances if e.get('matchKind')=='exact' and e['modelId'] in known]

    def parent(e):
        return records[e['id']]['components']['Transform'].get('parent')

    def bounds(e):
        return [part_bounds(p) for p in variants.get(e.get('geometryKey'),library[e['modelId']]['parts'])]

    for e in candidates:
        if e['modelId'] != duck or abs(e.get('renderYaw',e['yaw'])) > .0001:
            continue
        x,y,z = e['position']
        dx,dy,h = e.get('renderOffset',(0,0,0))
        if dx or dy:
            continue
        body = bounds(e)
        for other in candidates:
            model = other['modelId']
            if model == duck or parent(e)!=parent(other):
                continue
            u,v,w = other['position']
            a,b,lift = other.get('renderOffset',(0,0,0))
            u,v = u+a-x,v+b-y
            if z!=w or max(abs(u),abs(v))>1.1:
                continue
            if model in water:
                if max(abs(u),abs(v))<.001:
                    h=max(h,lift+max(hi[2] for lo,hi in bounds(other)))
                continue
            if abs(other.get('renderYaw',other['yaw']))>.0001:
                continue
            if model==sack and abs(u)<.05 and 0<v<.25 and h==0:
                # Lower screen Y draws last. Center on the knot of the supporting sack.
                dx,dy,h=u,v,lift+max(hi[2] for lo,hi in bounds(other))+.002
            elif model==platform and max(abs(u),abs(v))<.001 and h<.02:
                dy=max(dy,v+max(hi[1] for lo,hi in bounds(other))+.002-min(lo[1] for lo,hi in body))
            elif model==wall and .9<u<1.1 and abs(v)<.25:
                for lo,hi in bounds(other):
                    if lo[0]+u>.5:
                        continue
                    for bottom,top in body:
                        if (bottom[1]<hi[1]+v and top[1]>lo[1]+v and
                                bottom[2]+h<hi[2]+lift and top[2]+h>lo[2]+lift):
                            dx=min(dx,lo[0]+u-top[0]-.002)
        if dx or dy or h:
            e['renderOffset']=[dx,dy,h]


def fit_peels(instances,records):
    peel = 'CMU3DMapPeelTrashBananaPeel'
    book = 'CMU3DBookcase'
    duck = 'CMU3DMapInflatableDuck'
    candidates = [e for e in instances if e.get('matchKind')=='exact' and e.get('modelId') in (peel,book,duck)
                  and abs(e.get('renderYaw',e['yaw']))<.0001]

    def parent(e):
        return records[e['id']]['components']['Transform'].get('parent')

    for e in candidates:
        if e['modelId']!=peel or any(e.get('renderOffset',())):
            continue
        x,y,z=e['position']
        for other in candidates:
            if parent(e)!=parent(other):
                continue
            a,b,c=other['position']
            if c!=z:
                continue
            u,v,h=other.get('renderOffset',(0,0,0))
            if other['modelId']==book and abs(a-x)<.1 and .15<b-y<.25:
                e['renderOffset']=[0,b-y-.125,1.462]
                e['support']=dict(entity=other['id'],method='top shelf',height=1.46)
                break
            if other['modelId']==duck and abs(h-.692)<.0001 and abs(a+u-x)<.16 and 0<b+v-y<.04 and b<y:
                # The peel draws behind the duck, in front of the tied sack.
                e['renderOffset']=[a+u-x,b+v-y,h]
                other['renderOffset']=[u,v,h+.042]
                other['support']=dict(entity=e['id'],method='folded banana peel',height=h+.04)
                break
# CMU14 - preserve saved fixture clearances.


def fit_port_canisters(instances,library,variants,records):
    from build_models import part_bounds

    def pivot(e):
        x,y,z=e['position']
        dx,dy,_=e.get('renderOffset',(0,0,0))
        return records[e['id']]['components']['Transform'].get('parent'),x+dx,y+dy,z

    ports={}
    for e in instances:
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: if e.get('matchKind')!='exact' or e['modelId']!='CMU3DMapGasPort':
        if e.get('matchKind')!='exact' or e['modelId'] not in ('CMU3DMapGasPort','CMU3DMapGasMiner'):
            continue
        parts=variants.get(e.get('geometryKey'),library[e['modelId']]['parts'])
        top=max(part_bounds(p)[1][2] for p in parts)+e.get('renderOffset',(0,0,0))[2]
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: ports[pivot(e)]=(e['id'],top)
        ports[pivot(e)]=(e['id'],top,e['modelId'])
    for e in instances:
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: if e.get('matchKind')!='exact' or e['modelId']!='CMU3DReduxCMUCanisterOxygen':
        if e.get('matchKind')!='exact' or not (e['modelId']=='CMU3DReduxCMUCanisterOxygen' or
                e['modelId'].startswith('CMU3DMapPressureVessel')):
            continue
        host=ports.get(pivot(e))
        if host:
            # CMU14 - preserve saved fixture clearances.
            # CMU14 prior: uid,top=host
            uid,top,model=host
            if model=='CMU3DMapGasMiner' and e['modelId']=='CMU3DReduxCMUCanisterOxygen':
                continue
            dx,dy,h=e.get('renderOffset',(0,0,0))
            if top+.002>h:
                e['renderOffset']=[dx,dy,top+.002]
                # CMU14 - preserve saved fixture clearances.
                # CMU14 prior: e['support']=dict(entity=uid,method='gas port coupling',height=top)
                e['support']=dict(entity=uid,method='miner hub' if model=='CMU3DMapGasMiner' else 'gas port coupling',height=top)
# CMU14 - saved map fixtures.


def fit_shelf_display(instances, records):
    # Pixel centers for folded stock on the prison table. The west and south
    # walls cut through the original boot and suit prints. Keep their source
    # sort keys while supporting the five pieces on the table and one another.
    centers = {'CMU3DHunterShelfDisplayHat': (-4, 11), 'CMU3DHunterShelfDisplayGloves': (8, -1),
               'CMU3DHunterShelfDisplayBoots': (-6, -5), 'CMU3DHunterShelfDisplayUniform': (0, -1)}

    def key(item):
        return records[item['id']]['components']['Transform'].get('parent'), tuple(item['position'])

    shifted = set()
    tables = {key(e) for e in instances if e.get('modelId') == 'CMU3DHunterTablePrisontableSouth'}
    for e in instances:
        if e.get('modelId') in centers and key(e) in tables:
            shifted.add(e['id'])
            x, y = centers[e['modelId']]
            e['renderOffset'] = [x/32, y/32, e.get('renderOffset', (0,0,0))[2]]
    return shifted

using System.Linq;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Buckle.Components;
using Content.Shared.Storage.Components;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly record struct SheetContact(ShopFootprint Shape, EntityUid Parent,
        SpriteComponent Sprite, bool Sheet, bool Primary, bool CurvedParts = false, bool SeatOnly = false,
        bool TabletopProp = false, float? TableTop = null, string? ModelId = null, bool RodContact = false,
        bool MaskContact = false, bool StrappedContact = false, bool Workwear = false, bool ReliefContact = false, bool PantryContact = false,
        bool CandleContact = false);
    private readonly List<SheetContact> _processorContacts = [];
    private readonly List<SheetContact> _dialysisSets = [];
    private readonly List<SheetContact> _trainingSets = [];
    private readonly List<SheetContact> _sheetContacts = [];
    private readonly List<SheetContact> _refuseHeaps = [];
    private readonly List<SheetContact> _cargoContacts = [];
    private readonly List<SheetContact> _machineFrameContacts = [];
    private readonly List<SheetContact> _crtDeskItems = [];
    private readonly List<SheetContact> _paperTrays = [];
    private readonly List<SheetContact> _deskPens = [];
    private readonly List<SheetContact> _portContacts = [];
    private const string ChitinPrefix = "CMU3DMapChitinCoin";
    private const string ChitinTable = "CMU3DHunterTablePrison1tileendtableWest";
    private readonly List<(EntityUid Uid, EntityUid Parent, Vector2 Pivot, Vector2 Ground, bool Table)> _chitinCoins = [];
    private readonly List<SheetContact> _floatContacts = [];
    private readonly List<SheetContact> _badgeSites = [];
    private readonly List<SheetContact> _tentRolls = [];
    private readonly List<SheetContact> _looseMagazines = [];
    private readonly List<SheetContact> _scrapPlates = [];
    private readonly List<SheetContact> _tornScarves = [];
    private readonly List<SheetContact> _scarfEdges = [];
    private readonly List<SheetContact> _gardenTools = [];
    private readonly List<SheetContact> _mortuaryDisplays = [];
    private readonly List<SheetContact> _hunterShelfContents = [];
    private readonly List<SheetContact> _sampleTrays = [];
    private readonly List<SheetContact> _oreTrays = [];
    private readonly List<SheetContact> _goldDisplayContents = [];
    private readonly List<SheetContact> _placedRadios = [];
    private readonly List<SheetContact> _radioSupports = [];
    private readonly List<SheetContact> _foldedStasisContacts = [];
    private readonly List<SheetContact> _deployedStasisContacts = [];
    private readonly List<SheetContact> _rodContacts = [];
    private readonly Dictionary<EntityUid, (EntityUid Parent, int Depth)> _shardFloors = [];
    private readonly List<SheetContact> _rawCuts = [];
    private readonly List<SheetContact> _ramenCups = [];
    private readonly List<SheetContact> _desertHats = [];
    private readonly List<SheetContact> _marineMasks = [];
    private readonly List<SheetContact> _strappedCases = [];
    private readonly List<SheetContact> _medicalKits = [];
    private readonly List<(EntityUid Parent, ShopFootprint Body, bool Stool)> _wreckForeground = [];
    private readonly HashSet<EntityUid> _damagedCompacts = [];
    private readonly List<(EntityUid Parent, Vector2 Center, bool Rock)> _compactBlockers = [];
    private readonly List<SheetContact> _platformTanks = [];
    private readonly List<SheetContact> _coolerParts = [];
    // CMU14 - Hunter ship display weapons, loose props and hounds.
    private readonly List<SheetContact> _deckDisplays = [];

    private static bool IsDeckDisplay(string? id) =>
        id?.StartsWith("CMU3DDeckDisplay", StringComparison.Ordinal) == true;

    private void PlaceDeckDisplays(Dictionary<EntityUid, Vector3> offsets)
    {
        const string prefix = "CMU3DDeckDisplayCMUHunterShipPlaced";
        for (var i = 0; i < _deckDisplays.Count; i++)
        {
            var item = _deckDisplays[i];
            if (!item.Primary)
                continue;

            bool SharesCell(string id) => _deckDisplays.Any(p => p.ModelId == id && p.Parent == item.Parent &&
                Transform(p.Shape.Uid).LocalPosition == Transform(item.Shape.Uid).LocalPosition);

            // Pixel clearances at flanking walls, on the trophy deck and next to a broken glass.
            var pixels = item.ModelId switch
            {
                prefix + "CMUYautjaSpikeLauncherSpikeSouthOffset0xNeg9" => new Vector2(0, 3),
                prefix + "CMUYautjaSpikeLauncherSpikeSouthOffset9x0" => new Vector2(-4, 0),
                prefix + "CMUYautjaSpikeLauncherSpikeSouthOffsetNeg9x0" => new Vector2(4, 0),
                prefix + "CMUYautjaCruelStaffStaffSouthOffset0x14" => new Vector2(0, -3),
                prefix + "CMUYautjaDualWarScythePredscytheSouthOffset4x3" => new Vector2(-4, 0),
                prefix + "CMUHunterShipSleepingHellhoundNormalHellhoundSleepingSouthOffset16x16"
                    when SharesCell("CMU3DMapHunterBoneSkullTrophySkull2SouthOffsetNeg9xNeg3") => new Vector2(8, 2),
                prefix + "AshtrayAshtrayBorkGlSouth"
                    when SharesCell("CMU3DMapGalleyBaseItemBrokenGlassSouthOffset2x8") => new Vector2(0, -1),
                _ => Vector2.Zero
            };
            if (pixels == Vector2.Zero)
                continue;

            var shift = pixels / 32f;
            offsets.TryGetValue(item.Shape.Uid, out var offset);
            offsets[item.Shape.Uid] = offset + new Vector3(shift, 0);
            _deckDisplays[i] = item with { Shape = item.Shape with { Position = item.Shape.Position + shift } };
        }
        PlaceOrderedPiles(_deckDisplays, offsets, false, supportsFirst: true);
    }

    private readonly List<SheetContact> _armoryItems = [];

    private static bool IsArmoryItem(string? id) =>
        id?.StartsWith("CMU3DTimer", StringComparison.Ordinal) == true ||
        id?.StartsWith("CMU3DArmoryPacket", StringComparison.Ordinal) == true;

    private void PlaceArmoryItems(Dictionary<EntityUid, Vector3> offsets)
    {
        for (var i = 0; i < _armoryItems.Count; i++)
        {
            var packet = _armoryItems[i];
            if (packet.ModelId != "CMU3DArmoryPacketRMCPacketGrenadeSmokeFilled" ||
                !_armoryItems.Any(shield => shield.ModelId == "CMU3DRiotShield" &&
                    Math.Abs(shield.Shape.Yaw) < .0001f && shield.Parent == packet.Parent &&
                    shield.Shape.Position == packet.Shape.Position))
                continue;

            // A packet saved at the center of an upright shield rests just in front.
            var shift = new Vector2(0, -.15625f);
            offsets.TryGetValue(packet.Shape.Uid, out var offset);
            offsets[packet.Shape.Uid] = offset + new Vector3(shift, 0);
            _armoryItems[i] = packet with { Shape = packet.Shape with { Position = packet.Shape.Position + shift } };
        }
        PlaceOrderedPiles(_armoryItems, offsets, false, supportsFirst: true);
    }

    private readonly List<SheetContact> _vehicleProps = [];
    private readonly List<SheetContact> _emptyTrays = [];
    private readonly List<SheetContact> _trayWindows = [];
    private readonly List<SheetContact> _lockerWear = [];
    private readonly List<SheetContact> _lockerEdges = [];
    private readonly List<SheetContact> _workwear = [];
    private readonly List<SheetContact> _materialDisplays = [];
    private readonly List<SheetContact> _stageKeys = [];
    private readonly List<SheetContact> _fieldBeds = [];
    private readonly List<SheetContact> _keepsakeEdges = [];
    private readonly List<SheetContact> _dressingEdges = [];
    private readonly List<SheetContact> _unaryVents = [];
    private readonly List<SheetContact> _fuelCans = [];
    private readonly List<SheetContact> _fuelWalls = [];
    private readonly List<SheetContact> _phoronSheets = [];
    private readonly Dictionary<EntityUid, EntityUid> _counterSupports = [];
    private readonly List<SheetContact> _gardenBottles = [];
    private readonly List<SheetContact> _gardenSprays = [];
    private readonly List<SheetContact> _lapelPins = [];
    private readonly List<SheetContact> _dressings = [];
    private readonly List<SheetContact> _coffeeMugs = [];
    private readonly List<SheetContact> _coffeeEdges = [];
    private readonly List<SheetContact> _medicalCylinders = [];
    private readonly List<SheetContact> _cylinderEdges = [];
    private readonly List<SheetContact> _emptyPacks = [];
    private readonly List<SheetContact> _packWheels = [];
    private readonly List<SheetContact> _smallPlates = [];
    private readonly List<SheetContact> _drinkCans = [];
    private readonly List<SheetContact> _washbasins = [];
    private readonly List<SheetContact> _carryBagItems = [];
    private readonly List<SheetContact> _carryBagWalls = [];
    private readonly List<SheetContact> _engineeringStock = [];
    private readonly List<SheetContact> _engineeringEdges = [];
    private readonly List<SheetContact> _utensils = [];
    private readonly List<SheetContact> _loosePills = [];
    private readonly List<SheetContact> _objectiveGear = [];
    private readonly List<SheetContact> _objectiveEdges = [];
    private readonly List<SheetContact> _looseControls = [];
    private readonly List<SheetContact> _signalEdges = [];
    private readonly List<SheetContact> _outerwear = [];
    private readonly List<SheetContact> _outerwearEdges = [];
    private readonly List<SheetContact> _medicalCaseEdges = [];
    private readonly List<SheetContact> _medicalCases = [];
    private readonly List<SheetContact> _sackSites = [];
    private readonly List<SheetContact> _hearingGear = [];
    private readonly List<SheetContact> _foldedLinens = [];
    private readonly List<SheetContact> _looseGear = [];
    private readonly List<SheetContact> _looseGearEdges = [];
    private readonly List<SheetContact> _figurines = [];
    private readonly List<SheetContact> _sheetStock = [];
    private readonly List<SheetContact> _supplyStacks = [];
    private readonly List<SheetContact> _smallGoods = [];
    private readonly List<SheetContact> _smallGoodsEdges = [];
    private readonly List<SheetContact> _sheetStockEdges = [];
    private readonly List<SheetContact> _colonyGarments = [];
    private readonly List<SheetContact> _uniformPiles = [];
    private readonly List<SheetContact> _portableTanks = [];
    // CMU14 - colony drink stock.
    private readonly List<SheetContact> _canStandContacts = [];
    private readonly List<SheetContact> _canObstacles = [];
    private readonly List<SheetContact> _canStock = [];
    private readonly List<SheetContact> _sweetStock = [];
    private readonly List<SheetContact> _sweetEdges = [];
    private readonly List<SheetContact> _carpetSeats = [];
    private readonly List<SheetContact> _droppedToys = [];
    private readonly List<SheetContact> _toyWalls = [];
    private readonly List<SheetContact> _workshopTools = [];
    private readonly List<SheetContact> _handwearPiles = [];
    private readonly List<SheetContact> _workshopWalls = [];
    private readonly List<SheetContact> _handwearWalls = [];
    private readonly List<SheetContact> _periodicalStock = [];
    private readonly List<SheetContact> _periodicalEdges = [];
    private readonly List<SheetContact> _deskRadios = [];
    private readonly List<SheetContact> _writingDesk = [];
    private readonly List<SheetContact> _letterheadStock = [];
    private readonly List<SheetContact> _letterheadEdges = [];
    private readonly List<SheetContact> _officeDesk = [];
    private readonly List<SheetContact> _officePaperStock = [];
    private readonly List<SheetContact> _officePaperEdges = [];
    private readonly List<SheetContact> _stationMeals = [];
    private readonly List<SheetContact> _stationMealEdges = [];
    private readonly List<SheetContact> _stationDrinks = [];
    private readonly List<SheetContact> _stationDrinkEdges = [];
    private readonly List<SheetContact> _drinkStock = [];
    private readonly List<SheetContact> _drinkEdges = [];
    private readonly List<SheetContact> _eyewearItems = [];
    private readonly List<SheetContact> _eyewearChairs = [];
    private readonly List<SheetContact> _eyewearWalls = [];
    private readonly List<SheetContact> _surgeryTools = [];
    private readonly List<SheetContact> _medicalItems = [];
    private readonly List<SheetContact> _beltEdges = [];
    private readonly List<SheetContact> _beltItems = [];
    private readonly List<SheetContact> _mediaItems = [];
    private readonly List<SheetContact> _mediaEdges = [];
    private readonly List<SheetContact> _dinerItems = [];
    private readonly List<SheetContact> _dinerLamps = [];
    private readonly List<SheetContact> _sacks = [];
    private readonly List<SheetContact> _keepsakes = [];
    private readonly List<SheetContact> _openVials = [];
    private readonly List<SheetContact> _everydayProps = [];
    private readonly List<SheetContact> _galley = [];
    private readonly List<SheetContact> _giftContacts = [];
    private readonly List<SheetContact> _gamingDice = [];
    private readonly List<SheetContact> _medicalBags = [];
    private readonly List<(EntityUid Id, bool Drone)> _floorPelts = [];
    private readonly List<SheetContact> _medicalDispensers = [];
    private readonly List<SheetContact> _droppedSupplies = [];
    private readonly List<SheetContact> _smallCases = [];
    private readonly List<SheetContact> _seedPackets = [];
    private readonly List<SheetContact> _seedWalls = [];
    private readonly List<SheetContact> _printedBoxes = [];
    private readonly List<SheetContact> _colonyCones = [];
    private readonly List<SheetContact> _neonSigns = [];
    private readonly List<SheetContact> _beverageBottles = [];
    private readonly List<SheetContact> _canisterGauges = [];
    private readonly List<SheetContact> _looseSupplies = [];
    private readonly List<SheetContact> _supplyWalls = [];
    private readonly List<SheetContact> _desserts = [];
    private readonly List<SheetContact> _counterGoods = [];
    private readonly List<SheetContact> _kitDisplays = [];
    private readonly List<SheetContact> _trophyDisplays = [];
    private readonly List<SheetContact> _boneDisplays = [];
    private readonly List<SheetContact> _stripCurtains = [];
    private readonly List<SheetContact> _openSnacks = [];
    private readonly List<SheetContact> _spentEnds = [];
    private readonly List<SheetContact> _pocketPacks = [];
    private readonly List<SheetContact> _bouquets = [];
    private readonly List<SheetContact> _lighters = [];
    private readonly List<SheetContact> _candles = [];
    private readonly List<SheetContact> _mealTrays = [];
    private readonly List<SheetContact> _stockCartons = [];
    private readonly List<SheetContact> _pantryPackages = [];
    private readonly List<SheetContact> _bakingFoods = [];
    private readonly List<SheetContact> _handScanners = [];
    private static bool HandScanner(string? model) => model is "CMU3DMapHF2HandScanner" or "CMU3DMapForensicHandScanner" or
        "CMU3DMapTrayDeviceCMTRayScanner" or "CMU3DMapTrayDevicetrayScanner";

    private static bool SpecialistCase(string? model) =>
        model is "CMU3DMapBurnAidCase" or "CMU3DMapToxinAidCase" or "CMU3DMapRadiationAidCase";
    private readonly List<SheetContact> _sequoiaCans = [];

    internal void BeginSheetContacts()
    {
        _processorContacts.Clear();
        _dialysisSets.Clear();
        _trainingSets.Clear();
        _sheetContacts.Clear();
        _refuseHeaps.Clear();
        _cargoContacts.Clear();
        _machineFrameContacts.Clear();
        _crtDeskItems.Clear();
        _paperTrays.Clear();
        _deskPens.Clear();
        _portContacts.Clear();
        _chitinCoins.Clear();
        _floatContacts.Clear();
        _badgeSites.Clear();
        _tentRolls.Clear();
        _looseMagazines.Clear();
        _scrapPlates.Clear();
        _tornScarves.Clear();
        _scarfEdges.Clear();
        _gardenTools.Clear();
        _hunterShelfContents.Clear();
        _mortuaryDisplays.Clear();
        _sampleTrays.Clear();
        _oreTrays.Clear();
        _goldDisplayContents.Clear();
        _placedRadios.Clear();
        _radioSupports.Clear();
        _foldedStasisContacts.Clear();
        _deployedStasisContacts.Clear();
        _rodContacts.Clear();
        _shardFloors.Clear();
        _rawCuts.Clear();
        _ramenCups.Clear();
        _desertHats.Clear();
        _marineMasks.Clear();
        _strappedCases.Clear();
        _medicalKits.Clear();
        _compactBlockers.Clear();
        _wreckForeground.Clear();
        _damagedCompacts.Clear();
        _platformTanks.Clear();
        _coolerParts.Clear();
        _deckDisplays.Clear();
        _armoryItems.Clear();
        _vehicleProps.Clear();
        _emptyTrays.Clear();
        _trayWindows.Clear();
        _lockerWear.Clear();
        _lockerEdges.Clear();
        _workwear.Clear();
        _clanPieces.Clear();
        _materialDisplays.Clear();
        _stageKeys.Clear();
        _fieldBeds.Clear();
        _keepsakeEdges.Clear();
        _dressingEdges.Clear();
        _unaryVents.Clear();
        _fuelCans.Clear();
        _fuelWalls.Clear();
        _phoronSheets.Clear();
        _gardenBottles.Clear();
        _counterSupports.Clear();
        _gardenSprays.Clear();
        _lapelPins.Clear();
        _dressings.Clear();
        _coffeeMugs.Clear();
        _coffeeEdges.Clear();
        _medicalCylinders.Clear();
        _cylinderEdges.Clear();
        _emptyPacks.Clear();
        _packWheels.Clear();
        _smallPlates.Clear();
        _drinkCans.Clear();
        _washbasins.Clear();
        _carryBagItems.Clear();
        _carryBagWalls.Clear();
        _engineeringStock.Clear();
        _engineeringEdges.Clear();
        _utensils.Clear();
        _loosePills.Clear();
        _objectiveGear.Clear();
        _objectiveEdges.Clear();
        _looseControls.Clear();
        _signalEdges.Clear();
        _outerwear.Clear();
        _outerwearEdges.Clear();
        _medicalCaseEdges.Clear();
        _medicalCases.Clear();
        _sackSites.Clear();
        _hearingGear.Clear();
        _foldedLinens.Clear();
        _looseGear.Clear();
        _looseGearEdges.Clear();
        _figurines.Clear();
        _sheetStock.Clear();
        _supplyStacks.Clear();
        _smallGoods.Clear();
        _smallGoodsEdges.Clear();
        _sheetStockEdges.Clear();
        _colonyGarments.Clear();
        _uniformPiles.Clear();
        _uniformAnchors.Clear();
        _uniformLayers.Clear();
        _portableTanks.Clear();
        // CMU14 - colony drink stock.
        _canStandContacts.Clear();
        _canObstacles.Clear();
        _canStock.Clear();
        _sweetStock.Clear();
        _sweetEdges.Clear();
        _carpetSeats.Clear();
        _droppedToys.Clear();
        _toyWalls.Clear();
        _workshopTools.Clear();
        _handwearPiles.Clear();
        _workshopWalls.Clear();
        _handwearWalls.Clear();
        _periodicalStock.Clear();
        _periodicalEdges.Clear();
        _deskRadios.Clear();
        _writingDesk.Clear();
        _letterheadStock.Clear();
        _letterheadEdges.Clear();
        _officeDesk.Clear();
        _officePaperStock.Clear();
        _officePaperEdges.Clear();
        _stationMeals.Clear();
        _stationMealEdges.Clear();
        _stationDrinks.Clear();
        _stationDrinkEdges.Clear();
        _drinkStock.Clear();
        _drinkEdges.Clear();
        _eyewearItems.Clear();
        _eyewearWalls.Clear();
        _eyewearChairs.Clear();
        _surgeryTools.Clear();
        _medicalItems.Clear();
        _beltEdges.Clear();
        _beltItems.Clear();
        _mediaItems.Clear();
        _mediaEdges.Clear();
        _dinerItems.Clear();
        _dinerLamps.Clear();
        _sacks.Clear();
        _keepsakes.Clear();
        _openVials.Clear();
        _everydayProps.Clear();
        _galley.Clear();
        _giftContacts.Clear();
        _gamingDice.Clear();
        _medicalBags.Clear();
        _pocketPacks.Clear();
        _spentEnds.Clear();
        _openSnacks.Clear();
        _stripCurtains.Clear();
        _floorPelts.Clear();
        _medicalDispensers.Clear();
        _droppedSupplies.Clear();
        _smallCases.Clear();
        _seedPackets.Clear();
        _seedWalls.Clear();
        _printedBoxes.Clear();
        _colonyCones.Clear();
        _neonSigns.Clear();
        _beverageBottles.Clear();
        _canisterGauges.Clear();
        _looseSupplies.Clear();
        _supplyWalls.Clear();
        _desserts.Clear();
        _counterGoods.Clear();
        _kitDisplays.Clear();
        _trophyDisplays.Clear();
        _boneDisplays.Clear();
        _bouquets.Clear();
        _lighters.Clear();
        _candles.Clear();
        _mealTrays.Clear();
        _stockCartons.Clear();
        _pantryPackages.Clear();
        _bakingFoods.Clear();
        _handScanners.Clear();
        _sequoiaCans.Clear();
    }

    internal void CollectSheetContact(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        Vector2 position, float yaw, IReadOnlyList<CMU3DModelPart> parts, bool hasTabletopProp = true, bool hasDeskEquipment = true,
        bool hasMachineFrame = true, bool hasPlantBag = true, bool hasLightReplacer = true, bool hasRadio = false,
        bool hasStasisBag = true, bool hasLooseRods = true, bool hasRawFood = true, bool hasRamen = true,
        bool hasCorporateCap = true, bool hasSequoia = true, bool hasDesertHat = true, bool hasMarineMask = true,
        bool hasSupplyCase = true, bool hasSpecialistKit = true, bool hasHandScanner = true, bool hasPantryPackage = true,
        bool hasBakingFood = true, bool hasStockCarton = true, bool hasMealTray = true, bool hasCandle = true,
        bool hasMedicalBag = true, bool hasWorkwear = true, bool hasVehicleProp = true, bool hasGamingDice = true, bool hasLighter = true, bool hasPocketPacks = true,
        bool hasCurtains = true, bool hasNeon = true)
    {
        if (model.ID == ChitinTable || model.ID.StartsWith(ChitinPrefix, StringComparison.Ordinal))
        {
            var xform = Transform(uid);
            _chitinCoins.Add((uid, xform.ParentUid, xform.LocalPosition, model.GroundOffset, model.ID == ChitinTable));
        }
        if (MathF.Abs(yaw) < .0001f &&
            model.ID is ("CMU3DMapProduceProcessor" or "CMU3DFishingRodNaturalFinalCloud"))
            _processorContacts.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        if (MathF.Abs(yaw) < .00001f &&
            model.ID is ("CMU3DMapDialysis" or "CMU3DRMCRecharger" or "CMU3DMapSurgeryToolCMBoneGel" or
                "CMU3DMapEyewearRMCGlassesReagentHUDGlasses" or "CMU3DMapGaugeCMMiniTank" or
                "CMU3DPortableDefibrillator" or "CMU3DAlmayerTable" or "CMU3DSteelTable"))
            _dialysisSets.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                true, true, ModelId: model.ID));
        if (MathF.Abs(yaw) < .00001f &&
            model.ID is ("CMU3DMapFoldedIV" or "CMU3DMapCPRDummy" or "CMU3DEmptyLightReplacerCloud" or "CMU3DRMCBoxBodyBag") &&
            (model.ID != "CMU3DMapCPRDummy" || parts.All(p => p.Min.Y >= -.3f)))
            _trainingSets.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                true, true, ModelId: model.ID));
        if (model.ID.StartsWith("CMU3DMapSignalControl", StringComparison.Ordinal) &&
            parts.Any(p => p.Surface != null && p.SurfaceAxis == CMU3DSurfaceAxis.XY))
            _looseControls.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                true, true, ModelId: model.ID));
        if (model.ID is "CMU3DMapCMSeatPilot" or "CMU3DShipHullRMCERTShuttleWallStandard21" or
            "CMU3DShipHullRMCERTShuttleWallStandard15")
            _signalEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var ramen = model.ID == "CMU3DMapRamenCup";
        if (hasCurtains)
        {
            var curtain = model.ID.StartsWith("CMU3DMapPlasticFlaps", StringComparison.Ordinal);
            if (curtain || model.ID is "CMU3DConveyorBelt" or "CMU3DRailroadStraight" or "CMU3DRailroadBend" or
                "CMU3DInheritedStructureCMCatwalkShivaCloud")
                _stripCurtains.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    curtain, curtain, ModelId: model.ID, PantryContact: true));
        }
        var tank = model.ID == "CMU3DShipWaterCart";
        if (tank || model.ID == "CMU3DPlatformCorner")
            _platformTanks.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                tank, tank, ModelId: model.ID));
        var dispenser = model.ID == "CMU3DMapWaterTankWaterCooler";
        if (dispenser || model.ID == "CMU3DWaterCoolerStacksCloud")
            _coolerParts.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                dispenser, dispenser, ModelId: model.ID));
        var deckItem = IsDeckDisplay(model.ID);
        if (deckItem || model.ID is "CMU3DHunterStorageRack" or
            "CMU3DMapHunterBoneSkullTrophySkull2SouthOffsetNeg9xNeg3" or "CMU3DMapGalleyBaseItemBrokenGlassSouthOffset2x8" ||
            model.ID.StartsWith("CMU3DHunterDeck", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DPlanetCMUHunterShip", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DHunterTablePrison", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DHunterLightCMUHunterShipObjEffectHunterRuneCorner", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DMapFieldBedBedroll", StringComparison.Ordinal))
            _deckDisplays.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                deckItem, deckItem, ModelId: model.ID));
        var armoryItem = IsArmoryItem(model.ID);
        if (armoryItem || model.ID is "CMU3DInheritedCratesWeaponsCloud" or "CMU3DLooseRMCExplosivePlastic" or
            "CMU3DFieldCMGrenadeHighExplosiveCloud" or "CMU3DToilet" or
            "CMU3DInheritedLockersGunCabinetCloud" or "CMU3DRiotShield")
            _armoryItems.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                armoryItem, armoryItem, ModelId: model.ID));
        if (hasVehicleProp)
        {
            if (model.ID is "CMU3DStool" or "CMU3DBarrelBlue")
                _wreckForeground.Add((Transform(uid).ParentUid, new(uid, position, yaw, parts), model.ID == "CMU3DStool"));
            if (model.ID.StartsWith("CMU3DMapVehicleMonoSupron", StringComparison.Ordinal) &&
                model.ReferenceState?.Contains("_damage", StringComparison.Ordinal) == true)
                _damagedCompacts.Add(uid);
            if (model.ID == "CMU3DPlanetTerrainCave" || model.ID.StartsWith("CMU3DRMCPropVehicleMonoSupron", StringComparison.Ordinal))
                _compactBlockers.Add((Transform(uid).ParentUid, position, model.ID == "CMU3DPlanetTerrainCave"));
            var vehicle = model.ID.StartsWith("CMU3DMapVehicle", StringComparison.Ordinal);
            if (vehicle || model.ID is "CMU3DPlatformEdge" or "CMU3DPlatformCorner" or "CMU3DGrayStairs" or
                "CMU3DInheritedStructureCMCatwalkShivaCloud" or "CMU3DConveyorBelt" or "CMU3DPlatformStrataThree" or
                "CMU3DHybrisaPlatformThree" or "CMU3DHybrisaPlatformThreeCornerSmall" or "CMU3DPrisonCatwalk")
                _vehicleProps.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    vehicle, vehicle, ModelId: model.ID));
        }
        if (hasWorkwear)
        {
            var clothing = model.ID is
                "CMU3DMapAU14LACNBoots" or "CMU3DMapCMBootsThigh" or "CMU3DMapCMBootsJungleFilled" or
                "CMU3DMapAU14JungleM10Helmet" or "CMU3DMapRMCArmorHelmetPMCCorporateHybrisa" or
                "CMU3DMapRMCArmorSecurity" or "CMU3DMapRMCHelmetWelding" or
                "CMU3DMapRMCHoodBioWeYaAlt" or "CMU3DMapRMCWeldingGoggles";
            var peer = model.ID is
                "CMU3DMapRMCBootsRoyal" or "CMU3DRMCBootsVanBandolierWorldCloud" or
                "CMU3DHandCMWelderCloud" or "CMU3DRMCBoxFlashlights" or "CMU3DMapCMCrowbarRed" or
                "CMU3DRMCAshtrayPrintedSmallCloud" or "CMU3DSteelHandcuffs" or
                "CMU3DCMSheetMetal50" or "CMU3DMapWhiteHardhat" or "CMU3DWarningCone"
                or "CMU3DUtilityRMCToolboxSyndicateFilledCloud" or
                "CMU3DGreenMechanicalToolbox";
            if (clothing || peer || model.ID is
                "CMU3DPlatformKutjevoSM" or "CMU3DRMCEntityDesertWaterShallow" or
                "CMU3DStorageRack" or "CMU3DSteelTable" or "CMU3DPrisonCatwalk" or "CMU3DPlatformEdge"
                or "CMU3DStool" or "CMU3DMapRMCSpaceHeater" or
                "CMU3DStrappedCargoCase" or "CMU3DRMCRecharger")
                _workwear.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    clothing || peer, clothing, CurvedParts: peer, ModelId: model.ID, Workwear: true, ReliefContact: true));
        }
        if (hasWorkwear)
        {
            var dropped = model.ID.StartsWith("CMU3DMapLockerWear", StringComparison.Ordinal);
            var nearby = model.ID is "CMU3DLooseAU14CivilianKellandMiningClothes" or
                "CMU3DMapCMHandLabeler" or
                "CMU3DMapCrateSheetPlasteel" or
                "CMU3DRiotHelmetCloud" or
                "CMU3DTaserCloud" or
                "CMU3DUtilityCMMultitoolCloud";
            if (dropped || nearby || model.ID is "CMU3DBrownStorageRack" or
                "CMU3DMapStationRack" or
                "CMU3DPrisonCarpet" or
                "CMU3DStorageRack")
                _lockerWear.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    dropped || nearby, dropped, CurvedParts: nearby, ModelId: model.ID, Workwear: true, ReliefContact: true));
            if (model.ID is "CMU3DDeskLamp" or
                "CMU3DHybrisaResearchReinforcedStructuralWall" or
                "CMU3DShopCabinetAU14CashVendorLawEnforcement" or
                "CMU3DWoodenCoatStand")
                _lockerEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    false, false, ModelId: model.ID));
        }
        if (model.ID == "CMU3DDirectionalReinforcedWindow")
            _trayWindows.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var emptyTray = model.ID == "CMU3DMapEmptySurgicalTray";
        var trayPeer = model.ID is "CMU3DMapOpenVial" or "CMU3DUtilityRMCFlashlightPenCloud" or
            "CMU3DMapUniversalRecorder" or "CMU3DCMBeakerMedicalSmallCloud" or "CMU3DRMCDropperMedicalSmallCloud";
        if (emptyTray || trayPeer || model.ID == "CMU3DMapStationRack")
            _emptyTrays.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                emptyTray || trayPeer, emptyTray, CurvedParts: trayPeer, ModelId: model.ID, ReliefContact: true));
        var bone = model.ID.StartsWith("CMU3DMapHunterBone", StringComparison.Ordinal);
        if (bone || model.ID.StartsWith("CMU3DHunterDeck", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DPlanetCMUHunterShip", StringComparison.Ordinal) ||
            model.ID is "CMU3DHunterTrophyRackCenter" or "CMU3DCMUHunterShipWallTurfClosedWallHuntershipHunterBaseStructuralWall")
            _boneDisplays.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                bone, bone, ModelId: model.ID, PantryContact: true));
        var hunterItem = model.ID.StartsWith("CMU3DHunterShelf", StringComparison.Ordinal) ||
                         model.ID is "CMU3DShipWorktopTablet" or "CMU3DShipWorktopVials" ||
                         model.ID.StartsWith("CMU3DHunterBarProp", StringComparison.Ordinal) ||
                         model.ID.StartsWith("CMU3DHunterFreightSecureCrateStrapped", StringComparison.Ordinal);
        var trophy = model.ID.StartsWith("CMU3DMapHunterTrophy", StringComparison.Ordinal);
        if (trophy && model.ID.Contains("PeltTrophy", StringComparison.Ordinal))
        {
            if (model.ID.StartsWith("CMU3DMapHunterTrophyDronePelt", StringComparison.Ordinal) ||
                model.ID.StartsWith("CMU3DMapHunterTrophyRunnerPelt", StringComparison.Ordinal))
                _floorPelts.Add((uid, model.ID.Contains("DronePelt", StringComparison.Ordinal)));
            trophy = false;
        }
        if (trophy || bone || model.ID.StartsWith("CMU3DHunterDeck", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DPlanetCMUHunterShip", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DHunterTable", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DHunterTrophyRack", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DGalleryCMUHunterShip", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DMapGalley", StringComparison.Ordinal) ||
            model.ID is "CMU3DHunterRedGlassSouth" or "CMU3DCMUHunterShipWallTurfClosedWallHuntershipHunterBaseStructuralWall")
            _trophyDisplays.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                trophy, trophy, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DMapMedicalDispenser" or "CMU3DMapMedPanelDispenser" or "CMU3DMedilinkPortCloud")
        {
            var medicalVendor = model.ID != "CMU3DMedilinkPortCloud";
            _medicalDispensers.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                medicalVendor, medicalVendor, ModelId: model.ID, PantryContact: true));
        }
        if (hasNeon)
        {
            var sign = model.ID.StartsWith("CMU3DMapNeon", StringComparison.Ordinal);
            if (sign || model.ID is "CMU3DHybrisaOfficeStructuralWall" or "CMU3DEngineeringReinforcedWall" or
                "CMU3DHybrisaRibbedWall" or "CMU3DHybrisaWall" or "CMU3DHybrisaEngineeringWall" or
                "CMU3DHybrisaSpacePortStructuralWall" or "CMU3DBunkerStructuralWall" or "CMU3DReinforcedStructuralWall" or
                "CMU3DPrisonHullWall")
                _neonSigns.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    sign, sign, ModelId: model.ID));
        }
        var bottled = model.ID.StartsWith("CMU3DMapBottled", StringComparison.Ordinal);
        if (bottled || model.ID is "CMU3DStorageRack" or "CMU3DMapStationBed" or "CMU3DMapSequoiaBeerCan")
            _beverageBottles.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                bottled, bottled, ModelId: model.ID, PantryContact: true));
        var gauge = model.ID.StartsWith("CMU3DMapGauge", StringComparison.Ordinal);
        if (gauge || model.ID is "CMU3DStorageRack" or "CMU3DPrisonTable" or "CMU3DSteelTable" or
            "CMU3DRMCRecharger" or "CMU3DMapRMCWeldingGoggles")
            _canisterGauges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                gauge, gauge, ModelId: model.ID, PantryContact: true));
        var looseSupply = model.ID.StartsWith("CMU3DMapSundry", StringComparison.Ordinal);
        var groundsTin = model.ID == "CMU3DCoffeeGrounds";
        if (looseSupply || groundsTin || model.ID is "CMU3DSteelTable" or "CMU3DPoorWoodTable" or "CMU3DFancyWoodTable" or
            "CMU3DPrisonTable" or "CMU3DStorageRack" or "CMU3DSoroStorageRack" or
            "CMU3DRotaryPhone" or "CMU3DMapDressingCMSynthGraft" or "CMU3DCMSheetMetal10")
            _looseSupplies.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                looseSupply || groundsTin, looseSupply, CurvedParts: groundsTin, ModelId: model.ID, PantryContact: true));
        if (model.ID == "CMU3DReinforcedHeavyAlmayerAINoLightsStructuralWall")
            _supplyWalls.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var dessert = model.ID.StartsWith("CMU3DMapFoodCake", StringComparison.Ordinal);
        if (dessert || model.ID is "CMU3DSteelTable" or "CMU3DBakedCakeCheese" or "CMU3DBakedPieCherry" or "CMU3DFoldingChair")
            _desserts.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                dessert, dessert, ModelId: model.ID, PantryContact: true));
        var droppedSupply = model.ID is "CMU3DMapDropCMFlare" or "CMU3DMapDropRMCFlareCAS" or
            "CMU3DMapDropRuMCFlareWhite" or "CMU3DMapDropPillCanisterTricordrazine";
        if (droppedSupply || model.ID is "CMU3DStorageRack" or "CMU3DSoroStorageRack" or "CMU3DMapCMTableWooden" or
            "CMU3DAlmayerTable" or "CMU3DSteelTable" or "CMU3DInheritedStructureCMTableWoodenGamblingCloud" or
            "CMU3DArchTableCounterMetal" or "CMU3DHandRMCShovelCloud" or "CMU3DHandRMCRadioHandheldColonyOffCloud" or "CMU3DToilet" or "CMU3DRMCSpaceCash20")
        {
            // Support the body independently of the animated flame.
            var solid = droppedSupply && parts.Any(p => p.Label == "Flame") ? model.Parts : parts;
            _droppedSupplies.Add(new(new(uid, position, yaw, solid), Transform(uid).ParentUid, sprite,
                droppedSupply, droppedSupply, ModelId: model.ID, PantryContact: true));
        }
        var smallCase = model.ID.StartsWith("CMU3DMapSmallCase", StringComparison.Ordinal);
        if (smallCase || model.ID is "CMU3DStorageRack" or "CMU3DSoroStorageRack" or "CMU3DPrisonTable" or
            "CMU3DCMReinforcedTable" or "CMU3DSteelTable" or "CMU3DMapCMTableWooden" or "CMU3DAlmayerTable" or
            "CMU3DPaperSheet" or "CMU3DDeskLamp" or "CMU3DMapSheetCardboard" or "CMU3DElectricalToolbox" or "CMU3DInteriorCMRollerBed" or
            "CMU3DMapAnestheticCMAnestheticTankFilled" or "CMU3DCMPenFountainInheritedMiscCloud")
            _smallCases.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                smallCase, smallCase, ModelId: model.ID, PantryContact: true));
        var packet = model.ID.StartsWith("CMU3DMapSeedPack", StringComparison.Ordinal);
        var packetPeer = model.ID is "CMU3DHandRMCBucketCloud" or "CMU3DRMCPlayingCardDeckPrintedSmallCloud";
        if (packet || packetPeer || model.ID is "CMU3DInheritedStructureCMTableWoodenGamblingCloud" or
            "CMU3DPoorWoodTable" or "CMU3DHydroponicsTray" or "CMU3DStorageRack")
            _seedPackets.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                packet || packetPeer, packet, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DWoodStructuralWall" or "CMU3DHybrisaRibbedWall")
            _seedWalls.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var printedBox = model.ID.StartsWith("CMU3DMapPrintBox", StringComparison.Ordinal);
        if (printedBox || model.ID is "CMU3DSteelTable" or "CMU3DFancyWoodTable" or "CMU3DStorageRack" or
            "CMU3DMapStationRack" or "CMU3DSoroPrisonTable" or "CMU3DPrisonTable" or "CMU3DCMSheetMetal10" or
            "CMU3DMapFirstAidCase")
            _printedBoxes.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                printedBox, printedBox, ModelId: model.ID, PantryContact: true));
        if (model.ID.StartsWith("CMU3DColonyCone", StringComparison.Ordinal) && Math.Abs(yaw) < .0001f)
            _colonyCones.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, true, ModelId: model.ID));
        var counterItem = model.ID is "CMU3DMapCounterRMCFoodDonut" or "CMU3DMapCounterBrokenBottle";
        if (counterItem || model.ID is "CMU3DSteelTable" or "CMU3DFancyWoodTable" or
            "CMU3DStrataReinforcedStructuralWall" or "CMU3DWoodStructuralWall" or "CMU3DMapConsoleSystemsEast" or
            "CMU3DTakeawayCoffee" or "CMU3DAmberDepartmentTerminal" or "CMU3DMapRMCFoodSnackChipsPepper")
            _counterGoods.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                counterItem, counterItem, ModelId: model.ID, PantryContact: true));
        var kit = model.ID.StartsWith("CMU3DMapHunterKit", StringComparison.Ordinal) ||
                  model.ID.StartsWith("CMU3DMapHunterAid", StringComparison.Ordinal);
        if (kit || trophy || bone || model.ID.StartsWith("CMU3DHunterDeck", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DPlanetCMUHunterShip", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DHunterTable", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DHunterShelf", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DGalleryCMUHunterShip", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DMapGalley", StringComparison.Ordinal) ||
            model.ID is "CMU3DHunterRedGlassEast" or "CMU3DHunterStorageRack" or "CMU3DCMUHunterShipWallTurfClosedWallHuntershipHunterBaseStructuralWall")
            _kitDisplays.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                kit, kit, ModelId: model.ID, PantryContact: true));
        var garment = model.ID.StartsWith("CMU3DMapClanWear", StringComparison.Ordinal);
        if (garment || model.ID is GuardianModel or RunedWallModel or "CMU3DMapStationRack")
            _clanPieces.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                garment, garment, ModelId: model.ID, PantryContact: true));
        var materialDisplay = model.ID.StartsWith("CMU3DMapHunterMaterial", StringComparison.Ordinal) ||
                              model.ID.StartsWith("CMU3DMapHunterOre", StringComparison.Ordinal);
        if (materialDisplay || model.ID.StartsWith("CMU3DHunterDeck", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DPlanetCMUHunterShip", StringComparison.Ordinal) ||
            hunterItem || model.ID == "CMU3DHunterStorageRack")
            _materialDisplays.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                materialDisplay, materialDisplay, ModelId: model.ID, PantryContact: true));
        var stageKey = model.ID.StartsWith("CMU3DMapStage", StringComparison.Ordinal);
        if (stageKey || model.ID is "CMU3DPrisonCarpet" or "CMU3DPlanetCarpetChapel")
            _stageKeys.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                stageKey, stageKey, ModelId: model.ID, PantryContact: true));
        var fieldBed = model.ID.StartsWith("CMU3DMapFieldBed", StringComparison.Ordinal);
        if (fieldBed || model.ID.StartsWith("CMU3DHunterDeck", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DPlanetCMUHunterShip", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DMapHunterBone", StringComparison.Ordinal) ||
            model.ID is "CMU3DHunterStorageRack" or "CMU3DSoroStorageRack" or "CMU3DCMRollerBedSpawnFolded" or
                "CMU3DRMCBoxSterileMask" or "CMU3DRMCBoxLatexGloves" or "CMU3DSurgicalTray" or "CMU3DSteelTable")
            _fieldBeds.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                fieldBed, fieldBed, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DHybrisaRibbedWall" or "CMU3DCurtainRMCCurtainRedClosed")
            _keepsakeEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        if (model.ID is "CMU3DEmptyLightReplacerCloud" or "CMU3DPlanetTerrainSolaris" or GauzeBand)
            _dressingEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var unaryVent = model.ID.StartsWith("CMU3DMapUnaryVent", StringComparison.Ordinal) ||
                        model.ID.StartsWith("CMU3DMapTrinary", StringComparison.Ordinal);
        if (unaryVent || model.ID.StartsWith("CMU3DMapGasPipeStraightAlt1", StringComparison.Ordinal) || model.ID is "CMU3DReduxCableApcExtension" or "CMU3DMapAtmosDeviceFanDirectional" or "CMU3DReduxIgniter")
            _unaryVents.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, unaryVent, ModelId: model.ID));
        var fuelCan = model.ID.StartsWith("CMU3DMapFuelCan", StringComparison.Ordinal);
        var fuelPeer = model.ID == "CMU3DMapCMCrowbarRed";
        if (fuelCan || fuelPeer || model.ID is "CMU3DSteelTable" or "CMU3DStorageRack" or "CMU3DMapStationRack" or
            "CMU3DSoroStorageRack" or "CMU3DMetalCatwalk" or "CMU3DPrisonCatwalk" or "CMU3DReduxCableApcExtension")
            _fuelCans.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                fuelCan || fuelPeer, fuelCan, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DReinforcedPrisonWall" or "CMU3DMapVehicleVanDamagedSouth")
            _fuelWalls.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var phoron = model.ID == "CMU3DMapSheetPhoron";
        var phoronPeer = model.ID is "CMU3DMaterialLeisureMetalRods1Cloud" or "CMU3DMapCMHandLabeler";
        if (phoron || phoronPeer || model.ID is "CMU3DSteelTable" or "CMU3DStorageRack" or "CMU3DAlmayerTable" or
            "CMU3DPrisonTable" or "CMU3DRequisitionDesk" or "CMU3DPrisonCatwalk" or "CMU3DOpenHopperReagentGrinder")
            _phoronSheets.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                phoron || phoronPeer, phoron, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DMapShipGrinderLarge" or "CMU3DMapShipGlassDropper" or "CMU3DMapMedicalBottleMindbreaker" ||
            model.ID.StartsWith("CMU3DMapGardenChemistryBottle", StringComparison.Ordinal))
            _gardenBottles.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                true, true, ModelId: model.ID));
        var spray = model.ID is "CMU3DMapGardenPlantBGoneSpray" or "CMU3DMapGardenWeedSpray";
        if (spray || model.ID is "CMU3DSteelTable" or "CMU3DAlmayerTable" or "CMU3DPrisonTable" or
            "CMU3DStorageRack" or "CMU3DMapPrintedBookScientistsGuidebook" or "CMU3DLooseHatchet" or
            "CMU3DBareClipboard" or "CMU3DRMCBoxShotgunBuckshot" or "CMU3DLooseMiniHoe" or
            "CMU3DHandCMWirecutterCloud" or "CMU3DRMCBoxFlashlights" or "CMU3DEmptyLightReplacerCloud")
            _gardenSprays.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                spray, spray, ModelId: model.ID, PantryContact: true));
        var pin = model.ID.StartsWith("CMU3DMapLapelPin", StringComparison.Ordinal);
        if (pin || model.ID is "CMU3DSteelTable" or "CMU3DFoldingChair")
            _lapelPins.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                pin, pin, SeatOnly: model.ID == "CMU3DFoldingChair", ModelId: model.ID, PantryContact: true));
        var dressing = model.ID.StartsWith("CMU3DMapDressing", StringComparison.Ordinal);
        var dressingPeer = model.ID is "CMU3DMapHF2HandScanner" or
            "CMU3DHandRMCRadioHandheldColonyOffCloud" or
            "CMU3DMapRMCZippo";
        if (dressing || dressingPeer || model.ID is "CMU3DSteelTable" or
            "CMU3DUtilityRMCToolboxMechanicalCloud" or
            "CMU3DInteriorCMRollerBed" or
            "CMU3DPrisonTable" or
            "CMU3DFoldingChair" or
            "CMU3DStorageRack")
            _dressings.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                dressing || dressingPeer, dressing, ModelId: model.ID, PantryContact: true));
        var mug = model.ID.StartsWith("CMU3DMapCoffeeMug", StringComparison.Ordinal);
        if (mug || model.ID is "CMU3DPoorWoodTable" or
            "CMU3DFancyWoodTable" or
            "CMU3DBlackDesk" or
            "CMU3DRequisitionDesk" or
            "CMU3DMicrowave" or
            "CMU3DHandCMStampApprovedCloud" or
            "CMU3DHandCMStampDeniedCloud" or
            "CMU3DMapKeepsakeRMCStampSPP")
            _coffeeMugs.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                mug, mug, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DMetalAlmayerStructuralWall" or
            "CMU3DCameraTerminalEast" or
            "CMU3DDrinkMugOneDrinksExtraCloud" or
            "CMU3DUtilityRMCBinocularsCivCloud" or
            "CMU3DSecurityCRTTerminal" or
            "CMU3DRMCCoffeeCupFilledDrinksExtraCloud")
            _coffeeEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var cylinder = model.ID == "CMU3DMapAnestheticCMAnestheticTankFilled";
        var cylinderMaskPeer = model.ID == "CMU3DMapDressingCMMaskGasMedical";
        if (cylinder || cylinderMaskPeer || model.ID is "CMU3DSteelTable" or "CMU3DSurgicalTray")
            _medicalCylinders.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                cylinder || cylinderMaskPeer, cylinder, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DHybrisaMedicalWall" or "CMU3DSolarisReinforcedStructuralWall" or
            "CMU3DHybrisaResearchReinforcedStructuralWall" or "CMU3DEmptyLightReplacerCloud")
            _cylinderEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var emptyPack = model.ID == "CMU3DMapEmptyPackCMBloodPack";
        if (emptyPack || model.ID is "CMU3DSteelTable" or "CMU3DStorageRack")
            _emptyPacks.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                emptyPack, emptyPack, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DIVStand" or "CMU3DInteriorCMRollerBedAlternate")
            _packWheels.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var smallPlate = model.ID.StartsWith("CMU3DMapPlateFoodPlate", StringComparison.Ordinal);
        var plateFood = model.ID == "CMU3DMapRawFoodRotten";
        if (smallPlate || plateFood || model.ID is "CMU3DPoorWoodTable" or "CMU3DFancyWoodTable" or
            "CMU3DSteelTable" or "CMU3DDecorFloorTrashbags2" or "CMU3DFullTrashBag")
            _smallPlates.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                smallPlate || plateFood, smallPlate, ModelId: model.ID, PantryContact: true));
        var drinkCan = model.ID is "CMU3DMapDrinkCanDrinkBeerCan" or "CMU3DMapDrinkCanDrinkGrapeCan";
        if (drinkCan || model.ID is "CMU3DPoorWoodTable" or "CMU3DRequisitionDesk" or "CMU3DStorageRack")
            _drinkCans.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                drinkCan, drinkCan, ModelId: model.ID, PantryContact: true));
        var washbasin = model.ID == "CMU3DMapWashbasinWall";
        if (washbasin || model.ID is "CMU3DArchTableWood" or "CMU3DArchTable" or "CMU3DReinforcedTable")
            _washbasins.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                washbasin, washbasin, ModelId: model.ID, PantryContact: true));
        var instrument = model.ID.StartsWith("CMU3DMapMedKit", StringComparison.Ordinal);
        if (instrument || model.ID is "CMU3DStorageRack" or "CMU3DSteelTable" or "CMU3DSurgicalTray" or
            "CMU3DCMHemostatMedicalSmallCloud" or "CMU3DOpenBlackLaptop" or "CMU3DRMCSpaceCash100" or "CMU3DTakeawayCoffee")
            _medicalItems.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                instrument, instrument, ModelId: model.ID, PantryContact: true));
        var carryBag = model.ID.StartsWith("CMU3DMapCarryBag", StringComparison.Ordinal);
        var bagPeer = model.ID is "CMU3DMapCMHandLabeler" or "CMU3DMapDinerFoodPacketMRETrash" or "CMU3DMapRMCFoodPacketHotdogTrash" or
                "CMU3DMapMedicCarryBag" or
                "CMU3DRMCBoxSyringe" or
                "CMU3DCMPenClickyInheritedMiscCloud" or
                "CMU3DHandRMCRadioHandheldColonyOffCloud" or
                "CMU3DMapEyewearRMCGlassesReagentHUDGlasses" or
                "CMU3DMapDressingCMSynthGraft" or
                "CMU3DPaperBin" or
                "CMU3DCMBeakerMedicalSmallCloud" or
                "CMU3DCMBeakerLargeMedicalSmallCloud";
        if (carryBag || bagPeer || model.ID is "CMU3DSandbagBarricade" or "CMU3DHandRMCBucketCloud" or "CMU3DMapStationRack" or
                "CMU3DPlanetAsh" or "CMU3DPoorWoodTable" or "CMU3DSteelTable" or "CMU3DStool" or
                "CMU3DStorageRack" or "CMU3DWaterTank")
            _carryBagItems.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                carryBag || bagPeer, carryBag, ModelId: model.ID, PantryContact: true));
        if (model.ID == "CMU3DStrataWall")
            _carryBagWalls.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var engineering = model.ID.StartsWith("CMU3DMapEngineeringStock", StringComparison.Ordinal);
        var engineeringPeer = model.ID is "CMU3DMapSmallCaseCMPillCanister" or "CMU3DElectricalToolbox" or
                "CMU3DFieldCMEntrenchingToolCloud" or "CMU3DGreenMechanicalToolbox" or
                "CMU3DHandCMCrowbarCloud" or "CMU3DHandCMScrewdriverCloud" or
                "CMU3DHandCMWelderCloud" or "CMU3DHandCMWirecutterCloud" or
                "CMU3DLooseHardhatYellow" or "CMU3DMapCableCoilLV" or
                "CMU3DMapSheetCardboard" or "CMU3DPaperSheet";
        if (engineering || engineeringPeer || model.ID is "CMU3DSteelTable" or "CMU3DStorageRack" or
                "CMU3DPrisonCatwalk" or "CMU3DMapTelecomBlackBox" or
                "CMU3DSensorComputer")
            _engineeringStock.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                engineering || engineeringPeer, engineering, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DBlueFourMonitorBank" or "CMU3DSolarisReinforcedStructuralWall" or
                "CMU3DMapHybrisaDisplayWallMeterRed" or "CMU3DHybrisaResearchReinforcedStructuralWall" or
                "CMU3DStrataWall" or "CMU3DCoffeeGrounds" or
                "CMU3DMapGardenPlantBGoneSpray" or "CMU3DMapGaugeRMCES11MobileFuelCanister" or
                "CMU3DPaperBin")
            _engineeringEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var utensil = model.ID.StartsWith("CMU3DMapCutlery", StringComparison.Ordinal);
        if (utensil || model.ID is "CMU3DLoosePlasticKnife" or "CMU3DSoroPrisonTable")
            _utensils.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                utensil || model.ID == "CMU3DLoosePlasticKnife", utensil, ModelId: model.ID, PantryContact: true));

        var loosePill = model.ID.StartsWith("CMU3DMapPillStock", StringComparison.Ordinal);
        if (loosePill || model.ID is "CMU3DMapSeedPackCannabisSeeds" or "CMU3DPoorWoodTable")
            _loosePills.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                loosePill || model.ID == "CMU3DMapSeedPackCannabisSeeds", loosePill, ModelId: model.ID, PantryContact: true));

        var objectiveItem = model.ID.StartsWith("CMU3DMapObjectiveGear", StringComparison.Ordinal);
        if (model.ID == "CMU3DAmberDepartmentTerminal")
            _objectiveEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        if (objectiveItem || model.ID == "CMU3DSteelTable")
            _objectiveGear.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                objectiveItem, objectiveItem, ModelId: model.ID, PantryContact: true));

        var outerwear = model.ID.StartsWith("CMU3DMapOuterwear", StringComparison.Ordinal);
        if (model.ID is "CMU3DStrataWall" or
            "CMU3DHybrisaRibbedWall" or
            "CMU3DReinforcedPrisonWall" or
            "CMU3DKutjevoRockBorder" or
            "CMU3DWallPlastitaniumIndestructibleStructuralWall" or
            "CMU3DDisplayRMCTargetArmored" or
            "CMU3DWoodenCoatStand" or
            "CMU3DFilingCabinet" or
            "CMU3DRMCBoxSyringe" or
            "CMU3DMapStationDrinkDrinkTeacup" or
            "CMU3DPlanetRMCTyrargoStick02" or
            "CMU3DHybrisaWall" or
            "CMU3DMapRMCRadiatorRedEast")
            _outerwearEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        if (outerwear || model.ID is "CMU3DStorageRack" or
            "CMU3DFieldRMCMagazineLMGM60Cloud" or
            "CMU3DInheritedStructureCMChairOfficeWhiteCloud" or
            "CMU3DSteelTable" or
            "CMU3DFancyWoodTable" or
            "CMU3DPrisonCarpet" or
            "CMU3DMapStationRack" or
            "CMU3DMapVisorsPensAU14HelmetGarbRiotVisor" or
            "CMU3DMaterialLeisureRollingPinCloud" or
            "CMU3DHandRMCShovelCloud" or
            "CMU3DRMCHeadBeretTSEWorldCloud" or
            "CMU3DMapEyewearRMCGlassesAviatorsSilver" or
            "CMU3DCMHeadDressBluesWorldCloud" or
            "CMU3DLaceupShoesCloud" or
            "CMU3DMapPrintBoxBoxInflatable" or
            "CMU3DMapRMCHazardVestTMCC" or
            "CMU3DRMCBeltHolsterPistolTSEFilledL54WorldCloud" or
            "CMU3DRMCKitchenKnifeButcherInheritedMiscCloud")
            _outerwear.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                outerwear, outerwear, ModelId: model.ID, Workwear: true, ReliefContact: true));
        if (model.ID.StartsWith("CMU3DFireCabinetHybrisa", StringComparison.Ordinal))
            _medicalCaseEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        if (model.ID == "CMU3DShipWhiteMedicalCase")
            _medicalCases.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                true, true, ModelId: model.ID, PantryContact: true));
        var refuseSack = model.ID == "CMU3DMapRefuseSackTrashBag";
        if (refuseSack || model.ID is "CMU3DEmptyLightReplacerCloud" or "CMU3DUtilityCMJanitorialCartCloud" or
            "CMU3DJanitorialMop" or
            "CMU3DHandRMCBucketJanitorialCloud" or
            "CMU3DUtilityCMWetSignCloud" or
            "CMU3DSoapBar" or
            "CMU3DStorageRack" or
            "CMU3DMapStationRack" or
            "CMU3DInheritedStructureCMCatwalkShivaCloud" or
            "CMU3DSteelTable")
            _sackSites.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                refuseSack, refuseSack, ModelId: model.ID, PantryContact: true));
        var hearing = model.ID.StartsWith("CMU3DMapHearing", StringComparison.Ordinal);
        if (hearing || model.ID is "CMU3DInheritedStructureCMChairOfficeWhiteCloud" or "CMU3DStorageRack" or
            "CMU3DSteelTable" or "CMU3DFieldRMCSpeedLoader357Cloud")
            _hearingGear.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                hearing, hearing, ModelId: model.ID, PantryContact: true));
        var linen = model.ID.StartsWith("CMU3DMapLinen", StringComparison.Ordinal) && model.ID != "CMU3DMapLinenMedicalBed";
        if (linen || model.ID is "CMU3DBedsheetBrown" or "CMU3DRMCBedAlt" or "CMU3DRMCBedDingy" or
            "CMU3DMapStationBed" or "CMU3DMapLinenMedicalBed" or "CMU3DFoldingChair")
            _foldedLinens.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                linen || model.ID == "CMU3DBedsheetBrown", linen, SeatOnly: model.ID == "CMU3DFoldingChair",
                ModelId: model.ID, PantryContact: true));
        var looseGear = model.ID.StartsWith("CMU3DMapVisorsPens", StringComparison.Ordinal);
        if (model.ID == "CMU3DMetalAlmayerStructuralWall")
            _looseGearEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        if (looseGear || model.ID is "CMU3DRMCBedAlt" or "CMU3DRiotHelmetCloud" or "CMU3DStorageRack" or "CMU3DRequisitionDesk" or
            "CMU3DStrappedCargoCase" or "CMU3DLargeWoodCrate")
            _looseGear.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                looseGear || model.ID == "CMU3DRiotHelmetCloud", looseGear, ModelId: model.ID, PantryContact: true));
        var figurine = model.ID.StartsWith("CMU3DMapFigurines", StringComparison.Ordinal);
        if (figurine || model.ID is "CMU3DSteelTable" or "CMU3DPrisonTable")
            _figurines.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                figurine, figurine, ModelId: model.ID, PantryContact: true));
        var looseSupplyStack = model.ID is "CMU3DMapSupplyMaterialBones" or "CMU3DMapSupplyMaterialDurathread";
        if (Math.Abs(yaw) < .0001f && (looseSupplyStack || model.ID is "CMU3DMapSupplyMaterialDiamond" or "CMU3DMapSupplyMaterialWoodPlank" or
                "CMU3DMapSheetGlassSheetClockworkGlass" or "CMU3DMapSheetGlassSheetPaper"))
            _supplyStacks.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                looseSupplyStack, looseSupplyStack, ModelId: model.ID));
        var smallGood = model.ID.StartsWith("CMU3DMapSmallGoods", StringComparison.Ordinal);
        if (smallGood || model.ID is "CMU3DMapSundryRMCMaintenanceJack" or "CMU3DHandCMScrewdriverCloud" or
            "CMU3DFaxMachine" or "CMU3DPrisonTable" or "CMU3DFancyWoodTable" or "CMU3DRequisitionDesk" or
            "CMU3DSteelTable" or
            "CMU3DStorageRack" or
            "CMU3DBareClipboard" or
            "CMU3DMapOuterwearRMCCoatBomberGrey" or
            "CMU3DMapOuterwearRMCJacketCorporateBlack" or
            "CMU3DRMCShoesBlack" or
            "CMU3DCMPenClickyInheritedMiscCloud" or
            "CMU3DHandRMCRadioHandheldColonyOffCloud" or
            "CMU3DLooseWrench" or
            "CMU3DMapDropCMFlare" or
            "CMU3DMapFoodCakeOrangeSlice" or
            "CMU3DMapPrintedBookBase" or
            "CMU3DPaperSheet" or
            "CMU3DRMCBoxHandcuffs" or
            "CMU3DRMCSpaceCash100")
            _smallGoods.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                smallGood, smallGood, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DHybrisaRibbedWall" or
            "CMU3DAmberDepartmentTerminal" or
            "CMU3DMapConsoleSystemsEast")
            _smallGoodsEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var sheetStockItem = model.ID.StartsWith("CMU3DMapSheetGlass", StringComparison.Ordinal);
        var sheetStockPeer = model.ID is "CMU3DInteriorRMCSheetCardboard25" or "CMU3DMapMetal30" or
            "CMU3DMapPlasticSmall" or "CMU3DMaterialLeisureGlass50Cloud" or "CMU3DPlanetIngotGold" or
            "CMU3DRMCSheetPlastic" or "CMU3DMapCrateSheetPlasteel";
        if (model.ID is "CMU3DAutolatheCloud" or "CMU3DWallPlastitaniumIndestructibleStructuralWall" or
            "CMU3DHybrisaSpacePortReinforcedStructuralWall")
            _sheetStockEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        if (sheetStockItem || sheetStockPeer || model.ID is "CMU3DMapStationRack" or "CMU3DSoroStorageRack" or
            "CMU3DSteelTable" or "CMU3DStorageRack" or "CMU3DPaperBin")
            _sheetStock.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                sheetStockItem || sheetStockPeer, sheetStockItem, ModelId: model.ID, PantryContact: true));

        var portableTank = model.ID.StartsWith("CMU3DMapPortableAir", StringComparison.Ordinal);
        var tankPeer = model.ID is "CMU3DInteriorCMStasisBagFolded" or "CMU3DMapEyewearRMCGlassesReagentHUDGlasses";
        if (portableTank || tankPeer || model.ID is "CMU3DSteelTable" or "CMU3DStorageRack")
            _portableTanks.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                portableTank || tankPeer, portableTank, CurvedParts: tankPeer, ModelId: model.ID, ReliefContact: true));
        if (model.ID is "CMU3DStrataWall" or "CMU3DPlanetTerrainStrataDirtyIce")
            _toyWalls.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        if (model.ID is "CMU3DMapStationFixtureChairWood" or "CMU3DMapCMChairAlt" or "CMU3DComfyChairAlpha" or "CMU3DFoldingChair" or
            "CMU3DChair" or "CMU3DWoodCouchEnd" or "CMU3DToilet")
        {
            var back = parts.Where(p => p.Min.Y > 0 && p.Max.Z > .65f).ToArray();
            if (back.Length > 0)
                _toyWalls.Add(new(new(uid, position, yaw, back), Transform(uid).ParentUid, sprite,
                    false, false, ModelId: model.ID));
        }
        if (model.ID is "CMU3DMapStationFixtureChairWood" or "CMU3DPlanetBlackConnectedCarpet")
        {
            var woodSeat = model.ID == "CMU3DMapStationFixtureChairWood";
            _carpetSeats.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                woodSeat, woodSeat, ModelId: model.ID, ReliefContact: true));
        }
        // CMU14 - colony drink stock.
        var stockCan = model.ID.StartsWith("CMU3DMapCMDrinkCan", StringComparison.Ordinal);
        var oldBobda = model.ID is "CMU3DBobdaBlueCloud" or "CMU3DBobdaCherryCloud" or "CMU3DBobdaClassicCloud";
        if (stockCan || oldBobda || model.ID is "CMU3DStorageRack" or "CMU3DSteelTable")
            _canStock.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                stockCan || oldBobda, stockCan, ModelId: model.ID));
        if (model.ID is "CMU3DMapRMCFoodSnackKeplarCrisps" or "CMU3DMapRMCCrateMini" or "CMU3DMapPlankSingles" or
            "CMU3DMapConsoleCommunicationsSouth" or "CMU3DRMCBoxBodyBag" or "CMU3DDeskLamp" or
            "CMU3DRMCDrinkAlcoholSakeDrinksExtraCloud" or "CMU3DDoorVariantsCMU3DSecureWindoor" or "CMU3DWallTelevision" or
            "CMU3DHybrisaWall" or "CMU3DBunkerStructuralWall" or "CMU3DFoodPizzaBoxCloud" or
            "CMU3DMapSequoiaBeerCan" or "CMU3DMapRMCBoxPizza" or "CMU3DBeerLiteCan")
            _canObstacles.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        if (model.ID is "CMU3DMapSheetCardboard" or "CMU3DFancyWoodTable" or "CMU3DPoorWoodTable" or
            "CMU3DRequisitionDesk" or "CMU3DPrisonTable" or "CMU3DSteelTable")
            _canStandContacts.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID, ReliefContact: true));
        var sweet = model.ID.StartsWith("CMU3DMapSweet", StringComparison.Ordinal);
        var bun = model.ID == "CMU3DMapStationFoodFoodBreadBun";
        if (sweet || bun || model.ID is "CMU3DSteelTable" or "CMU3DMapStationRack" or "CMU3DFloorVentPump")
            _sweetStock.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                sweet || bun, sweet, CurvedParts: bun, ModelId: model.ID, ReliefContact: true));
        if (model.ID is "CMU3DPottedPlant1" or "CMU3DMapLooseTelephone" or "CMU3DMicrowave")
            _sweetEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var droppedToy = model.ID.StartsWith("CMU3DMapToy", StringComparison.Ordinal);
        var toyPeer = model.ID is "CMU3DMapLapelPinLesbian" or "CMU3DMapLapelPinTrans" or "CMU3DMapBottledDrinkBeerBottleFull" or
            "CMU3DCMPenClickyInheritedMiscCloud";
        if (droppedToy || toyPeer || model.ID is "CMU3DMapStationFixtureChairWood" or "CMU3DShopCabinetShipChess" or
            "CMU3DMapCMChairAlt" or "CMU3DComfyChairAlpha" or "CMU3DFoldingChair" or
            "CMU3DChair" or "CMU3DWoodCouchEnd" or "CMU3DToilet" or
            "CMU3DRMCBedBunkBlue" or "CMU3DSteelTable" or "CMU3DMapStationBed" or
            "CMU3DBedroll" or "CMU3DBedsheetBrown" or "CMU3DPaperBin")
            _droppedToys.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                droppedToy || toyPeer, droppedToy, CurvedParts: toyPeer, ModelId: model.ID, ReliefContact: true));
        if (model.ID == "CMU3DWallPlastitaniumIndestructibleStructuralWall")
            _workshopWalls.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var droppedWorkshopTool = model.ID.StartsWith("CMU3DMapWorkTool", StringComparison.Ordinal);
        var workshopPeer = model.ID is "CMU3DHandCMScrewdriverCloud" or "CMU3DCryoxadoneBeakerSmallDrinksExtraCloud" or
            "CMU3DCMSheetMetal10" or "CMU3DMapEyewearRMCHippieGlassesMidnight" or "CMU3DMapRMCHelmetWelding";
        if (droppedWorkshopTool || workshopPeer || model.ID is "CMU3DMapStationRack" or "CMU3DSoroStorageRack" or
            "CMU3DInheritedStructureRMCCatwalkHybrisaCloud" or "CMU3DMetalCatwalk")
            _workshopTools.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                droppedWorkshopTool || workshopPeer, droppedWorkshopTool, CurvedParts: workshopPeer, ModelId: model.ID, ReliefContact: true));
        var handwear = model.ID.StartsWith("CMU3DMapHandwear", StringComparison.Ordinal);
        var handwearPeer = model.ID is "CMU3DMapPlankSingles" or "CMU3DFieldAU14TeleBatonCloud" or "CMU3DMapOuterwearRMCHydroApron" or
            "CMU3DMapCMCrowbarRed" or "CMU3DTaserCloud" or "CMU3DMaterialLeisureRollingPinCloud" or
            "CMU3DMapRMCWeldingGoggles" or "CMU3DGenericHeadsetCloud" or "CMU3DMapFieldBinoculars" or
            "CMU3DHandRMCShovelCloud";
        if (handwear || handwearPeer || model.ID is "CMU3DSteelTable" or "CMU3DSoroPrisonTable" or "CMU3DStorageRack" or
            "CMU3DFancyWoodTable" or "CMU3DPoorWoodTable" or "CMU3DPrisonTable" or
            "CMU3DMapStationRack" or "CMU3DHydroponicsTray" or "CMU3DDeskLamp")
            _handwearPiles.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                handwear || handwearPeer, handwear, CurvedParts: handwearPeer, ModelId: model.ID, ReliefContact: true));
        if (model.ID is "CMU3DReinforcedPrisonWall" or "CMU3DCameraTerminalNorth")
            _handwearWalls.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        if (IsUniformAnchor(model.ID))
            _uniformAnchors.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, false, false,
                ModelId: model.ID));
        if (model.ID.StartsWith("CMU3DColonyGarment", StringComparison.Ordinal))
            _colonyGarments.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                true, true, ModelId: model.ID, ReliefContact: true));
        var foldedUniform = model.ID.StartsWith("CMU3DMapFoldedUniform", StringComparison.Ordinal);
        var rackItem = model.ID is "CMU3DMapRedHardhat" or "CMU3DBedrollFolded";
        if (foldedUniform || rackItem || model.ID is "CMU3DStorageRack" or "CMU3DBrownStorageRack" or "CMU3DPlanetSpiderWeb")
            _uniformPiles.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                foldedUniform || rackItem, foldedUniform, CurvedParts: rackItem, ModelId: model.ID, ReliefContact: true));
        var periodical = model.ID.StartsWith("CMU3DMapPeriodical", StringComparison.Ordinal) ||
            model.ID == "CMU3DMapCarryBagPouchSmallDrop";
        var periodicalPeer = model.ID is "CMU3DRMCSpaceCash1000" or
            "CMU3DRMCMagazineBootsN113PrintedSmallCloud" or "CMU3DUtilityRMCBinocularsCivCloud" or
                "CMU3DMapLockerWearRMCArmorVest";
        if (periodical || periodicalPeer || model.ID is "CMU3DBedsheetGreen" or "CMU3DSteelTable" or
                "CMU3DBed" or "CMU3DPrisonTable" or
                "CMU3DRequisitionDesk")
            _periodicalStock.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                periodical || periodicalPeer, periodical, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DHybrisaRibbedWall" or "CMU3DPersonalDesktop")
            _periodicalEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        if (model.ID is "CMU3DPen" or "CMU3DPaperBin" or "CMU3DDeskLamp" or "CMU3DCMReinforcedTable")
            _writingDesk.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                model.ID == "CMU3DPen", model.ID == "CMU3DPen", ModelId: model.ID, PantryContact: true));
        if (model.ID == "CMU3DHandRMCRadioHandheldColonyOffCloud")
            _deskRadios.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                true, true, ModelId: model.ID));
        var letterhead = model.ID.StartsWith("CMU3DMapLetterhead", StringComparison.Ordinal);
        var letterheadPeer = model.ID is "CMU3DPen" or "CMU3DPlanetRMCPaperScrapProp";
        if (letterhead || letterheadPeer || model.ID is "CMU3DSteelTable" or "CMU3DStorageRack" or
                "CMU3DPrisonTable" or "CMU3DRequisitionDesk" or
                "CMU3DFancyWoodTable")
            _letterheadStock.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                letterhead || letterheadPeer, letterhead, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DDirectionalReinforcedWindow" or "CMU3DPersonalDesktop" or
                "CMU3DMapRMCBriefcase" or "CMU3DShivaReinforcedFabStructuralWall" or
                "CMU3DDeskLamp")
            _letterheadEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        if (model.ID == "CMU3DPersonalDesktop" && MathF.Abs(MathF.IEEERemainder(yaw + MathF.PI/2, MathF.Tau)) < .0001f ||
            MathF.Abs(yaw) < .0001f && model.ID is ("CMU3DMapPrintedBookBase" or "CMU3DRotaryPhone" or
                "CMU3DFolderYellow" or "CMU3DMapOfficePaperBoxFolderGreen" or "CMU3DSteelTable"))
        {
            var movable = model.ID != "CMU3DSteelTable";
            _officeDesk.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                movable, movable, ModelId: model.ID, PantryContact: true));
        }
        var officePaper = model.ID.StartsWith("CMU3DMapOfficePaper", StringComparison.Ordinal);
        var officePaperPeer = model.ID is "CMU3DFolderRed" or "CMU3DFolderYellow";
        if (officePaper || officePaperPeer || model.ID is "CMU3DSteelTable" or "CMU3DAlmayerTable" or
                "CMU3DPoorWoodTable")
            _officePaperStock.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                officePaper || officePaperPeer, officePaper, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DPersonalDesktop" or "CMU3DRotaryPhone")
            _officePaperEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var stationMeal = model.ID.StartsWith("CMU3DMapStationFood", StringComparison.Ordinal);
        var mealPeer = model.ID is "CMU3DRMCFork" or "CMU3DLooseKitchenKnife" or
                "CMU3DLooseSpoon" or "CMU3DMapFoodCheeseSlice" or
                "CMU3DFoodContainerEggExtraCloud" or "CMU3DRMCFoodSnackCheeseburgerExtraCloud";
        if (stationMeal || mealPeer || model.ID is "CMU3DPrisonTable" or "CMU3DAlmayerTable" or "CMU3DFancyWoodTable" or
                "CMU3DPoorWoodTable" or "CMU3DRequisitionDesk" or
                "CMU3DSteelTable" or "CMU3DArchTable" or
                "CMU3DSoroPrisonTable" or "CMU3DStorageRack" or
                "CMU3DMapPlateFoodPlateSmall" or "CMU3DMapPlateFoodPlateSmallPlastic" or
                "CMU3DMapRMCTrayEmpty" or "CMU3DMapDinerFoodPizzaPineapple" or
                "CMU3DDecorFloorTrashbags2" or "CMU3DDecorFloorTrashbags6")
            _stationMeals.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                stationMeal || mealPeer, stationMeal, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DMapCondimentSalt" or "CMU3DMapCondimentPepper" or "CMU3DHybrisaWall" or "CMU3DRMCBarrelYellow" or
                "CMU3DMapStationDrinkDrinkColaCan" or "CMU3DWeyaWaterBottle" or
                "CMU3DCoffeeGrounds" or "CMU3DTakeawayCoffee")
            _stationMealEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var stationDrink = model.ID.StartsWith("CMU3DMapStationDrink", StringComparison.Ordinal);
        if (stationDrink || model.ID is "CMU3DConveyorBelt" or "CMU3DFancyWoodTable" or
                "CMU3DPoorWoodTable" or "CMU3DPrisonTable" or
                "CMU3DRequisitionDesk" or "CMU3DSteelTable" or
                "CMU3DBlackDesk" or "CMU3DMapCMTableWooden" or
                "CMU3DMapDinerFoodPizzaPineapple" or "CMU3DMapRMCBoxPizza" or
                "CMU3DMapRMCMarinePreparedMealRCMFish" or "CMU3DMapRMCMarinePreparedMealRCMKatsu" or
                "CMU3DMapRMCMarinePreparedMealRCMTikka" or "CMU3DRMCSpaceCash200" or
                "CMU3DCigarPrintedSmallCloud" or "CMU3DFieldRMCCeremonialSwordCloud" or
                "CMU3DFishingRodNaturalFinalCloud" or "CMU3DMapPrintedBookBartendersManual" or
                "CMU3DStunBatonCloud")
            _stationDrinks.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                stationDrink, stationDrink, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DCigarPrintedSmallCloud" or "CMU3DStunBatonCloud" or
                "CMU3DHybrisaOfficeStructuralWall" or "CMU3DHybrisaSpacePortReinforcedStructuralWall" or
                "CMU3DMapCMCrowbarRed" or "CMU3DMapDrinkStockRMCDrinkAlcoholPurpleWine" or
                "CMU3DHybrisaWall" or "CMU3DPrisonHullWall" or
                "CMU3DCounterSodaDispenser" or "CMU3DCounterBoozeDispenser" or
                "CMU3DRMCDrinkGlass" or "CMU3DMapDrinkMugBlack" or
                "CMU3DMapDrinkStockRMCDrinkAlcoholRum")
            _stationDrinkEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var drink = model.ID.StartsWith("CMU3DMapDrinkStock", StringComparison.Ordinal);
        if (drink || model.ID is "CMU3DPrisonCarpet" or "CMU3DBlackDesk" or
                "CMU3DMapEmptyPackCMBloodPack" or "CMU3DFancyWoodTable" or
                "CMU3DPoorWoodTable" or "CMU3DSteelTable" or
                "CMU3DPrisonTable" or "CMU3DStorageRack" or
                "CMU3DRequisitionDesk" or "CMU3DShopCabinetAU14ShopkeeperVendor" or
                "CMU3DRMCEntityDesertWaterShallow" or "CMU3DPlatformKutjevoSM" or
                "CMU3DInheritedStructureCMCatwalkShivaCloud" or "CMU3DMaterialLeisureWood50Cloud" or
                "CMU3DRMCFoodSnackCheeseburgerPackagedExtraCloud")
            _drinkStock.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                drink, drink, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DHybrisaWall" or "CMU3DHybrisaRibbedWall" or
                "CMU3DMetalStructuralWall" or "CMU3DMetalAlmayerStructuralWall" or
                "CMU3DRMCDrinkAlcoholWhiskeyDrinksExtraCloud")
            _drinkEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var eyewear = model.ID.StartsWith("CMU3DMapEyewear", StringComparison.Ordinal);
        var eyewearPeer = model.ID is "CMU3DMapGaugeCMMiniTank" or "CMU3DMapEverydayRMCAshtrayBronze" or
            "CMU3DHandCMScrewdriverCloud" or "CMU3DUtilityRMCGeigerCounterCloud" or "CMU3DRMCBoxSyringe" or
            "CMU3DMapSmallCaseCMPillCanister" or "CMU3DStunBatonCloud" or "CMU3DBedsheetBrown";
        if (eyewear || eyewearPeer || model.ID is "CMU3DFancyWoodTable" or "CMU3DFilingCabinetChestCloud" or
            "CMU3DSoroStorageRack" or "CMU3DMapStationBed" or "CMU3DBed" or "CMU3DPaperBin" or
            "CMU3DRMCRecharger" or "CMU3DSteelTable")
            _eyewearItems.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                eyewear || eyewearPeer, eyewear, ModelId: model.ID, PantryContact: true));
        if (model.ID == "CMU3DOfficeChairDark")
            _eyewearChairs.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        if (model.ID == "CMU3DHybrisaRibbedWall")
            _eyewearWalls.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var surgery = model.ID.StartsWith("CMU3DMapSurgeryTool", StringComparison.Ordinal);
        var loose = instrument || model.ID is "CMU3DCMHemostatMedicalSmallCloud" or "CMU3DCMSurgicalDrillMedicalSmallCloud" or
            "CMU3DMapRadiationAidCase" or "CMU3DOpenBlackLaptop";
        if (surgery || loose || model.ID is "CMU3DStorageRack" or "CMU3DSteelTable" or "CMU3DRMCRecharger")
            _surgeryTools.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                surgery || loose, surgery, ModelId: model.ID, PantryContact: true));
        var medicBelt = model.ID.StartsWith("CMU3DMapMedicCarry", StringComparison.Ordinal) ||
                        model.ID.StartsWith("CMU3DMapFieldBelt", StringComparison.Ordinal);
        var fieldPeer = model.ID is "CMU3DMapPlankSingles" or "CMU3DUtilityRMCBinocularsCivCloud" or "CMU3DMapFieldBinoculars";
        if (medicBelt || fieldPeer || model.ID is "CMU3DPrisonCarpet" or "CMU3DPrisonTable" or "CMU3DBrownStorageRack" or "CMU3DStorageRack" or "CMU3DSoroStorageRack" or "CMU3DSteelTable" or
            "CMU3DCMPillCanisterBicaridine" or "CMU3DCMRollerBedSpawnFolded" or "CMU3DHandRMCRadioHandheldColonyOffCloud" or
            "CMU3DMapDressingCMGauze10" or "CMU3DMapFirstAidCase" or "CMU3DMapHF2HandScanner" or
            "CMU3DRequisitionDesk")
            _beltItems.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                medicBelt || fieldPeer, medicBelt, ModelId: model.ID, PantryContact: true));
        if (Math.Abs(yaw) < .0001f && model.ID is ("CMU3DMapRMCSeatWhite" or "CMU3DShipHullRMCERTShuttleWallStandard16" or
            "CMU3DShipHullRMCWeyaWallStandard19" or "CMU3DReinforcedStructuralWall" or "CMU3DHybrisaMedicalWall"))
            _beltEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var mediaItem = model.ID.StartsWith("CMU3DMapPrintedBook", StringComparison.Ordinal) ||
                        model.ID.StartsWith("CMU3DMapMusic", StringComparison.Ordinal);
        if (mediaItem || model.ID is "CMU3DMapStationRack" or "CMU3DFolderManila" or "CMU3DFolderYellow" or
            "CMU3DFusionFuelCell" or "CMU3DLooseHatchet" or "CMU3DMapCondimentPepper" or
            "CMU3DMapCondimentSalt" or "CMU3DMapPocketRMCCigarettePackWeYaGold" or "CMU3DOpenBlackLaptop" or
            "CMU3DPaperSheet" or "CMU3DPortableDefibrillator" or "CMU3DRMCBoxDonut" or
            "CMU3DFieldRMCBaseballBatMetalCloud" or "CMU3DCMPenClickyInheritedMiscCloud" or "CMU3DDeskLamp" or
            "CMU3DFuelTank" or "CMU3DPaperBin" or "CMU3DPersonalDesktop" or
            "CMU3DRotaryPhone" or
            "CMU3DStorageRack" or "CMU3DSteelTable" or "CMU3DPrisonTable" or
            "CMU3DFancyWoodTable" or "CMU3DToilet" or "CMU3DPen" or "CMU3DMapUniversalRecorder" ||
            model.ID.StartsWith("CMU3DWorld", StringComparison.Ordinal) && model.Placement == "surface")
            _mediaItems.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                mediaItem, mediaItem, ModelId: model.ID, PantryContact: true));
        if (model.ID is "CMU3DBankerLamp" or "CMU3DBlueSignalCRTTVNorth" or
            "CMU3DSolarisReinforcedStructuralWall" or "CMU3DStrataWall")
            _mediaEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var dinerItem = model.ID.StartsWith("CMU3DMapDinerFood", StringComparison.Ordinal);
        if (dinerItem || model.ID is "CMU3DStorageRack" or "CMU3DSteelTable" or "CMU3DFoodPizzaBoxCloud" or
            "CMU3DMapRMCBoxPizza" or "CMU3DRequisitionDesk" or "CMU3DBed" or "CMU3DRMCAshtrayPrintedSmallCloud")
            _dinerItems.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                dinerItem, dinerItem, ModelId: model.ID, PantryContact: true));
        if (model.ID == "CMU3DDeskLamp")
            _dinerLamps.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID));
        var sack = model.ID.StartsWith("CMU3DMapSack", StringComparison.Ordinal);
        var sackPeer = model.ID is "CMU3DHandRMCShovelCloud" or
            "CMU3DMapSheetCardboard" or
            "CMU3DMaterialLeisureSandbagsFull5Cloud";
        if (sack || sackPeer || model.ID is "CMU3DStorageRack" or
            "CMU3DBarrelBlue" or
            "CMU3DWarningCone")
            _sacks.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                sack || sackPeer, sack, ModelId: model.ID, PantryContact: true));
        var keepsake = model.ID.StartsWith("CMU3DMapKeepsake", StringComparison.Ordinal) ||
            model.ID is "CMU3DRMCSpaceCash50" or
            "CMU3DRMCSpaceCash100" or
            "CMU3DRMCSpaceCash200" or
            "CMU3DRMCSpaceCash500";
        var keepsakePeer = model.ID is "CMU3DHandCMStampDeniedCloud" or
            "CMU3DHandCMStampApprovedCloud" or
            "CMU3DCMPenClickyInheritedMiscCloud" or
            "CMU3DBedsheetYellow" or
            "CMU3DRMCSpaceCash20" or
            "CMU3DRMCCigarCasePrintedSmallCloud";
        if (keepsake || keepsakePeer || model.ID is "CMU3DBed" or
            "CMU3DFancyWoodTable" or
            "CMU3DPoorWoodTable" or
            "CMU3DConveyorBelt" or
            "CMU3DMapColonyFax" or
            "CMU3DCMFloorShallowWaterEntity" or
            "CMU3DPrintedRMCCarpetGreyBlue8" or
            "CMU3DPrintedRMCCarpetGreyBlue5" or
            "CMU3DPrintedRMCCarpetBeige1" or
            "CMU3DOldGreenCRTTerminal" or
            "CMU3DStandingASRSTerminal" or
            "CMU3DStool" or
            "CMU3DPaperBin" or
            "CMU3DPhotocopier")
            _keepsakes.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                keepsake || keepsakePeer, keepsake, ModelId: model.ID, PantryContact: true));
        var vial = model.ID == "CMU3DMapOpenVial";
        var vialPeer = model.ID is "CMU3DRMCVialBoxFullMedicalSmallCloud" or
            "CMU3DReduxRMCVialBoxRMCVialBoxFullMedicalSmallCloud" or "CMU3DRMCBoxPillCanister" or
            "CMU3DPen" or "CMU3DCMBeakerMedicalSmallCloud";
        if (vial || vialPeer || model.ID == "CMU3DRMCRecharger")
            _openVials.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                vial || vialPeer, vial, ModelId: model.ID, PantryContact: true));
        var everyday = model.ID.StartsWith("CMU3DMapEveryday", StringComparison.Ordinal);
        var propPeer = model.ID.StartsWith("CMU3DField", StringComparison.Ordinal) || model.ID is "CMU3DCigarSpentPrintedSmallCloud" or
            "CMU3DMapUniversalRecorder" or
            "CMU3DCMBeakerLargeMedicalSmallCloud" or
            "CMU3DCMBeakerMedicalSmallCloud" or
            "CMU3DMapStockCartonCardboard" or
            "CMU3DPaperBin" or
            "CMU3DMapStockCartonBeaker" or
            "CMU3DRMCVialBoxFullMedicalSmallCloud" or
            "CMU3DLooseWrench";
        if (everyday || propPeer || model.ID is "CMU3DFancyWoodTable" or
            "CMU3DStorageRack" or
            "CMU3DPhotocopier" or
            "CMU3DRMCRecharger" or
            "CMU3DCMFloorShallowWaterEntity" or
            "CMU3DColonyPlatformRMCPlatformHybrisaStone" or
            "CMU3DMapStationRack" or
            "CMU3DStrappedCargoCase" or
            "CMU3DPhotocopierPro" or
            "CMU3DPersonalDesktop" or
            "CMU3DMapCMTableWooden" or
            "CMU3DInheritedStructureCMCatwalkShivaCloud" or
            "CMU3DRMCEntityDesertWaterShallow" or
            "CMU3DFaxMachine" or
            "CMU3DPoorWoodTable" or
            "CMU3DDeskLamp" or
            "CMU3DSteelTable")
            _everydayProps.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                everyday || propPeer, everyday, ModelId: model.ID, PantryContact: true));
        var galley = model.ID.StartsWith("CMU3DMapGalley", StringComparison.Ordinal);
        if (galley || model.ID.StartsWith("CMU3DHunterDeck", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DPlanetCMUHunterShip", StringComparison.Ordinal) ||
            hunterItem || model.ID == "CMU3DHunterStorageRack")
            _galley.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                galley, galley, ModelId: model.ID, PantryContact: true));
        var gift = model.ID == "CMU3DMapWrappedPresent";
        if (gift || model.ID is "CMU3DRMCCigarCasePrintedSmallCloud" or "CMU3DRMCSpaceCash1000" or
            "CMU3DRMCCigarettePackExecutiveSelectPrintedSmallCloud")
            _giftContacts.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                true, gift, ModelId: model.ID));
        if (hasGamingDice)
        {
            var die = model.ID is "CMU3DMapd4Dice" or "CMU3DMapd6Dice" or "CMU3DMapd8Dice" or
                "CMU3DMapd10Dice" or "CMU3DMapd12Dice" or "CMU3DMapd20Dice" or "CMU3DMapDiceBag" or "CMU3DMapCheckerBoard";
            if (die || model.ID is "CMU3DInheritedStructureCMTableWoodenGamblingCloud" or
                "CMU3DFancyWoodTable" or "CMU3DPoorWoodTable" or "CMU3DRequisitionDesk" or
                "CMU3DSteelTable" or "CMU3DAlmayerTable")
                _gamingDice.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    die, die, ModelId: model.ID, ReliefContact: true));
        }
        if (hasMedicalBag)
        {
            var bag = model.ID is "CMU3DMapBodyBag" or "CMU3DMapBodyBagFolded" or "CMU3DMapBodyBagOpen" or
                "CMU3DMapThermalTarpFolded";
            if (bag || model.ID is "CMU3DSteelTable" or "CMU3DBedroll" or "CMU3DInheritedStructureCMCatwalkShivaCloud")
                _medicalBags.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    bag, bag, ModelId: model.ID, ReliefContact: true));
        }
        if (hasPocketPacks)
        {
            var spent = model.ID is "CMU3DMapEndRMCCigaretteSpent" or "CMU3DMapEndCMTarbackCigarSpent";
            if (spent || model.ID is "CMU3DMapPlankSingles" or "CMU3DRMCAshtrayPrintedSmallCloud" or
                "CMU3DInheritedStructureRMCCatwalkHybrisaCloud" or "CMU3DHybrisaLatticeCatwalk")
                _spentEnds.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    spent, spent, ModelId: model.ID, ReliefContact: true));
            var pack = model.ID.StartsWith("CMU3DMapPocket", StringComparison.Ordinal);
            var peer = model.ID is "CMU3DMapRMCZippoGold" or "CMU3DMapRMCZippo" or "CMU3DMapRMCLighter" or
                "CMU3DPen" or "CMU3DCMPenClickyInheritedMiscCloud" or "CMU3DCMPenFountainInheritedMiscCloud" or
                "CMU3DMapDrinkMug" or "CMU3DPlanetFoodPoppy" or "CMU3DRMCCigarCasePrintedSmallCloud" or
                "CMU3DFolderManila" or "CMU3DHandRMCZippoExecCloud" or "CMU3DRMCAshtrayPrintedSmallCloud" or
                "CMU3DRMCCigarettePackExecutiveSelectPrintedSmallCloud";
            if (pack || peer || model.ID is "CMU3DFancyWoodTable" or "CMU3DSteelTable" or "CMU3DPrisonTable" or
                "CMU3DPoorWoodTable" or "CMU3DMapStationRack" or "CMU3DRequisitionDesk" or
                "CMU3DStrappedCargoCase" or "CMU3DBedsheetBrown")
                _pocketPacks.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    pack || peer, pack, CurvedParts: peer, ModelId: model.ID, ReliefContact: true));
        }
        var bouquet = model.ID is "CMU3DPlanetBouquetLily" or "CMU3DPlanetBouquetPoppy";
        if (bouquet || BurialGrave(model.ID))
            _bouquets.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                bouquet, bouquet, ModelId: model.ID));
        if (hasLighter)
        {
            var lighter = model.ID is "CMU3DMapRMCLighter" or "CMU3DMapRMCZippo" or "CMU3DMapRMCZippoGold";
            if (lighter || model.ID is "CMU3DSteelTable" or "CMU3DFancyWoodTable" or "CMU3DPoorWoodTable" or
                "CMU3DRequisitionDesk" or "CMU3DMapCMChairAlt" or "CMU3DPrisonCarpet" or "CMU3DPlanetWoodenGrave" or
                "CMU3DRMCCigarCasePrintedSmallCloud" or "CMU3DRMCCigarettePackExecutiveSelectPrintedSmallCloud" or
                "CMU3DBareClipboard" or "CMU3DBedsheetBrown" or "CMU3DMapRMCWeldingGoggles")
                _lighters.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    lighter, lighter, ModelId: model.ID));
        }
        if (hasCandle)
        {
            var candle = model.ID is "CMU3DMapCandleInfinite" or "CMU3DMapCandleBlackInfinite" or
                "CMU3DMapCandleBlueInfinite" or "CMU3DMapCandleBlueSmallInfinite" or "CMU3DMapRMCCandle" or "CMU3DMapRMCCandle4";
            if (candle || model.ID is "CMU3DFancyWoodTable" or "CMU3DPoorWoodTable" or "CMU3DSlattedWoodenBench" or
                "CMU3DColonyRMCStairsKutjevoCorner" or "CMU3DColonyRMCStairsKutjevoWest" or
                "CMU3DFlightStairsEast" or "CMU3DPlatformKutjevoSM")
                _candles.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    candle, candle, ModelId: model.ID, CandleContact: true));
        }
        if (hasMealTray)
        {
            var snack = model.ID is "CMU3DMapOpenedRMCFoodSnackHotdog" or "CMU3DMapOpenedRMCFoodSnackBurrito";
            var deskItem = model.ID is "CMU3DPaperSheet" or "CMU3DPen";
            if (snack || deskItem || model.ID is "CMU3DMapRMCSpaceHeater" or "CMU3DMicrowave" or
                "CMU3DSteelTable" or "CMU3DPrisonTable")
                _openSnacks.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    snack || deskItem, snack, CurvedParts: deskItem, ModelId: model.ID, ReliefContact: true));
            var meal = model.ID == "CMU3DMapRMCTrayEmpty" ||
                model.ID.StartsWith("CMU3DMapCMMarinePreparedMeal", StringComparison.Ordinal) ||
                model.ID.StartsWith("CMU3DMapRMCMarinePreparedMeal", StringComparison.Ordinal);
            var peer = model.ID is "CMU3DBeerLiteCan" or "CMU3DFoodBurgerBigCloud" or "CMU3DLoosePlasticKnife" or
                "CMU3DMapRMCFoodSnackBurritoPackaged" or "CMU3DMapSequoiaBeerCan" or
                "CMU3DRMCFoodSnackCheeseburgerExtraCloud" or "CMU3DRMCForkPlastic";
            if (meal || peer || model.ID is "CMU3DFancyWoodTable" or "CMU3DPoorWoodTable" or "CMU3DPrisonCatwalk" or
                "CMU3DPrisonTable" or "CMU3DSteelTable" or "CMU3DRequisitionDesk")
                _mealTrays.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    meal || peer, meal, CurvedParts: peer, ModelId: model.ID, ReliefContact: true));
        }
        if (hasStockCarton)
        {
            var carton = model.ID is "CMU3DMapStockCartonCardboard" or "CMU3DMapStockCartonPockets" or
                // CMU14 - use the same support and contact rules for field rations.
                "CMU3DMapRationRMCMREWeYa" or "CMU3DMapRationRMCMREWeYaPMC" or
                "CMU3DMapRationCMUMREFSR" or "CMU3DMapRationAU14MREUPP" or
                "CMU3DMapStockCartonBeaker" or "CMU3DMapStockCartonExoticCube";
            var peer = model.ID is "CMU3DBareClipboard" or "CMU3DCoffeeGrounds" or "CMU3DMapHF2HandScanner" or
                "CMU3DMapLooseTelephone" or "CMU3DMapToxinAidCase" or "CMU3DMapUniversalRecorder" or "CMU3DPaperBin" or
                "CMU3DPen" or "CMU3DRMCBoxLatexGloves" or "CMU3DRMCBoxPillCanister" or "CMU3DRMCBoxSyringe";
            // CMU14 - a dropped field satchel can support the meal packets above it.
            if (carton || peer || model.ID is "CMU3DStorageRack" or
                "CMU3DMapCarryBagRMCSatchelPMC" or "CMU3DConveyorBelt" or
                "CMU3DFancyWoodTable" or "CMU3DPrisonTable" or "CMU3DSoroPrisonTable")
                _stockCartons.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    carton || peer, carton, CurvedParts: peer, ModelId: model.ID, PantryContact: true));
        }
        if (hasPantryPackage)
        {
            var package = model.ID is "CMU3DMapPantryMayo" or "CMU3DMapPantryOliveOil" or
                "CMU3DMapPantryRice" or "CMU3DMapPantryCornmeal";
            if (package || model.ID == "CMU3DStorageRack")
                _pantryPackages.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    package, package, ModelId: model.ID, PantryContact: true));
        }
        if (hasBakingFood)
        {
            var food = model.ID is "CMU3DMapFoodDough" or "CMU3DMapFoodDoughSlice" or
                "CMU3DMapFoodCheese" or "CMU3DMapFoodCheeseSlice";
            var peer = model.ID is "CMU3DFoodContainerEggExtraCloud" or "CMU3DMapSheetCardboard";
            if (food || peer || model.ID is "CMU3DStorageRack" or "CMU3DRequisitionDesk" or "CMU3DSteelTable")
                _bakingFoods.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    food || peer, food, CurvedParts: peer, ModelId: model.ID, ReliefContact: true));
        }
        if (hasHandScanner)
        {
            var device = HandScanner(model.ID);
            var peer = model.ID is "CMU3DEmptyLightReplacerCloud" or
                "CMU3DMapFirstAidCase" or "CMU3DMapToxinAidCase" or "CMU3DCMAdvFirstAidKitMedicalSmallCloud"
                or "CMU3DBareClipboard" or "CMU3DPaperBin" or "CMU3DPen" or "CMU3DMapUniversalRecorder"
                or "CMU3DRotaryPhone" or "CMU3DRMCBoxDonut" or "CMU3DPaperSheet" or "CMU3DCMPenFountainInheritedMiscCloud";
            if (device || peer || model.ID is "CMU3DSoroStorageRack" or "CMU3DStorageRack" or "CMU3DSteelTable"
                or "CMU3DInheritedStructureCMCatwalkShivaCloud" or "CMU3DHybrisaLatticeCatwalk" or "CMU3DPoorWoodTable")
                _handScanners.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    device || peer, device, CurvedParts: peer, ModelId: model.ID, ReliefContact: true));
        }
        if (hasSpecialistKit && (SpecialistCase(model.ID) || model.ID is "CMU3DMapFirstAidCase" or
            "CMU3DCMAdvFirstAidKitMedicalSmallCloud" or "CMU3DCMFirstAidO2KitMedicalSmallCloud" or
            "CMU3DPortableDefibrillator" or "CMU3DRMCBoxSterileMask" or "CMU3DRMCBoxFlashlights" or
            "CMU3DCMBeakerLargeMedicalSmallCloud" or "CMU3DClothingHeadHatWeldingWorldCloud" or "CMU3DMapCableCoilLV"))
            _medicalKits.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                true, SpecialistCase(model.ID), CurvedParts: true, ModelId: model.ID, ReliefContact: true));
        if (hasSpecialistKit && model.ID is ("CMU3DMapStationRack" or "CMU3DStorageRack" or
            "CMU3DCMReinforcedTable" or "CMU3DSteelTable" or "CMU3DPrisonTable"))
            _medicalKits.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                false, false, ModelId: model.ID, ReliefContact: true));
        if (hasSupplyCase)
        {
            var caseBody = model.ID == "CMU3DStrappedCargoCase";
            var peer = model.ID is "CMU3DFieldCMEntrenchingToolCloud" or "CMU3DLooseHardhatBlue" ||
                       model.ID == "CMU3DLargeWoodCrate" && _sprites.TryGetLayer((uid,sprite),1,out var lid,false) &&
                       lid.Visible && lid.State.Name == "closed";
            if (caseBody || peer || model.ID == "CMU3DMetalCatwalk")
                _strappedCases.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, caseBody || peer,
                    caseBody, CurvedParts: peer, ModelId: model.ID, StrappedContact: true));
        }
        var beer = model.ID == "CMU3DMapSequoiaBeerCan";
        if (hasSequoia && (beer || model.ID is "CMU3DHandLantern" or "CMU3DChair" or "CMU3DSteelTable"))
            _sequoiaCans.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                beer || model.ID == "CMU3DHandLantern", beer, ModelId: model.ID));
        var cap = IsCorporateCap(model.ID);
        var desertHat = model.ID.StartsWith("CMU3DMapAU14Desert", StringComparison.Ordinal);
        var mask = model.ID == "CMU3DMapMarineGasMask";
        var maskPeer = model.ID is "CMU3DMapRMCHazardVest" or "CMU3DCMBeakerMedicalSmallCloud" or "CMU3DHandCMWirecutterCloud";
        if (hasMarineMask && (mask || maskPeer || model.ID is "CMU3DStorageRack" or "CMU3DSteelTable"))
            _marineMasks.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                mask || maskPeer, mask, CurvedParts: maskPeer, ModelId: model.ID, MaskContact: true));
        if (hasDesertHat && (desertHat || model.ID == "CMU3DPoorWoodTable"))
            _desertHats.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                desertHat, desertHat, ModelId: model.ID));
        var pickaxe = hasCorporateCap && model.ID == "CMU3DMiningPickaxe";
        var capFurniture = hasCorporateCap && model.ID is ("CMU3DFancyWoodTable" or "CMU3DAlmayerTable" or
            "CMU3DFoldingChair" or "CMU3DOldGreenCRTTerminal");
        if ((hasCorporateCap || hasRamen) && (cap || ramen || pickaxe || capFurniture ||
            model.ID is "CMU3DStorageRack" or "CMU3DSteelTable" or "CMU3DWoodCouchEnd"))
            _ramenCups.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                ramen || cap || pickaxe, ramen || cap, SeatOnly: model.ID is "CMU3DWoodCouchEnd" or "CMU3DFoldingChair",
                ModelId: model.ID));
        if (hasRawFood)
        {
            var cut = model.ID.StartsWith("CMU3DMapRawFood", StringComparison.Ordinal);
            var knife = model.ID == "CMU3DLooseKitchenKnife";
            if (cut || knife || model.ID is "CMU3DRequisitionDesk" or "CMU3DPoorWoodTable" or "CMU3DFancyWoodTable")
                _rawCuts.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, cut || knife, cut,
                    ModelId: model.ID));
        }
        if (IsShardFloor(model.ID))
            _shardFloors[uid] = (Transform(uid).ParentUid, sprite.DrawDepth);
        var shard = IsLooseShard(model.ID);
        if (hasLooseRods || shard)
        {
            var rod = IsLooseRod(model.ID);
            var rodTool = model.ID is "CMU3DHandCMWelderCloud" or "CMU3DHandCMWirecutterCloud" or "CMU3DMapSheetCardboard" or "CMU3DCMSheetMetal10" or "CMU3DMapMetal30" or "CMU3DMapCableCoilLV"
                or "CMU3DHandRMCShovelCloud" or "CMU3DMiningPickaxe" or "CMU3DLooseHardhatYellow";
            if (rod || shard || rodTool || model.ID is "CMU3DSteelTable" or "CMU3DAlmayerTable" or "CMU3DPrisonCatwalk"
                or "CMU3DHybrisaLatticeCatwalk" or "CMU3DMetalCatwalk" or "CMU3DGrayStairs" or "CMU3DStorageRack"
                or "CMU3DConveyorBelt" or "CMU3DPlatformHybrisaRock" or "CMU3DReduxRMCPlatformHybrisaRockCornerSmall"
                or "CMU3DPlanetRMCSoilNet")
                _rodContacts.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    rod || shard || rodTool, rod || shard, ModelId: model.ID, RodContact: true));
        }
        if (hasStasisBag)
        {
            var folded = model.ID == "CMU3DInteriorCMStasisBagFolded";
            if (folded || model.ID is "CMU3DFaxMachine" or "CMU3DRMCBoxSyringe" or "CMU3DPaperBin" or
                "CMU3DSurgicalTray" or "CMU3DSteelTable" or "CMU3DCMReinforcedTable")
                _foldedStasisContacts.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    folded, folded, ModelId: model.ID));
            var deployed = model.ID == "CMU3DInteriorCMStasisBag";
            if (deployed || model.ID is "CMU3DHospitalRollerBed" or "CMU3DInteriorCMRollerBedAlternate")
                _deployedStasisContacts.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite,
                    deployed, deployed, ModelId: model.ID));
        }
        if (model.ID == "CMU3DHandRMCRadioHandheldColonyOffCloud")
            _placedRadios.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, true, true, ModelId: model.ID));
        if (hasRadio && model.ID is ("CMU3DSteelTable" or "CMU3DStorageRack" or "CMU3DBrownStorageRack" or
            "CMU3DFancyWoodTable" or "CMU3DPoorWoodTable" or "CMU3DRequisitionDesk" or "CMU3DPrisonCatwalk"))
            _radioSupports.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, false, false, ModelId: model.ID));
        if (hasRadio && model.ID == "CMU3DEmergencyToolbox")
            _radioSupports.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, true, true, ModelId: model.ID));
        if (model.ID is "CMU3DDecorFloorTrashbags1" or "CMU3DDecorFloorTrashbags2" or
            "CMU3DDecorFloorTrashbags3" or "CMU3DDecorFloorTrashbags4" or
            "CMU3DDecorFloorTrashbags5" or "CMU3DDecorFloorTrashbags6")
        {
            _refuseHeaps.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid,
                sprite, false, false, CurvedParts: true, ModelId: model.ID));
            return;
        }
        var mortuaryItem = model.ID.StartsWith("CMU3DHunterMortuaryDisplay", StringComparison.Ordinal);
        if (mortuaryItem || model.ID is "CMU3DHunterMortuaryCaseNorth" or "CMU3DHunterMortuaryCaseSouth")
            _mortuaryDisplays.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid,
                sprite, mortuaryItem, mortuaryItem, ModelId: model.ID));
        var sampleTray = model.ID is "CMU3DPlanetKitchenTray" or "CMU3DPlanetWeedExtract" or "CMU3DPlanetSampleJar";
        var sampleItem = sampleTray || model.ID is "CMU3DRMCKitchenKnifeButcherInheritedMiscCloud"
            or "CMU3DMapCounterRMCFoodDonut" or "CMU3DRMCCoffeeCupFilledDrinksExtraCloud"
            or "CMU3DMaterialLeisureRollingPinCloud" or "CMU3DMapMedKitCMScalpelPICT";
        if (sampleItem || model.ID is "CMU3DPrisonTable" or "CMU3DSoroPrisonTable" or "CMU3DAlmayerTable")
            _sampleTrays.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid,
                sprite, sampleItem, sampleTray, ModelId: model.ID));
        if (model.ID.StartsWith("CMU3DPlanetPyrotriniumTray", StringComparison.Ordinal))
            _oreTrays.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid,
                sprite, true, true, ModelId: model.ID));
        var goldItem = model.ID is "CMU3DPlanetGoldOre1" or "CMU3DPlanetIngotGold" or
            "CMU3DPlanetIngotGold1" or "CMU3DPlanetTreasureCoinGold";
        if (goldItem || model.ID == "CMU3DStorageRack")
            _goldDisplayContents.Add(new(new(uid,position,yaw,parts),Transform(uid).ParentUid,
                sprite,goldItem,goldItem,ModelId:model.ID));
        if (hunterItem || model.ID == "CMU3DHunterStorageRack")
            _hunterShelfContents.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid,
                sprite, hunterItem, hunterItem, ModelId: model.ID));
        if (model.ID is "CMU3DMapGasPort" or "CMU3DMapGasMiner" or "CMU3DReduxCMUCanisterOxygen" ||
            model.ID.StartsWith("CMU3DMapPressureVessel", StringComparison.Ordinal))
            _portContacts.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, false, false,
                ModelId: model.ID));
        if (model.ID is "CMU3DMapPeelTrashBananaPeel" or "CMU3DBookcase" or
            "CMU3DMapInflatableDuck" or "CMU3DHybrisaRibbedWall" or "CMU3DFullTrashBag" or
            "CMU3DColonyPlatformRMCPlatformKutjevo" or "CMU3DRMCEntityDesertWaterShallow" or
            "CMU3DRMCEntityDesertWaterDeep" or "CMU3DCMFloorShallowWaterEntity")
            _floatContacts.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, false, false,
                ModelId: model.ID));
        if (model.ID is "CMU3DMapDeputyIDRiotOfficer" or "CMU3DBlackDesk")
        {
            var badge = model.ID == "CMU3DMapDeputyIDRiotOfficer";
            _badgeSites.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, badge, badge,
                ModelId: model.ID));
        }
        if (model.ID is "CMU3DMapBundledTentBig" or "CMU3DMapBundledTentStandard" or
            "CMU3DMapBundledTentExtended" or "CMU3DMapBundledTentStandardMedical")
            _tentRolls.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, false, false,
                ModelId: model.ID));
        // CMU14 - shells, shotguns and magazines can share an exact rack position.
        // CMU14 prior: if (model.ID.StartsWith("CMU3DMapMagazine", StringComparison.Ordinal))
        if (model.ID.StartsWith("CMU3DMapMagazine", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DMapModular", StringComparison.Ordinal) ||
            model.ID is "CMU3DMapShotgunHG3712" or "CMU3DRMCBoxShotgunBuckshot" or
                "CMU3DRMCBoxShotgunBeanbag" or "CMU3DRMCBoxShotgunSlugs")
            _looseMagazines.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, false, false,
                ModelId: model.ID));
        if (model.ID == "CMU3DMapBosenScrap")
            _scrapPlates.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, false, false,
                ModelId: model.ID));
        if (model.ID.StartsWith("CMU3DMapTornScarf", StringComparison.Ordinal))
            _tornScarves.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, false, false,
                ModelId: model.ID));
        else if (model.ID is "CMU3DStorageRack" or "CMU3DBrownStorageRack" or "CMU3DPoorWoodTable" or
                 "CMU3DMapCandleInfinite" or "CMU3DWoodStructuralWall")
            _scarfEdges.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, false, false,
                ModelId: model.ID));
        if (hasPlantBag && model.ID is ("CMU3DMapPlantBag" or "CMU3DHandHydroponicsToolClippersCloud" or
            "CMU3DHandRMCBucketCloud" or "CMU3DLooseHatchet" or "CMU3DLooseMiniHoe" or "CMU3DLooseSpade" or
            "CMU3DFieldHydroponicsToolScytheCloud" or "CMU3DStorageRack"))
            _gardenTools.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, false, false,
                ModelId: model.ID));
        var pen = model.ID is "CMU3DPen" or "CMU3DCMPenClickyInheritedMiscCloud" or "CMU3DCMPenFountainInheritedMiscCloud";
        if (pen || model.ID == "CMU3DPaperBin")
            (pen ? _deskPens : _paperTrays).Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid,
                sprite, pen, pen, ModelId: model.ID));
        if (hasMachineFrame)
        {
            var crt = model.ID.StartsWith("CMU3DBlueSignalCRTTV", StringComparison.Ordinal);
            if (crt || pen || model.ID == "CMU3DPaperBin")
                _crtDeskItems.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, !crt, !crt,
                    ModelId: model.ID));
            var frame = model.ID is "CMU3DMapRMCCrateMini" or "CMU3DMapCMMachineFrameDestroyed" or "CMU3DMapRMCComputerFrameUnfinished" or
                "CMU3DRMCBoxPillCanister" or "CMU3DMapRMCAirScrubberPortable" or "CMU3DRMCBarrelYellow" or "CMU3DMapSmallMedicalCase" ||
                model.ID.StartsWith("CMU3DCameraTerminal", StringComparison.Ordinal) ||
                model.ID.StartsWith("CMU3DMapSteelDrum", StringComparison.Ordinal) || crt;
            if (frame || model.ID is "CMU3DMapAirScrubber" or "CMU3DTimberPallet" or "CMU3DMapHydroResearchLocker" or
                "CMU3DInheritedStructureCMCatwalkShivaCloud" or "CMU3DPrisonCatwalk" or "CMU3DMapHVCable" || IsCrtTable(model.ID))
                _machineFrameContacts.Add(new(new(uid,position,yaw,parts),Transform(uid).ParentUid,sprite,frame,frame,
                    ModelId:model.ID));
        }
        var tabletopProp = model.ID is "CMU3DShipOperationsNorth" or "CMU3DShipOperationsSouth" or
            "CMU3DShipOperationsEast" or "CMU3DShipOperationsWest" or "CMU3DShipMicrowave" or "CMU3DShipCellCharger" or "CMU3DShipRequisitionLaptop" or "CMU3DShipLabScanner" or "CMU3DShipWoodTelevision" or "CMU3DCoffeeMachineCloud" or "CMU3DMapRMCBriefcase" or "CMU3DMapRMCBriefcaseStowAway" or
            "CMU3DMapRMCBoxPizza" or "CMU3DMapRMCBoxPizzaGalaxy" or "CMU3DRotaryPhone" or
            "CMU3DMapFieldBinoculars" or "CMU3DUtilityRMCBinocularsCivCloud" or "CMU3DMapFieldMonocular" or
            "CMU3DMapColonyFax" or "CMU3DRMCCoatSnowSurvivorWorldCloud" or "CMU3DEmptyLightReplacerCloud";
        var cargo = tabletopProp || model.ID is "CMU3DMapPlantBag" or "CMU3DMapRMCBoxLightsMixed" or "CMU3DMapWhiteHardhat" or "CMU3DMapRedHardhat" or "CMU3DMapRMCHazardVest" or
            "CMU3DMapRMCHazardVestBlue" or "CMU3DMapRMCHazardVestBlack" or "CMU3DMapRMCHazardVestYellow" or
            "CMU3DMapRMCHazardVestTMCC" or "CMU3DMapRMCMaskGasSPP" or "CMU3DMapRMCMaskRebreather" or
            "CMU3DMapRMCMaskKutjevoRespirator" or "CMU3DMapRMCOuterClothingExternalWebbingBrown" or
            "CMU3DMapCMBootsBlack" or "CMU3DMapRMCShoesJackboots" or "CMU3DMapRMCShoesSnow";
        var tool = hasDeskEquipment && IsDeskStationery(model.ID) || hasPlantBag && model.ID == "CMU3DPen" || model.ID is "CMU3DLooseHardhatYellow" or "CMU3DJanitorialMop" or "CMU3DHandCMCrowbarCloud" or
            "CMU3DHandCMStampDeniedCloud" or "CMU3DCMPillCanisterBicaridine" ||
            hasLightReplacer && IsLightReplacerCurvedPeer(model.ID);
        var curvedSupport = model.ID is "CMU3DPlanetRMCRockColourable6" or "CMU3DDecorFloorSkeleton";
        var cargoPeer = tool || hasLightReplacer && IsLightReplacerPeer(model.ID) ||
            hasDeskEquipment && model.ID == "CMU3DDigitalDeskClock" ||
            model.ID is "CMU3DMapCMCrowbarRed" or "CMU3DMapSheetCardboard" or "CMU3DSecureCaseSmall" or
            "CMU3DRMCSpaceCash1000";
        var seatOnly = model.ID is "CMU3DFoldingChair" or "CMU3DWoodCouchEnd" or "CMU3DStool";
        float? tableTop = null;
        if (hasTabletopProp && model.ID is ("CMU3DSteelTable" or "CMU3DBlackDesk" or "CMU3DFancyWoodTable" or
            "CMU3DRequisitionDesk" or "CMU3DAlmayerTable" or "CMU3DCMReinforcedTable" or "CMU3DPoorWoodTable" or
            "CMU3DMapStationRack" or "CMU3DInheritedStructureRMCTablePrisonBeigeCloud"))
            tableTop = model.Parts.FirstOrDefault(p => p.Label == model.SupportSurface)?.Max.Z;
        if (cargo || cargoPeer || curvedSupport || seatOnly || tableTop != null || model.ID is "CMU3DStorageRack" or "CMU3DBrownStorageRack" or "CMU3DSoroStorageRack" or "CMU3DPrisonTable")
            _cargoContacts.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid, sprite, cargo || cargoPeer, cargo,
                tool || curvedSupport, seatOnly, tabletopProp, tableTop, model.ID));
        var authored = model.ID is "CMU3DPlanetPyrotriniumSheet" or "CMU3DMapCrateSheetPlasteel" or "CMU3DMapCrateSheetAluminum";
        var sheet = authored || model.ID is "CMU3DCMSheetMetal" or "CMU3DCMSheetMetal10" or "CMU3DCMSheetMetal20"
            or "CMU3DMapMetal30" or "CMU3DCMSheetMetal50" or "CMU3DMaterialLeisureGlass50Cloud";
        if (!sheet && model.ID is not ("CMU3DPrisonTable" or "CMU3DSteelCrate" or "CMU3DStorageRack" or "CMU3DMapStationRack"
            or "CMU3DSteelTable" or "CMU3DMapEngineeringLocker"))
            return;
        if (model.ID == "CMU3DSteelCrate" && TryComp<EntityStorageComponent>(uid, out var storage) && storage.Open)
            return;
        _sheetContacts.Add(new(new(uid, position, yaw, parts), Transform(uid).ParentUid,
            sprite, sheet, authored, ModelId: model.ID));
    }

    private static bool IsDeskStationery(string? model) =>
        model is "CMU3DPen" or "CMU3DCMPenClickyInheritedMiscCloud" or "CMU3DBareClipboard";

    private static bool IsCrtTable(string? model) =>
        model is "CMU3DSteelTable" or "CMU3DPoorWoodTable" or "CMU3DFancyWoodTable" or
            "CMU3DInheritedStructureRMCTablePrisonBeigeCloud";

    private static bool IsLightReplacerCurvedPeer(string? model) =>
        model is "CMU3DFieldRMCBaseballBatMetalCloud" or "CMU3DCMBeakerLargeMedicalSmallCloud" or
            "CMU3DRMCGlassesMedicalHUDGlassesWorldCloud" or "CMU3DCleanerGrenadeCloud";

    private static bool IsLightReplacerPeer(string? model) =>
        IsLightReplacerCurvedPeer(model) || model is "CMU3DRMCBoxFlashlights" or "CMU3DHandLantern" or
            "CMU3DSoapBar" or "CMU3DRMCBoxBodyBag" or "CMU3DUtilityCMJanitorialCartCloud" or
            "CMU3DUtilityCMWetSignCloud" or "CMU3DRMCBoxHandcuffs" or "CMU3DCMRollerBedSpawnFolded" or
            "CMU3DRMCRecharger" or "CMU3DSurgicalTray";

    private static bool IsCorporateCap(string? model) =>
        model is "CMU3DMapDarkCorporateCap" or "CMU3DMapDarkCorporateCapFlipped";

    private static float SheetContactHeight(SheetContact upper, SheetContact lower, float hostHeight, float gap = .002f,
        float itemHeight = 0)
    {
        var (item, host) = (upper.Shape, lower.Shape);
        // Tabletop placement already tested the pivot. A rim under the edge
        // of a table does not lift a dropped mask from the floor.
        if (upper.ModelId == "CMU3DMapOuterwearRMCMaskSWAT" && lower.ModelId == "CMU3DSteelTable")
            return 0f;
        var height = 0f;
        if (IsDeckDisplay(upper.ModelId))
        {
            if (lower.ModelId is "CMU3DMapHunterBoneSkullTrophySkull2SouthOffsetNeg9xNeg3" or
                "CMU3DMapGalleyBaseItemBrokenGlassSouthOffset2x8")
                return 0;
            foreach (var face in host.Parts)
            foreach (var section in item.Parts)
            {
                if (VerticalRangeOverBox(host, face, item, section, excludeTouch: true) is { } contact)
                    height = Math.Max(height, hostHeight + contact.Y - section.Min.Z + gap);
            }
            return height;
        }
        if (IsArmoryItem(upper.ModelId))
        {
            if (lower.ModelId == "CMU3DRiotShield")
                return 0;
            foreach (var face in host.Parts)
            {
                if (lower.ModelId == "CMU3DInheritedLockersGunCabinetCloud" && face.Label != "bottom pan")
                    continue;
                foreach (var section in item.Parts)
                {
                    if (VerticalRangeOverBox(host, face, item, section, excludeTouch: true) is { } contact)
                        height = Math.Max(height, hostHeight + contact.Y - section.Min.Z + gap);
                }
            }
            return height;
        }
        if (upper.ModelId is "CMU3DShipWaterCart" ||
            upper.ModelId?.StartsWith("CMU3DMapVehicle", StringComparison.Ordinal) == true)
        {
            // CMU14 - the loaded truck uses solid tire sections with opaque paint.
            var cargoLoader = upper.ModelId == "CMU3DMapVehicleLoaderTruckBlackFilledF";
            if (lower.ModelId == "CMU3DPrisonCatwalk" && !cargoLoader)
                return 0;
            if (lower.Primary || (lower.ModelId is "CMU3DConveyorBelt" or "CMU3DPlatformStrataThree" or
                    "CMU3DHybrisaPlatformThree" or "CMU3DHybrisaPlatformThreeCornerSmall") &&
                !upper.ModelId.StartsWith("CMU3DMapVehicleMonoSupron", StringComparison.Ordinal))
                return 0;
            foreach (var box in item.Parts)
            {
                if (box.Surface != null && !cargoLoader)
                    continue;
                foreach (var part in host.Parts)
                {
                    if (VerticalRangeOverBox(host, part, item, box, excludeTouch: true) is { } span)
                        height = Math.Max(height, hostHeight + span.Y - box.Min.Z + gap);
                }
            }
            return height;
        }
        if (!upper.ReliefContact && upper.ModelId is ("CMU3DPlanetBouquetLily" or "CMU3DPlanetBouquetPoppy" or
            "CMU3DMapRMCLighter" or "CMU3DMapRMCZippo" or "CMU3DMapRMCZippoGold"))
        {
            foreach (var box in item.Parts)
            {
                if (box.Min.Z != 0 || box.Surface != null)
                    continue;
                foreach (var part in host.Parts)
                {
                    if (part.Label == "Flame" ||
                        lower.ModelId == "CMU3DMapCMChairAlt" && part.Label != "Hinged fabric seat" ||
                        lower.ModelId is ("CMU3DPlanetWoodenGrave" or "CMU3DPlanetStoneGrave") && !part.Label.StartsWith("Burial soil", StringComparison.Ordinal))
                        continue;
                    if (VerticalRangeOverBox(host, part, item, box, excludeTouch: true) is { } range)
                        height = Math.Max(height, hostHeight + range.Y + gap);
                }
            }
            return height;
        }
        if (upper.CandleContact)
        {
            if (lower.Primary)
                return 0;
            foreach (var box in item.Parts)
            {
                if (box.Min.Z != 0)
                    continue;
                foreach (var part in host.Parts)
                {
                    if (lower.ModelId == "CMU3DSlattedWoodenBench" && part.Label != "wooden seat plank")
                        continue;
                    if (VerticalRangeOverBox(host, part, item, box, excludeTouch: true) is { } range)
                        height = Math.Max(height, hostHeight + range.Y + gap);
                }
            }
            return height;
        }
        if (upper.PantryContact)
        {
            if (upper.ModelId == "CMU3DMapVisorsPensAU14HelmetGarbRiotVisor" &&
                lower.ModelId == "CMU3DRiotHelmetCloud" &&
                Vector2.Distance(item.Position, host.Position) < .0001f && Math.Abs(item.Yaw - host.Yaw) < .0001f)
            {
                // The continuous native ellipsoid reaches its peak between mesh rings.
                foreach (var patch in host.Parts)
                {
                    if (patch.Shape != CMU3DPartShape.Ellipsoid || patch.Pitch == 0)
                        continue;
                    var size = patch.Max - patch.Min;
                    var x = size.X * MathF.Sin(patch.PitchRadians);
                    var z = size.Z * MathF.Cos(patch.PitchRadians);
                    var top = (patch.Max.Z + patch.Min.Z + MathF.Sqrt(x*x + z*z)) * .5f;
                    height = Math.Max(height, hostHeight + top + gap);
                }
            }
            if (!upper.Primary && !lower.Primary)
                return 0;
            if (!upper.Primary && (lower.ModelId is "CMU3DMapSheetPhoron" or "CMU3DMapOpenVial" ||
                lower.ModelId == "CMU3DMapAnestheticCMAnestheticTankFilled" ||
                lower.ModelId?.StartsWith("CMU3DMapEngineeringStock", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapCutlery", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapPillStock", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapObjectiveGear", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapSheetGlass", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapVisorsPens", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapHearing", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapPeriodical", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapLetterhead", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapOfficePaper", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapStationFood", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapCarryBag", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapDrinkStock", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapEyewear", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapSurgeryTool", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapSeedPack", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapSundry", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapPlateFoodPlate", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapSack", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapDressing", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapKeepsake", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DRMCSpaceCash", StringComparison.Ordinal) == true ||
                lower.ModelId?.StartsWith("CMU3DMapEveryday", StringComparison.Ordinal) == true))
            {
                foreach (var box in host.Parts)
                foreach (var part in item.Parts)
                {
                    if (VerticalRangeOverBox(item, part, host, box, excludeTouch: true) is { } range)
                        height = Math.Max(height, hostHeight + box.Max.Z - range.X + gap);
                }
                return height;
            }
            // The shifted greenglow's northeast corner (column 31, rows 0..10) is transparent.
            if (lower.ModelId == "CMU3DPlanetCMUHunterShipPlacedObjEffectDecalCleanableDirtGreenglowGreenglowSouthOffset1x11" &&
                upper.ModelId?.StartsWith("CMU3DMapFieldBed", StringComparison.Ordinal) == true &&
                item.Yaw == 0 && host.Yaw == 0 && item.Position.X - host.Position.X >= 1 &&
                item.Position.Y - host.Position.Y >= 1)
                return 0;
            foreach (var box in item.Parts)
            foreach (var part in host.Parts)
            {
                if (lower.SeatOnly && part.Label is not ("seat frame" or "seat inset" or "seat inset sheen"))
                    continue;
                if (VerticalRangeOverBox(host, part, item, box, excludeTouch: true,
                        cable: upper.ModelId == "CMU3DMapRefuseSackTrashBag" ||
                               upper.ModelId?.StartsWith("CMU3DMapHearing", StringComparison.Ordinal) == true ||
                               lower.ModelId == "CMU3DReduxCableApcExtension" &&
                               upper.ModelId?.StartsWith("CMU3DMapFuelCan", StringComparison.Ordinal) == true) is { } range)
                    height = Math.Max(height, hostHeight + range.Y - box.Min.Z + gap);
            }
            return height;
        }
        if (upper.ReliefContact)
        {
            var above = upper.Primary;
            var below = lower.Primary;
            if (!above && !below)
                return 0;
            var (kit, other) = above ? (item, host) : (host, item);
            // Centered webbing spans the pitched shell patches above the cap.
            if (upper.ModelId == "CMU3DMapLockerWearCMWebbingBlack" && lower.ModelId == "CMU3DRiotHelmetCloud" &&
                Vector2.Distance(item.Position, host.Position) < .0001f)
            {
                foreach (var patch in host.Parts)
                {
                    if (patch.Shape != CMU3DPartShape.Ellipsoid || patch.Pitch == 0)
                        continue;
                    var size = patch.Max - patch.Min;
                    var x = size.X * MathF.Sin(patch.PitchRadians);
                    var z = size.Z * MathF.Cos(patch.PitchRadians);
                    var top = (patch.Max.Z + patch.Min.Z + MathF.Sqrt(x*x + z*z)) * .5f;
                    height = Math.Max(height, hostHeight + top + gap);
                }
            }
            foreach (var box in kit.Parts)
            {
                if (box.Label.EndsWith(" finish", StringComparison.Ordinal))
                    continue;
                foreach (var part in other.Parts)
                {
                    if (above && below && part.Label.EndsWith(" finish", StringComparison.Ordinal) ||
                        VerticalRangeOverBox(other, part, kit, box, excludeTouch: true) is not { } range)
                        continue;
                    if (!lower.Sheet && upper.ModelId is not ("CMU3DMapOpenedRMCFoodSnackHotdog" or
                        "CMU3DMapOpenedRMCFoodSnackBurrito" or "CMU3DMapEndRMCCigaretteSpent" or "CMU3DMapEndCMTarbackCigarSpent") &&
                        upper.ModelId?.StartsWith("CMU3DMapPocket", StringComparison.Ordinal) != true &&
                        lower.ModelId != "CMU3DInheritedStructureCMTableWoodenGamblingCloud"  && (!upper.Workwear || lower.ModelId == "CMU3DStorageRack" &&
                        upper.ModelId?.StartsWith("CMU3DMapLockerWear", StringComparison.Ordinal) != true &&
                        upper.ModelId?.StartsWith("CMU3DMapOuterwear", StringComparison.Ordinal) != true) &&
                        hostHeight + range.X >= itemHeight + box.Max.Z + .001f)
                        continue;
                    var contact = above ? range.Y + (below ? .001f : 0f) - box.Min.Z : box.Max.Z + .001f - range.X;
                    height = Math.Max(height, hostHeight + contact + gap);
                }
            }
            return height;
        }
        if (upper.StrappedContact)
        {
            var above = upper.ModelId == "CMU3DStrappedCargoCase";
            var below = lower.ModelId == "CMU3DStrappedCargoCase";
            if (!above && !below || (upper.ModelId == "CMU3DLargeWoodCrate" ||
                lower.ModelId == "CMU3DLargeWoodCrate") && item.Position != host.Position)
                return 0;
            var (crate, other) = above ? (item, host) : (host, item);
            foreach (var box in crate.Parts)
            foreach (var part in other.Parts)
            {
                if (VerticalRangeOverBox(other, part, crate, box, excludeTouch: true) is { } range)
                    height = Math.Max(height, hostHeight + (above ? range.Y - box.Min.Z : box.Max.Z - range.X) + gap);
            }
            return height;
        }
        if (upper.ModelId == "CMU3DMapSequoiaBeerCan" || lower.ModelId == "CMU3DMapSequoiaBeerCan")
        {
            var upperCan = upper.ModelId == "CMU3DMapSequoiaBeerCan";
            var (can, other) = upperCan ? (item, host) : (host, item);
            var canTop = itemHeight + can.Parts.Max(p => p.Max.Z);
            foreach (var box in can.Parts)
            foreach (var part in other.Parts)
            {
                if (upperCan && lower.ModelId == "CMU3DSteelTable" && hostHeight + part.Min.Z > canTop ||
                    VerticalRangeOverBox(other, part, can, box, excludeTouch: true) is not { } interval)
                    continue;
                var rest = upperCan ? interval.Y - box.Min.Z : box.Max.Z - interval.X;
                height = Math.Max(height, hostHeight + rest + gap);
            }
            return height;
        }
        var capAbove = IsCorporateCap(upper.ModelId);
        var upperBox = upper.ModelId?.StartsWith("CMU3DMapAU14Desert", StringComparison.Ordinal) == true ||
                       upper.ModelId == "CMU3DMapMarineGasMask" ||
                       upper.MaskContact && upper.ModelId == "CMU3DMapRMCHazardVest" && upper.ModelId == lower.ModelId;
        if (upperBox || lower.ModelId == "CMU3DMapMarineGasMask")
        {
            var (boxed, other) = upperBox ? (item, host) : (host, item);
            foreach (var box in boxed.Parts)
            foreach (var part in other.Parts)
            {
                if (upper.ModelId == "CMU3DMapMarineGasMask" && lower.ModelId is ("CMU3DStorageRack" or "CMU3DSteelTable") &&
                    hostHeight + part.Min.Z > itemHeight + box.Max.Z)
                    continue;
                if (VerticalRangeOverBox(other, part, boxed, box, excludeTouch: true) is { } interval)
                    height = Math.Max(height, hostHeight + (upperBox ? interval.Y - box.Min.Z : box.Max.Z - interval.X) + gap);
            }
            return height;
        }
        if (upper.MaskContact)
            return 0;
        var capBelow = IsCorporateCap(lower.ModelId);
        if (capAbove || capBelow)
        {
            var (cap, other) = capAbove ? (item, host) : (host, item);
            foreach (var box in cap.Parts)
            {
                if (box.Surface != null)
                    continue;
                foreach (var part in other.Parts)
                {
                    if (capAbove && capBelow && part.Surface != null ||
                        capAbove && lower.ModelId == "CMU3DWoodCouchEnd" && part.Label != "wood seat slat" ||
                        VerticalRangeOverBox(other, part, cap, box, excludeTouch: true) is not { } interval)
                        continue;
                    var rest = capAbove ? interval.Y + (capBelow ? .001f : 0) - box.Min.Z
                        : box.Max.Z + .001f - interval.X;
                    height = Math.Max(height, hostHeight + rest + gap);
                }
            }
            return height;
        }
        var upperCut = upper.ModelId?.StartsWith("CMU3DMapRawFood", StringComparison.Ordinal) == true;
        var lowerCut = lower.ModelId?.StartsWith("CMU3DMapRawFood", StringComparison.Ordinal) == true;
        if (upper.RodContact || upperCut || lowerCut)
        {
            // Shards are painted strips. Their texture-bearing faces and the
            // thin painted tops of loose rods are both part of the contact.
            var upperShard = IsLooseShard(upper.ModelId);
            var lowerShard = IsLooseShard(lower.ModelId);
            if (upperShard && (lowerShard || IsLooseRod(lower.ModelId)) ||
                lowerShard && IsLooseRod(upper.ModelId))
            {
                foreach (var box in item.Parts)
                foreach (var part in host.Parts)
                {
                    if (VerticalRangeOverBox(host, part, item, box, excludeTouch: true) is { } range)
                        height = Math.Max(height, hostHeight + range.Y - box.Min.Z + gap);
                }
                return height;
            }
            // CMU14 - keep the two cable coils at a shared rod pivot in draw order.
            if (upper.RodContact && upper.ModelId == "CMU3DMapCableCoilLV" && upper.ModelId == lower.ModelId &&
                item.Position == host.Position && item.Yaw == host.Yaw)
                return hostHeight + host.Parts.Max(p => p.Max.Z) + gap;
            var upperRelief = upperCut || IsLooseRod(upper.ModelId);
            var lowerRelief = lowerCut || IsLooseRod(lower.ModelId);
            if (!upperRelief && !lowerRelief)
                return 0;
            if (upper.ModelId == lower.ModelId && item.Position == host.Position && item.Yaw == host.Yaw)
                return hostHeight + host.Parts.Where(p => p.Label != "fly").Max(p => p.Max.Z) + gap;
            var (relief, other) = upperRelief ? (item, host) : (host, item);
            foreach (var box in relief.Parts)
            {
                if (box.Surface != null || box.Label == "fly")
                    continue;
                foreach (var part in other.Parts)
                {
                    if ((upperRelief && lowerRelief || upper.ModelId == "CMU3DLooseKitchenKnife" || lower.ModelId == "CMU3DLooseKitchenKnife") &&
                        (part.Surface != null || part.Label == "fly") ||
                        VerticalRangeOverBox(other, part, relief, box, excludeTouch: true) is not { } range)
                        continue;
                    var rest = upperRelief ? range.Y + (lowerRelief ? .001f : 0) - box.Min.Z
                        : box.Max.Z + .001f - range.X;
                    height = Math.Max(height, hostHeight + rest + gap);
                }
            }
            return height;
        }
        if (IsLightReplacerPeer(upper.ModelId) && lower.ModelId != "CMU3DEmptyLightReplacerCloud" ||
            IsLightReplacerPeer(lower.ModelId) && upper.ModelId != "CMU3DEmptyLightReplacerCloud" &&
            !(upper.ModelId == "CMU3DInteriorCMStasisBagFolded" && lower.ModelId == "CMU3DSurgicalTray"))
            return 0;
        if (upper.ModelId == "CMU3DDigitalDeskClock" && lower.ModelId != "CMU3DMapColonyFax" ||
            lower.ModelId == "CMU3DDigitalDeskClock" && upper.ModelId != "CMU3DMapColonyFax")
            return 0;
        if (upper.ModelId == "CMU3DMapPlantBag" && lower.ModelId is not ("CMU3DMapPlantBag" or "CMU3DPen") ||
            lower.ModelId == "CMU3DMapPlantBag" && upper.ModelId is not ("CMU3DMapPlantBag" or "CMU3DPen"))
            return 0;
        if (upper.ModelId == "CMU3DMapCMMachineFrameDestroyed" && lower.ModelId != "CMU3DMapAirScrubber" ||
            upper.ModelId == "CMU3DMapRMCAirScrubberPortable" && lower.ModelId != "CMU3DInheritedStructureCMCatwalkShivaCloud" ||
            lower.ModelId == "CMU3DMapHVCable" && upper.ModelId?.StartsWith("CMU3DMapSteelDrum", StringComparison.Ordinal) != true ||
            upper.ModelId?.StartsWith("CMU3DMapSteelDrum", StringComparison.Ordinal) == true &&
                lower.ModelId is not ("CMU3DPrisonCatwalk" or "CMU3DMapHVCable") ||
            upper.ModelId is ("CMU3DRMCBarrelYellow" or "CMU3DMapSmallMedicalCase" or "CMU3DMapRMCCrateMini") && lower.ModelId != "CMU3DPrisonCatwalk" ||
            upper.ModelId?.StartsWith("CMU3DCameraTerminal", StringComparison.Ordinal) == true && lower.ModelId != "CMU3DFancyWoodTable" ||
            upper.ModelId?.StartsWith("CMU3DBlueSignalCRTTV", StringComparison.Ordinal) == true && !IsCrtTable(lower.ModelId) ||
            upper.ModelId == "CMU3DMapRMCComputerFrameUnfinished" && lower.ModelId != "CMU3DTimberPallet" ||
            upper.ModelId == "CMU3DRMCBoxPillCanister" && lower.ModelId != "CMU3DMapHydroResearchLocker")
            return 0;
        if (lower.TableTop != null && !upper.TabletopProp)
            return 0;
        if (upper.CurvedParts || lower.CurvedParts)
        {
            var (tool, cargo) = upper.CurvedParts ? (upper, lower) : (lower, upper);
            var stationery = IsDeskStationery(tool.ModelId);
            if (!cargo.Primary || stationery && cargo.ModelId != "CMU3DRotaryPhone" &&
                (tool.ModelId != "CMU3DPen" || cargo.ModelId is not ("CMU3DMapPlantBag" or "CMU3DMapColonyFax")))
                return 0;
            var pen = stationery && tool.ModelId != "CMU3DBareClipboard";
            foreach (var part in tool.Shape.Parts)
            foreach (var box in cargo.Shape.Parts)
            {
                if (stationery && box.Surface != null || pen && part.Surface != null)
                    continue;
                if (VerticalRangeOverBox(tool.Shape, part, cargo.Shape, box) is not { } vertical)
                    continue;
                var rest = upper.CurvedParts ? box.Max.Z + (stationery ? .001f : 0) - vertical.X
                    : vertical.Y + (pen ? .001f : 0) - box.Min.Z;
                height = Math.Max(height, hostHeight + rest + gap);
            }
            return height;
        }
        foreach (var part in host.Parts)
        {
            if (part.Shape != CMU3DPartShape.Box || part.Pitch != 0 || part.Yaw != 0 ||
                lower.TableTop is { } top && part.Max.Z < top ||
                lower.SeatOnly && part.Label is not ("seat frame" or "seat inset" or "seat inset sheen" or "wood seat slat" or "seat rim" or "seat pad"))
                continue;
            var surface = new CMU3DSceneSurface(host.Uid, host.Position, host.Yaw, part.Min, part.Max);
            // Neighboring counter items can share an edge without supporting one another.
            var counterPair = upper.ModelId?.StartsWith("CMU3DHunterShelfCounter", StringComparison.Ordinal) == true &&
                              lower.ModelId?.StartsWith("CMU3DHunterShelfCounter", StringComparison.Ordinal) == true;
            var contact = CrateLidHeight(item.Parts, item.Position, item.Yaw, surface, fitEachPart: true, gap: gap,
                edgeTolerance: counterPair ? .000001f : 0f);
            if (contact > 0)
                height = Math.Max(height, hostHeight + contact);
        }
        return height;
    }

    private static bool IsShardFloor(string id) =>
        CMU3DDeckGrates.Includes(id) || id is "CMU3DCMFloorShallowWaterEntity" or "CMU3DCMFloorDeepWaterEntity" or
            "CMU3DPlanetRMCCarpetPink2" or "CMU3DPlatformKutjevoSM" or "CMU3DPlatformEdge" or
            "CMU3DPlatformCornerSmall" or "CMU3DPlatformHybrisaEdge" or "CMU3DPlatformHybrisaRock" or
            "CMU3DHybrisaPlatformThree" or "CMU3DHybrisaPlatformThreeCornerSmall" or "CMU3DPlatformStrata" ||
        id.StartsWith("CMU3DColonyPlatformRMCPlatformKutjevo", StringComparison.Ordinal) ||
        id.StartsWith("CMU3DColonyRMCStairsKutjevoSolo", StringComparison.Ordinal) ||
        id.StartsWith("CMU3DPlanetFloorRugGrey", StringComparison.Ordinal) ||
        id.StartsWith("CMU3DDecorFloorCardboard", StringComparison.Ordinal) ||
        id.StartsWith("CMU3DDecorFloorScrapwood", StringComparison.Ordinal);

    // Each strip represents a separate painted run. A step or a raised lip
    // under one run must not lift all the other fragments on that tile.
    private void SettleShardStrips()
    {
        if (_shardFloors.Count == 0 || !_rodContacts.Any(s => IsLooseShard(s.ModelId)))
            return;

        var shards = _rodContacts.Where(s => IsLooseShard(s.ModelId)).ToDictionary(s => s.Shape.Uid);
        var floors = new List<CMU3DSceneBox>();
        var strips = new List<int>();
        for (var i = 0; i < _boxes.Count; i++)
        {
            var box = _boxes[i];
            if (box.Source is not { } source || box.Shape != CMU3DPartShape.Box)
                continue;
            if (shards.ContainsKey(source))
                strips.Add(i);
            else if (_shardFloors.ContainsKey(source))
                floors.Add(box);
        }

        foreach (var index in strips)
        {
            var strip = _boxes[index];
            var shard = shards[strip.Source!.Value];
            var rise = 0f;
            foreach (var floor in floors)
            {
                var delta = strip.Center - floor.Center;
                if (MathF.Abs(delta.X) > 2 || MathF.Abs(delta.Y) > 2)
                    continue;
                var (parent, depth) = _shardFloors[floor.Source!.Value];
                if (parent != shard.Parent || depth >= shard.Sprite.DrawDepth ||
                    !ProjectsOnto(strip, floor, delta) || !ProjectsOnto(floor, strip, delta))
                    continue;
                rise = Math.Max(rise, floor.Center.Z + floor.HalfSize.Z + .002f -
                    (strip.Center.Z - strip.HalfSize.Z));
            }
            if (rise > 0)
                _boxes[index] = strip with { Center = strip.Center + Vector3.UnitZ * rise };
        }

        static bool ProjectsOnto(CMU3DSceneBox a, CMU3DSceneBox b, Vector3 delta)
        {
            var (s, c) = MathF.SinCos(a.Yaw);
            var (sin, cos) = MathF.SinCos(a.Yaw - b.Yaw);
            var x = MathF.Abs(delta.X * c + delta.Y * s);
            var y = MathF.Abs(delta.Y * c - delta.X * s);
            return x < a.HalfSize.X + MathF.Abs(cos) * b.HalfSize.X + MathF.Abs(sin) * b.HalfSize.Y - .00001f &&
                   y < a.HalfSize.Y + MathF.Abs(sin) * b.HalfSize.X + MathF.Abs(cos) * b.HalfSize.Y - .00001f;
        }
    }

    private static bool IsLooseShard(string? model) =>
        model is "CMU3DReduxCMShardGlass" or "CMU3DMapGlassShardTiny" or "CMU3DMapGlassShardSmall" or
            "CMU3DMapGlassShardMedium" or "CMU3DPlanetIceShardTiny" or "CMU3DPlanetIceShardSmall" or
            "CMU3DPlanetIceShardMedium" or "CMU3DPlanetIceShardLarge";

    private static bool IsLooseRod(string? model) =>
        model is "CMU3DMaterialLeisureMetalRods1Cloud" or "CMU3DMapLoosePlasteelRods";

    private static Vector2? VerticalRangeOverBox(ShopFootprint tool, CMU3DModelPart part, ShopFootprint cargo,
        CMU3DModelPart box, bool excludeTouch = false, bool cable = false)
    {
        if (part.Pitch != 0 || box.Shape != CMU3DPartShape.Box || box.Pitch != 0)
            return null;
        static Vector2 Rotate(Vector2 p, float angle)
        {
            var (s,c) = MathF.SinCos(angle);
            return new(c*p.X-s*p.Y,s*p.X+c*p.Y);
        }
        static Vector2 Center(ShopFootprint body, CMU3DModelPart p) =>
            body.Position + Rotate(new((p.Min.X+p.Max.X)/2,(p.Min.Y+p.Max.Y)/2),body.Yaw);
        var angle = tool.Yaw + part.YawRadians;
        var delta = Rotate(Center(cargo, box)-Center(tool, part),-angle);
        var half = (box.Max-box.Min)/2;
        var radii = (part.Max-part.Min)/2;
        var scale = new Vector2(radii.X, radii.Y);
        Span<Vector2> corners = new Vector2[4];
        var low = new Vector2(float.PositiveInfinity);
        var high = new Vector2(float.NegativeInfinity);
        for (var i=0; i<4; i++)
        {
            var local = new Vector2(i is 1 or 2 ? half.X : -half.X, i<2 ? -half.Y : half.Y);
            corners[i] = (delta+Rotate(local,cargo.Yaw+box.YawRadians-angle))/scale;
            if (excludeTouch)
            {
                low = Vector2.Min(low, corners[i]);
                high = Vector2.Max(high, corners[i]);
            }
        }
        if (excludeTouch && (high.X <= -.999999f || high.Y <= -.999999f || low.X >= .999999f || low.Y >= .999999f))
            return null;
        var distance2 = float.PositiveInfinity;
        if (part.Shape is CMU3DPartShape.Ellipsoid or CMU3DPartShape.CylinderZ)
        {
            var inside = true;
            for (var i=0; i<4; i++)
            {
                var a = corners[i];
                var b = corners[(i+1)%4];
                inside &= a.X*b.Y-a.Y*b.X >= 0;
                var d = b-a;
                var t = Math.Clamp(-Vector2.Dot(a,d)/d.LengthSquared(),0,1);
                distance2 = Math.Min(distance2,(a+t*d).LengthSquared());
            }
            if (inside || part.Shape == CMU3DPartShape.CylinderZ && distance2 < 1)
                distance2 = 0;
        }
        else if (part.Shape is CMU3DPartShape.Box or CMU3DPartShape.CylinderX or CMU3DPartShape.WedgeY or CMU3DPartShape.WedgeYReverse ||
                 cable && part.Shape == CMU3DPartShape.CylinderY)
        {
            if (part.Shape == CMU3DPartShape.CylinderY)
                for (var i = 0; i < 4; i++)
                    corners[i] = new Vector2(corners[i].Y, -corners[i].X);
            // Project the cargo face through the finite shaft between its two ends.
            var ymin = float.PositiveInfinity;
            var ymax = float.NegativeInfinity;
            for (var i=0; i<4; i++)
            {
                var a = corners[i];
                var b = corners[(i+1)%4];
                if (MathF.Abs(a.X)<=1)
                {
                    ymin = Math.Min(ymin,a.Y);
                    ymax = Math.Max(ymax,a.Y);
                }
                for (var end=-1; end<=1; end+=2)
                {
                    if (Math.Min(a.X,b.X)>=end || Math.Max(a.X,b.X)<=end)
                        continue;
                    var y = a.Y+(b.Y-a.Y)*(end-a.X)/(b.X-a.X);
                    ymin = Math.Min(ymin,y);
                    ymax = Math.Max(ymax,y);
                }
            }
            if (part.Shape is CMU3DPartShape.WedgeY or CMU3DPartShape.WedgeYReverse)
            {
                ymin = Math.Max(-1, ymin);
                ymax = Math.Min(1, ymax);
                if (ymin >= ymax)
                    return null;
                var slope = part.Shape == CMU3DPartShape.WedgeY ? ymax : -ymin;
                return new Vector2(part.Min.Z, (part.Max.Z+part.Min.Z)/2 + radii.Z*slope);
            }
            var distance = Math.Max(0,Math.Max(ymin,-ymax));
            distance2 = part.Shape == CMU3DPartShape.Box && distance < 1 ? 0 : distance*distance;
        }
        if (distance2 >= 1)
            return null;
        var z = (part.Min.Z+part.Max.Z)/2;
        var extent = radii.Z*MathF.Sqrt(1-distance2);
        return new Vector2(z-extent,z+extent);
    }

    internal void PlaceSheetPiles(Dictionary<EntityUid, Vector3> offsets)
    {
        if (_strappedCases.Count > 1)
            PlaceOrderedPiles(_strappedCases, offsets, false);
        if (_medicalKits.Count > 1)
            PlaceOrderedPiles(_medicalKits, offsets, false);
        if (_portContacts.Count > 1)
            PlacePortCanisters(offsets);
        if (_chitinCoins.Count > 1)
            PlaceChitinCoins(offsets);
        if (_floatContacts.Count > 1)
        {
            PlaceInflatables(offsets);
            PlacePeels(offsets);
        }
        if (_gardenTools.Count > 1)
            PlaceCoincidentItems(offsets, _gardenTools, false);
        if (_badgeSites.Count > 1)
            PlaceDeskBadges(offsets);
        if (_tentRolls.Count > 0)
        {
            // Closed steel crates are fixed supports. Open ones were excluded at collection.
            var crates = _sheetContacts.Where(t => t.ModelId == "CMU3DSteelCrate");
            PlaceCoincidentItems(offsets, _tentRolls.Concat(crates), true);
        }
        if (_looseMagazines.Count > 1)
            PlaceCoincidentItems(offsets, _looseMagazines, true);
        if (_scrapPlates.Count > 1)
            PlaceCoincidentItems(offsets, _scrapPlates, true);
        if (_tornScarves.Count > 0)
        {
            PlaceScarfEdges(offsets);
            PlaceCoincidentItems(offsets, _tornScarves, true);
        }
        PlaceOrderedPiles(_sheetContacts, offsets, false);
        foreach (var heap in _refuseHeaps)
        foreach (var sheet in _sheetContacts)
        {
            if (sheet.ModelId != "CMU3DCMSheetMetal10" || sheet.Parent != heap.Parent ||
                Vector2.DistanceSquared(sheet.Shape.Position, heap.Shape.Position) >= 2 ||
                FlowerSortOrder(sheet.Shape.Uid, sheet.Sprite).CompareTo(FlowerSortOrder(heap.Shape.Uid, heap.Sprite)) <= 0)
                continue;
            offsets.TryGetValue(heap.Shape.Uid, out var baseOffset);
            offsets.TryGetValue(sheet.Shape.Uid, out var offset);
            var height = SheetContactHeight(sheet with { Primary = true }, heap, baseOffset.Z, gap: 0);
            if (height > offset.Z)
                offsets[sheet.Shape.Uid] = new(offset.X, offset.Y, height);
        }
        if (_sampleTrays.Count > 1)
            PlaceOrderedPiles(_sampleTrays, offsets, false);
        if (_oreTrays.Count > 1)
            PlaceOrderedPiles(_oreTrays, offsets, false);
        if (_goldDisplayContents.Count > 1)
            PlaceOrderedPiles(_goldDisplayContents, offsets, false);
        if (_foldedStasisContacts.Count > 1)
            PlaceOrderedPiles(_foldedStasisContacts, offsets, false);
        if (_deployedStasisContacts.Count > 1)
            PlaceOrderedPiles(_deployedStasisContacts, offsets, false);
        if (_rodContacts.Count > 1)
            PlaceOrderedPiles(_rodContacts, offsets, false);
        if (_rawCuts.Count > 1)
            PlaceOrderedPiles(_rawCuts, offsets, false);
        if (_ramenCups.Count > 1)
            PlaceOrderedPiles(_ramenCups, offsets, false);
        if (_desertHats.Count > 1)
            PlaceOrderedPiles(_desertHats, offsets, false);
        if (_sequoiaCans.Count > 1)
            PlaceOrderedPiles(_sequoiaCans, offsets, false);
        if (_mortuaryDisplays.Count > 1)
            PlaceOrderedPiles(_mortuaryDisplays, offsets, false, supportsFirst: true, gap: 0);
        if (_hunterShelfContents.Count > 0)
            FitShelfDisplay(offsets);
        if (_hunterShelfContents.Count > 1)
            PlaceOrderedPiles(_hunterShelfContents, offsets, false);
        foreach (var group in _placedRadios.GroupBy(r => (r.Parent, r.Shape.Position)))
        {
            var stacked = group.Count() > 1;
            PlaceOrderedPiles(group.Concat(_radioSupports.Where(s => !s.Sheet ||
                stacked && (s.Parent, s.Shape.Position) == group.Key)).ToList(), offsets, false);
        }
        PlaceOrderedPiles(_cargoContacts, offsets, true);
        if (_machineFrameContacts.Count > 0)
            PlaceOrderedPiles(_machineFrameContacts, offsets, false);
        if (_marineMasks.Count > 1)
            PlaceOrderedPiles(_marineMasks, offsets, false);
        foreach (var desk in _crtDeskItems.GroupBy(t => (t.Parent, t.Shape.Position)))
        {
            if (desk.Any(t => !t.Sheet) && desk.Any(t => t.Sheet))
                PlaceOrderedPiles(desk.ToList(), offsets, false);
        }
        foreach (var tray in _paperTrays)
        foreach (var pen in _deskPens)
        {
            if (tray.Parent != pen.Parent || Vector2.DistanceSquared(tray.Shape.Position, pen.Shape.Position) >= 2 ||
                FlowerSortOrder(tray.Shape.Uid, tray.Sprite).CompareTo(FlowerSortOrder(pen.Shape.Uid, pen.Sprite)) >= 0)
                continue;
            offsets.TryGetValue(tray.Shape.Uid, out var trayOffset);
            offsets.TryGetValue(pen.Shape.Uid, out var penOffset);
            if (penOffset.Z + pen.Shape.Parts.Max(p => p.Max.Z) < trayOffset.Z)
                continue;
            var height = SheetContactHeight(pen, tray, trayOffset.Z);
            if (height > penOffset.Z)
                offsets[pen.Shape.Uid] = new(penOffset.X, penOffset.Y, height);
        }
        if (_pantryPackages.Count > 1)
            PlaceOrderedPiles(_pantryPackages, offsets, false, supportsFirst: true);
        if (_handScanners.Count > 1)
            PlaceOrderedPiles(_handScanners, offsets, false);
        if (_bakingFoods.Count > 1)
            PlaceOrderedPiles(_bakingFoods, offsets, false);
        if (_stockCartons.Count > 1)
            PlaceOrderedPiles(_stockCartons, offsets, false, supportsFirst: true);
        if (_mealTrays.Count > 1)
            PlaceOrderedPiles(_mealTrays, offsets, false, supportsFirst: true);
        if (_bouquets.Count > 1)
        {
            ClearBouquetMarkers(offsets);
            PlaceOrderedPiles(_bouquets, offsets, false, supportsFirst: true);
        }
        if (_lighters.Count > 1)
            PlaceOrderedPiles(_lighters, offsets, false, supportsFirst: true);
        if (_pocketPacks.Count > 1)
            PlaceOrderedPiles(_pocketPacks, offsets, false, supportsFirst: true);
        if (_boneDisplays.Count > 1)
            PlaceOrderedPiles(_boneDisplays, offsets, false, supportsFirst: true);
        if (_stripCurtains.Count > 1)
            PlaceOrderedPiles(_stripCurtains, offsets, false, supportsFirst: true);
        if (_openSnacks.Count > 1)
            PlaceOrderedPiles(_openSnacks, offsets, false, supportsFirst: true);
        if (_spentEnds.Count > 1)
            PlaceOrderedPiles(_spentEnds, offsets, false, supportsFirst: true);
        if (_candles.Count > 1)
            PlaceOrderedPiles(_candles, offsets, false, supportsFirst: true);
        if (_clanPieces.Any(s => s.Primary))
            PlaceClanPieces(offsets, _boxes);
        if (_materialDisplays.Count > 1)
            PlaceOrderedPiles(_materialDisplays, offsets, false, supportsFirst: true);
        if (_stageKeys.Count > 1 && _stageKeys.Any(key => key.Primary))
            PlaceOrderedPiles(_stageKeys, offsets, false, supportsFirst: true);
        if (_fieldBeds.Count > 1)
            PlaceOrderedPiles(_fieldBeds, offsets, false, supportsFirst: true);
        if (_openVials.Count > 1)
            PlaceOrderedPiles(_openVials, offsets, false, supportsFirst: true);
        if (_everydayProps.Count > 1)
            PlaceOrderedPiles(_everydayProps, offsets, false, supportsFirst: true);
        if (_galley.Count > 1)
            PlaceOrderedPiles(_galley, offsets, false, supportsFirst: true);
        // FloorObjects stay below the tray. Keep the pelt clear of table
        // legs and glazing only while it shares this table's grid pivot.
        foreach (var (id, drone) in _floorPelts)
        {
            var origin = Transform(id).Coordinates;
            if (!_trophyDisplays.Any(t => t.ModelId == "CMU3DHunterTablePrison1tilethickEast" &&
                    Transform(t.Shape.Uid).Coordinates.Equals(origin)))
                continue;
            offsets.TryGetValue(id, out var current);
            offsets[id] = current + (drone ? Vector3.UnitY * (14f / 32) : -Vector3.UnitX * (2f / 32));
        }
        if (_trophyDisplays.Count > 1)
            PlaceOrderedPiles(_trophyDisplays, offsets, false, supportsFirst: true);
        if (_seedPackets.Any(s => s.Primary))
        {
            ClearPropEdges(offsets, _seedPackets, _seedWalls, nearestFirst: true);
            PlaceOrderedPiles(_seedPackets, offsets, false, supportsFirst: true);
        }
        if (_printedBoxes.Count > 1 && _printedBoxes.Any(s => s.Primary))
        {
            ClearCartonEdges(offsets);
            PlaceOrderedPiles(_printedBoxes, offsets, false, supportsFirst: true);
        }
        if (_neonSigns.Count > 1)
            PlaceNeonSigns(offsets);
        if (_beverageBottles.Any(item => item.Primary))
        {
            SeatBeverageBottles(offsets);
            PlaceOrderedPiles(_beverageBottles, offsets, false, supportsFirst: true);
        }
        if (_canisterGauges.Any(item => item.Primary))
        {
            SeatCanisterGauges(offsets);
            PlaceOrderedPiles(_canisterGauges, offsets, false, supportsFirst: true);
        }
        if (_looseSupplies.Any(item => item.Primary))
        {
            ClearPropEdges(offsets, _looseSupplies, _supplyWalls, nearestFirst: true);
            PlaceOrderedPiles(_looseSupplies, offsets, false, supportsFirst: true);
        }
        if (_desserts.Count > 1 && _desserts.Any(item => item.Primary))
        {
            SeparateCounterGoods(offsets, _desserts, true);
            PlaceOrderedPiles(_desserts, offsets, false, supportsFirst: true);
        }
        if (_counterGoods.Count > 1 && _counterGoods.Any(item => item.Primary))
        {
            SeparateCounterGoods(offsets, _counterGoods, false);
            PlaceOrderedPiles(_counterGoods, offsets, false, supportsFirst: true);
        }
        if (_kitDisplays.Count > 1)
            PlaceOrderedPiles(_kitDisplays, offsets, false, supportsFirst: true);
        if (_giftContacts.Count > 1 && _giftContacts.Any(p => p.Primary))
            PlaceOrderedPiles(_giftContacts, offsets, false);
        if (_gamingDice.Count > 1)
            PlaceOrderedPiles(_gamingDice, offsets, false, supportsFirst: true);
        if (_medicalBags.Count > 1)
            PlaceOrderedPiles(_medicalBags, offsets, false, supportsFirst: true);
        if (_vehicleProps.Count > 0 && (_compactBlockers.Count > 0 || _wreckForeground.Count > 0))
            AlignCompactCars(offsets);
        if (_platformTanks.Count > 1 && _platformTanks.Any(p => p.Primary))
            PlaceOrderedPiles(_platformTanks, offsets, false, supportsFirst: true);
        foreach (var dispenser in _coolerParts)
        {
            if (!dispenser.Primary)
                continue;
            foreach (var jugs in _coolerParts)
            {
                if (jugs.Primary || dispenser.Parent != jugs.Parent || dispenser.Shape.Position != jugs.Shape.Position)
                    continue;
                var front = jugs.Shape.Parts.Min(p => p.Min.Y);
                var back = dispenser.Shape.Parts.Max(p => p.Max.Y);
                offsets[dispenser.Shape.Uid] = new Vector3(0, front - back - .002f, 0);
            }
        }
        if (_deckDisplays.Count > 1 && _deckDisplays.Any(p => p.Primary))
            PlaceDeckDisplays(offsets);
        if (_armoryItems.Count > 1 && _armoryItems.Any(p => p.Primary))
            PlaceArmoryItems(offsets);
        if (_vehicleProps.Count > 1)
            PlaceOrderedPiles(_vehicleProps, offsets, false, supportsFirst: true);
        if (_emptyTrays.Any(t => t.Primary))
        {
            ClearPropEdges(offsets, _emptyTrays, _trayWindows, nearestFirst: true);
            PlaceOrderedPiles(_emptyTrays, offsets, false, supportsFirst: true);
        }
        if (_lockerWear.Count > 0)
        {
            ClearPropEdges(offsets, _lockerWear, _lockerEdges, nearestFirst: true);
            PlaceOrderedPiles(_lockerWear, offsets, false, supportsFirst: true);
        }
        if (_workwear.Count > 1)
            PlaceOrderedPiles(_workwear, offsets, false, supportsFirst: true);
        if (_unaryVents.Count > 1)
            FitUnaryVents(offsets);
        if (_dressingEdges.Count > 0)
            ClearDressingEdges(offsets);
        if (_fuelCans.Any(item => item.Primary))
        {
            SeparateRackCans(offsets);
            ClearPropEdges(offsets, _fuelCans, _fuelWalls, nearestFirst: true);
            PlaceOrderedPiles(_fuelCans, offsets, false, supportsFirst: true);
        }
        if (_phoronSheets.Count > 1)
            PlaceOrderedPiles(_phoronSheets, offsets, false, supportsFirst: true);
        if (_lapelPins.Count > 1)
            PlaceOrderedPiles(_lapelPins, offsets, false, supportsFirst: true);
        if (_dressings.Count > 1)
            PlaceOrderedPiles(_dressings, offsets, false, supportsFirst: true);
        if (_dressings.Any(item => item.ModelId == GauzePacket))
            SettleGauzePackets(offsets);
        if (_medicalCylinders.Any(item => item.Primary))
        {
            ClearCylinderEdges(offsets);
            PlaceOrderedPiles(_medicalCylinders, offsets, false, supportsFirst: true);
        }
        if (_medicalDispensers.Any(s => s.Primary))
        {
            if (_trayWindows.Count > 0 && _medicalDispensers.Any(s => s.ModelId == "CMU3DMapMedPanelDispenser"))
                ClearPropEdges(offsets, _medicalDispensers.Where(s => s.ModelId == "CMU3DMapMedPanelDispenser").ToList(),
                    _trayWindows, nearestFirst: true);
            PlaceOrderedPiles(_medicalDispensers, offsets, false, supportsFirst: true);
        }
        if (_droppedSupplies.Any(s => s.Primary))
        {
            SeatDroppedSupplies(offsets);
            PlaceOrderedPiles(_droppedSupplies, offsets, false, supportsFirst: true);
        }
        if (_smallCases.Any(item => item.Primary))
        {
            ClearSmallCaseEdges(offsets);
            PlaceOrderedPiles(_smallCases, offsets, false, supportsFirst: true);
        }
        if (_emptyPacks.Any(item => item.Primary))
        {
            ClearPackWheels(offsets);
            PlaceOrderedPiles(_emptyPacks, offsets, false, supportsFirst: true);
        }
        if (_smallPlates.Count > 1)
            PlaceOrderedPiles(_smallPlates, offsets, false, supportsFirst: true);
        if (_colonyCones.Count > 1)
            SeparateColonyCones(offsets);
        if (_drinkCans.Any(item => item.Primary))
        {
            SeparateCanRows(offsets);
            PlaceOrderedPiles(_drinkCans, offsets, false, supportsFirst: true);
        }
        if (_washbasins.Any(item => item.Primary))
            PlaceOrderedPiles(_washbasins, offsets, false, supportsFirst: true);
        if (_medicalItems.Any(item => item.Primary))
            PlaceOrderedPiles(_medicalItems, offsets, false, supportsFirst: true);
        SeatContainers(offsets, _drinkStock, _drinkEdges);
        if (_eyewearItems.Any(item => item.Primary))
        {
            ClearPropEdges(offsets, _eyewearItems, _eyewearWalls, nearestFirst: true);
            ClearEyewearCasters(offsets);
            PlaceOrderedPiles(_eyewearItems, offsets, false, supportsFirst: true);
        }
        if (_surgeryTools.Any(item => item.Primary))
            PlaceOrderedPiles(_surgeryTools, offsets, false, supportsFirst: true);
        if (_beltItems.Any(item => item.Primary))
        {
            ClearBeltEdges(offsets);
            PlaceOrderedPiles(_beltItems, offsets, false, supportsFirst: true);
        }
        if (_mediaItems.Any(item => item.Primary))
        {
            ClearPropEdges(offsets, _mediaItems, _mediaEdges);
            PlaceOrderedPiles(_mediaItems, offsets, false, supportsFirst: true);
        }
        if (_gardenBottles.Count > 0)
            SeparateGardenBottles(offsets);
        if (_gardenSprays.Any(item => item.Primary))
        {
            SeparateGardenSprays(offsets);
            PlaceOrderedPiles(_gardenSprays, offsets, false, supportsFirst: true);
        }
        if (_dinerItems.Any(item => item.Primary))
        {
            ClearDinerLamps(offsets);
            PlaceOrderedPiles(_dinerItems, offsets, false, supportsFirst: true);
        }
        if (_carryBagItems.Any(item => item.Primary))
        {
            ClearPropEdges(offsets, _carryBagItems, _carryBagWalls, nearestFirst: true);
            PlaceOrderedPiles(_carryBagItems, offsets, false, supportsFirst: true);
        }
        if (_sacks.Count > 1)
            PlaceOrderedPiles(_sacks, offsets, false, supportsFirst: true);
        if (_keepsakes.Count > 0)
        {
            ClearKeepsakeEdges(offsets);
            PlaceOrderedPiles(_keepsakes, offsets, false, supportsFirst: true);
        }
        if (_coffeeMugs.Any(item => item.Primary))
        {
            ClearCoffeeEdges(offsets);
            PlaceOrderedPiles(_coffeeMugs, offsets, false, supportsFirst: true);
        }
        SeatContainers(offsets, _stationDrinks, _stationDrinkEdges);
        SeatContainers(offsets, _stationMeals, _stationMealEdges, meals: true);
        if (_officePaperStock.Any(item => item.Primary))
        {
            ClearPropEdges(offsets, _officePaperStock, _officePaperEdges, nearestFirst: true);
            PlaceOrderedPiles(_officePaperStock, offsets, false, supportsFirst: true);
            // A shared worktop holds the desktop and book on one side,
            // the phone and two folders on the other.
            foreach (var surface in _officeDesk.GroupBy(s => (s.Parent, s.Shape.Position)))
            {
                if (surface.Count() != 6 || surface.Select(s => s.ModelId).Distinct().Count() != 6)
                    continue;
                var group = surface.ToList();
                for (var i = 0; i < group.Count; i++)
                {
                    var item = group[i];
                    if (!item.Primary)
                        continue;
                    var shift = (item.ModelId switch
                    {
                        "CMU3DPersonalDesktop" or "CMU3DMapPrintedBookBase" => new Vector2(-7,0),
                        "CMU3DRotaryPhone" => new Vector2(8,10),
                        _ => new Vector2(8,-6),
                    }) / 32f;
                    offsets[item.Shape.Uid] = new Vector3(shift, 0);
                    group[i] = item with { Shape = item.Shape with { Position = item.Shape.Position + shift } };
                }
                PlaceOrderedPiles(group, offsets, false, supportsFirst: true);
            }
        }
        foreach (var desk in _writingDesk.GroupBy(s => (s.Parent, s.Shape.Position)))
        {
            if (desk.Select(s => s.ModelId).Distinct().Count() != 4)
                continue;
            var lamps = desk.Where(s => s.ModelId == "CMU3DDeskLamp").Select(s => s with { Primary = true }).ToList();
            var supplies = desk.Where(s => s.ModelId is "CMU3DPaperBin" or "CMU3DPen").ToList();
            ClearPropEdges(offsets, lamps, supplies, nearestFirst: true, allLimits: true);
            PlaceOrderedPiles(desk.Where(s => s.ModelId != "CMU3DDeskLamp").ToList(), offsets, false, supportsFirst: true);
        }
        if (_letterheadStock.Any(item => item.Primary))
        {
            // Pens and scraps on a printed form must resolve against one another too.
            var forms = _letterheadStock.Where(s => s.Primary).ToArray();
            var nearbyRadios = _deskRadios.Where(s =>
                forms.Any(p => p.Parent == s.Parent && Vector2.Distance(p.Shape.Position, s.Shape.Position) < .8f)).ToList();
            if (nearbyRadios.Count != 0)
                ClearPropEdges(offsets, nearbyRadios, _letterheadEdges.Where(s => s.ModelId == "CMU3DDeskLamp").ToList(),
                    nearestFirst: true);
            var group = _letterheadStock.Where(s => s.Primary || !s.Sheet ||
                    forms.Any(p => p.Parent == s.Parent && Vector2.Distance(p.Shape.Position, s.Shape.Position) < .4f))
                .Select(s => s with { Primary = s.Sheet }).ToList();
            ClearPropEdges(offsets, group, _letterheadEdges, nearestFirst: true, allLimits: true);
            PlaceOrderedPiles(group, offsets, false, supportsFirst: true);
        }
        if (_utensils.Any(item => item.Primary))
            PlaceOrderedPiles(_utensils, offsets, false, supportsFirst: true);
        if (_loosePills.Any(item => item.Primary))
            PlaceOrderedPiles(_loosePills, offsets, false, supportsFirst: true);
        if (_objectiveGear.Any(item => item.Primary))
        {
            ClearPropEdges(offsets, _objectiveGear, _objectiveEdges, nearestFirst: true);
            PlaceOrderedPiles(_objectiveGear, offsets, false, supportsFirst: true);
        }
        // Compare loose garments on the same starting surface. A projected overlap
        // with a different shelf must not lift an item from the floor.
        if (_colonyGarments.Count > 1)
        {
            foreach (var layer in _colonyGarments.GroupBy(item => offsets.GetValueOrDefault(item.Shape.Uid).Z))
            {
                // Relief contact already reserves .001 between two primary prints.
                if (layer.Count() > 1)
                    PlaceOrderedPiles(layer.ToList(), offsets, false, gap: .001f);
            }
        }
        if (_uniformPiles.Count > 0)
            FitDroppedUniforms(offsets);
        if (_uniformPiles.Count > 1)
            PlaceOrderedPiles(_uniformPiles, offsets, false, supportsFirst: true);
        if (_medicalCases.Count > 0 && _medicalCaseEdges.Count > 0)
            ClearPropEdges(offsets, _medicalCases, _medicalCaseEdges, nearestFirst: true);
        if (_medicalCases.Count > 1)
            PlaceOrderedPiles(_medicalCases, offsets, false);

        if (_sackSites.Any(item => item.Primary))
        {
            var carts = _sackSites.Where(e => e.ModelId == "CMU3DUtilityCMJanitorialCartCloud")
                .Select(e => (e.Parent, e.Shape.Position)).ToHashSet();
            carts.IntersectWith(_sackSites.Where(e => e.ModelId == "CMU3DEmptyLightReplacerCloud")
                .Select(e => (e.Parent, e.Shape.Position)));
            _sackSites.RemoveAll(e => e.ModelId == "CMU3DEmptyLightReplacerCloud");
            for (var i = 0; i < _sackSites.Count; i++)
            {
                var sack = _sackSites[i];
                var shape = sack.Shape;
                if (!sack.Primary || Math.Abs(shape.Yaw) >= .0001f || !carts.Contains((sack.Parent, shape.Position)))
                    continue;
                var move = new Vector2(-.4375f, 0);
                offsets.TryGetValue(shape.Uid, out var current);
                offsets[shape.Uid] = current + new Vector3(move, 0);
                _sackSites[i] = sack with { Shape = shape with { Position = shape.Position + move } };
            }
            PlaceOrderedPiles(_sackSites, offsets, false, supportsFirst: true);
        }
        if (_hearingGear.Any(item => item.Primary))
        {
            foreach (var phones in _hearingGear.Where(e => e.ModelId == "CMU3DMapHearingClothingMultipleHeadphones").ToArray())
            {
                foreach (var seat in _hearingGear)
                {
                    if (seat.ModelId != "CMU3DInheritedStructureCMChairOfficeWhiteCloud" ||
                        seat.Parent != phones.Parent || seat.Shape.Position != phones.Shape.Position)
                        continue;
                    var move = CMU3DSpriteAppearance.RotateOffset(new Vector2(0, -.09f), seat.Shape.Yaw);
                    offsets.TryGetValue(phones.Shape.Uid, out var current);
                    offsets[phones.Shape.Uid] = current + new Vector3(move, 0);
                    _hearingGear[_hearingGear.IndexOf(phones)] = phones with
                    {
                        Shape = phones.Shape with { Position = phones.Shape.Position + move }
                    };
                    break;
                }
            }
            PlaceOrderedPiles(_hearingGear, offsets, false, supportsFirst: true);
        }
        if (_foldedLinens.Any(item => item.Primary))
        {
            foreach (var linen in _foldedLinens)
            {
                if (linen.ModelId != "CMU3DMapLinenRMCBedsheetSoro" ||
                    !_foldedLinens.Any(h => h.SeatOnly && h.Parent == linen.Parent &&
                        h.Shape.Position == linen.Shape.Position && MathF.Abs(MathF.Sin(h.Shape.Yaw) + 1) < .00001f))
                    continue;
                offsets.TryGetValue(linen.Shape.Uid, out var current);
                offsets[linen.Shape.Uid] = current - Vector3.UnitX / 32;
            }
            PlaceOrderedPiles(_foldedLinens, offsets, false, supportsFirst: true);
        }
        if (_looseGear.Any(item => item.Primary))
        {
            ClearPropEdges(offsets, _looseGear, _looseGearEdges, nearestFirst: true);
            SeparateVisorPairs(offsets);
            PlaceOrderedPiles(_looseGear, offsets, false, supportsFirst: true);
        }
        foreach (var display in _figurines.Where(entry => entry.Primary)
                     .GroupBy(entry => (entry.Parent, entry.Shape.Position)).ToArray())
        {
            if (display.Count() != 2 || display.Any(entry => Math.Abs(entry.Shape.Yaw) > .0001f))
                continue;
            var pair = display.OrderBy(entry => FlowerSortOrder(entry.Shape.Uid, entry.Sprite)).ToArray();
            for (var i = 0; i < pair.Length; i++)
            {
                var toy = pair[i].Shape.Uid;
                offsets.TryGetValue(toy, out var current);
                var shift = new Vector2(0, i == 0 ? .1f : -.1f);
                offsets[toy] = current + new Vector3(shift, 0);
                var shape = pair[i].Shape;
                _figurines[_figurines.IndexOf(pair[i])] = pair[i] with
                {
                    Shape = shape with { Position = shape.Position + shift }
                };
            }
        }
        PlaceOrderedPiles(_figurines, offsets, false, supportsFirst: true);
        if (_sheetStock.Any(item => item.Primary))
        {
            var anchors = _sheetStock.Where(entry => entry.Primary).ToArray();
            for (var i = _sheetStock.Count - 1; i >= 0; i--)
            {
                var entry = _sheetStock[i];
                if (entry.Primary || !entry.Sheet)
                    continue;
                if (anchors.Any(a => a.Parent == entry.Parent &&
                    Vector2.DistanceSquared(a.Shape.Position, entry.Shape.Position) < .75f * .75f))
                    _sheetStock[i] = entry with { Primary = true };
                else
                    _sheetStock.RemoveAt(i);
            }
            ClearPropEdges(offsets, _sheetStock, _sheetStockEdges, nearestFirst: true);
            PlaceOrderedPiles(_sheetStock, offsets, false, supportsFirst: true);
        }
        if (_supplyStacks.Count > 0)
            SeparateSupplyStacks(offsets);
        if (_looseControls.Count > 0)
            ClearPropEdges(offsets, _looseControls, _signalEdges, nearestFirst: true, allLimits: true);
        if (_outerwear.Any(item => item.Primary))
        {
            foreach (var coat in _outerwear.Where(e => e.ModelId == "CMU3DMapOuterwearRMCLabcoat"))
            {
                foreach (var seat in _outerwear)
                {
                    if (seat.ModelId != "CMU3DInheritedStructureCMChairOfficeWhiteCloud" ||
                        seat.Parent != coat.Parent || seat.Shape.Position != coat.Shape.Position)
                        continue;
                    var move = CMU3DSpriteAppearance.RotateOffset(new Vector2(0, -.12f), seat.Shape.Yaw);
                    offsets.TryGetValue(coat.Shape.Uid, out var current);
                    offsets[coat.Shape.Uid] = current + new Vector3(move, 0);
                    break;
                }
            }
            ClearPropEdges(offsets, _outerwear, _outerwearEdges, nearestFirst: true, allLimits: true);
            PlaceOrderedPiles(_outerwear, offsets, false, supportsFirst: true);
        }
        SettleDroppedUniforms(offsets);
        if (_smallGoods.Any(s => s.Primary))
        {
            // Co-located stock artwork. Rest the PDA on the jack handle, the
            // clear tabletop beside the screwdriver, or the raised fax lid.
            static bool PdaHost(SheetContact s) => s.ModelId is "CMU3DMapSundryRMCMaintenanceJack" or
                "CMU3DHandCMScrewdriverCloud" or "CMU3DFaxMachine";
            var activeHosts = new HashSet<EntityUid>();
            foreach (var pda in _smallGoods)
            {
                if (pda.ModelId != "CMU3DMapSmallGoodsPassengerPDA" || Math.Abs(pda.Shape.Yaw) > .0001f)
                    continue;
                var peers = _smallGoods.Where(s => PdaHost(s) && s.Parent == pda.Parent &&
                    Math.Abs(s.Shape.Yaw) < .0001f &&
                    Vector2.DistanceSquared(s.Shape.Position, pda.Shape.Position) < .00000001f).ToArray();
                if (peers.Length != 1)
                    continue;
                activeHosts.Add(peers[0].Shape.Uid);
                var shift = peers[0].ModelId switch
                {
                    "CMU3DMapSundryRMCMaintenanceJack" => new Vector2(-1, -4),
                    "CMU3DHandCMScrewdriverCloud" => new Vector2(-12, 6),
                    _ => new Vector2(0, 6),
                };
                offsets.TryGetValue(pda.Shape.Uid, out var prior);
                offsets[pda.Shape.Uid] = new Vector3(shift / 32, prior.Z);
            }
            _smallGoods.RemoveAll(s => PdaHost(s) && !activeHosts.Contains(s.Shape.Uid));
            SeparateSupplyStacks(offsets, small: true);
            var unshifted = _smallGoods.ToArray();
            ClearPropEdges(offsets, _smallGoods, _smallGoodsEdges, nearestFirst: true);
            // Support positions follow the earlier clothing pass. Reconstruct all
            // positions from the unshifted contact and the final planar offset.
            for (var i = 0; i < _smallGoods.Count; i++)
            {
                var host = unshifted[i];
                if (!offsets.TryGetValue(host.Shape.Uid, out var move))
                    continue;
                var position = host.Shape.Position + new Vector2(move.X, move.Y);
                _smallGoods[i] = host with { Shape = host.Shape with { Position = position } };
            }
            _smallGoods.RemoveAll(s => s.ModelId == "CMU3DPrisonTable");
            PlaceOrderedPiles(_smallGoods, offsets, false, supportsFirst: true);
            PlaceMedicalRackStock(unshifted, offsets);
        }
        if (_portableTanks.Count > 1)
            PlaceOrderedPiles(_portableTanks, offsets, false, supportsFirst: true);
        // CMU14 - colony drink stock.
        if (_canStock.Any(s => s.Primary))
            ArrangeCanStock(offsets);
        if (_sweetStock.Any(s => s.Primary))
            SeatDroppedFood(offsets);
        if (_carpetSeats.Count > 1)
            PlaceOrderedPiles(_carpetSeats, offsets, false, supportsFirst: true, gap: 0);
        foreach (var bed in _droppedToys)
        {
            if (bed.ModelId is not ("CMU3DMapStationBed" or "CMU3DRMCBedBunkBlue"))
                continue;
            foreach (var toy in _droppedToys)
            {
                if (!toy.Primary || toy.Parent != bed.Parent)
                    continue;
                var delta = bed.Shape.Position - toy.Shape.Position;
                Vector2 local;
                if (bed.ModelId == "CMU3DMapStationBed" && delta == Vector2.Zero &&
                    toy.ModelId is "CMU3DMapToyCMPlushieBase" or "CMU3DMapToyPlushieAtmosian")
                    local = new(-.096f, -.12f);
                else if (bed.ModelId == "CMU3DRMCBedBunkBlue" && toy.ModelId == "CMU3DMapToyPlushieMoth" && delta.Length() < .36f)
                    local = new(-.09f, .015625f);
                else
                    continue;
                offsets.TryGetValue(toy.Shape.Uid, out var previous);
                offsets[toy.Shape.Uid] = new(delta + CMU3DSpriteAppearance.RotateOffset(local, bed.Shape.Yaw), previous.Z);
            }
        }
        if (_toyWalls.Count > 0)
            ClearPropEdges(offsets, _droppedToys.Where(p => p.Primary).ToList(), _toyWalls, nearestFirst: true);
        if (_droppedToys.Count > 1)
            PlaceOrderedPiles(_droppedToys, offsets, false, supportsFirst: true);
        if (_workshopWalls.Count > 0)
            ClearPropEdges(offsets, _workshopTools.Where(p => p.Primary).ToList(), _workshopWalls, nearestFirst: true);
        if (_workshopTools.Count > 1)
            PlaceOrderedPiles(_workshopTools, offsets, false, supportsFirst: true);
        if (_handwearWalls.Count > 0)
            ClearPropEdges(offsets, _handwearPiles.Where(p => p.Primary).ToList(), _handwearWalls, nearestFirst: true);
        if (_handwearPiles.Count > 1)
            PlaceOrderedPiles(_handwearPiles, offsets, false, supportsFirst: true);
        if (_periodicalStock.Any(item => item.Primary))
        {
            ClearPropEdges(offsets, _periodicalStock, _periodicalEdges, nearestFirst: true);
            PlaceOrderedPiles(_periodicalStock, offsets, false, supportsFirst: true);
        }
        if (_engineeringStock.Any(item => item.Primary))
        {
            ClearPropEdges(offsets, _engineeringStock, _engineeringEdges, nearestFirst: true);
            // Resolve the upper layers of a shared toolkit pile against each other.
            var kits = _engineeringStock.Where(s => s.ModelId == "CMU3DMapEngineeringStockRMCEngineerKit")
                .Select(s => (s.Parent, s.Shape.Position)).ToHashSet();
            kits.IntersectWith(_engineeringStock.Where(s => s.ModelId == "CMU3DStorageRack")
                .Select(s => (s.Parent, s.Shape.Position)));
            var pile = _engineeringStock.ToList();
            for (var i = 0; i < pile.Count; i++)
            {
                var peer = pile[i];
                if (peer.ModelId is not ("CMU3DMapSheetCardboard" or "CMU3DElectricalToolbox" or "CMU3DMapSmallCaseCMPillCanister") ||
                    !kits.Contains((peer.Parent, peer.Shape.Position)))
                    continue;
                // The separate case-on-toolbox pass has already run.
                offsets.TryGetValue(peer.Shape.Uid, out var oldOffset);
                oldOffset.Z = 0;
                offsets[peer.Shape.Uid] = oldOffset;
                pile[i] = peer with { Primary = true };
            }
            PlaceOrderedPiles(pile, offsets, false, supportsFirst: true);
        }
        PlaceProcessorEquipment(offsets);
        PlaceDialysis(offsets);
        PlaceTrainingSets(offsets);
    }

    private void PlaceProcessorEquipment(Dictionary<EntityUid, Vector3> offsets)
    {
        if (_processorContacts.Count < 2)
            return;

        foreach (var host in _processorContacts)
        {
            if (host.ModelId != "CMU3DMapProduceProcessor")
                continue;

            foreach (var rod in _processorContacts)
            {
                if (rod.ModelId != "CMU3DFishingRodNaturalFinalCloud" || rod.Parent != host.Parent ||
                    rod.Shape.Position != host.Shape.Position)
                    continue;

                // The rod rests across the ribs and rear return, just below the highest edge.
                offsets.TryGetValue(rod.Shape.Uid, out var lift);
                lift.Z = Math.Max(lift.Z, host.Shape.Parts.Max(p => p.Max.Z) - .0325f);
                offsets[rod.Shape.Uid] = lift;
            }
        }
    }

    private void PlaceDialysis(Dictionary<EntityUid, Vector3> offsets)
    {
        const string machine = "CMU3DMapDialysis";
        if (!_dialysisSets.Any(e => e.ModelId == machine))
            return;
        // Display coordinates are camera-relative. Only the original grid cell
        // is stable as the observer moves across the room.
        foreach (var group in _dialysisSets.GroupBy(e =>
                 {
                     var point = Transform(e.Shape.Uid).LocalPosition;
                     return (e.Parent, X: MathF.Floor(point.X), Y: MathF.Floor(point.Y));
                 }))
        {
            var units = group.Where(e => e.ModelId == machine)
                .OrderBy(e => FlowerSortOrder(e.Shape.Uid, e.Sprite)).ToArray();
            if (units.Length == 0)
                continue;
            var unit = units[0].Shape;
            var height = offsets.GetValueOrDefault(unit.Uid).Z;
            if (height <= 0)
                continue;
            IEnumerable<SheetContact> Peers(string id) => group.Where(entry => entry.ModelId == id);
            if (units.Length == 2 && Peers("CMU3DAlmayerTable").Any() && Peers("CMU3DPortableDefibrillator").Any())
            {
                var anchor = Peers("CMU3DAlmayerTable").First().Shape.Position - new Vector2(0, .28125f);
                foreach (var row in units)
                {
                    offsets[row.Shape.Uid] = new(anchor - row.Shape.Position, height);
                    height += row.Shape.Parts.Max(p => p.Max.Z) + .002f;
                }
            }
            else if (units.Length == 1 && Peers("CMU3DSteelTable").Any())
            {
                var table = Peers("CMU3DSteelTable").First().Shape;
                offsets[unit.Uid] = new(table.Position - unit.Position, height);
            }
            else if (units.Length == 1 && Peers("CMU3DMapGaugeCMMiniTank").Count() == 2 &&
                     Peers("CMU3DMapEyewearRMCGlassesReagentHUDGlasses").Count() == 2)
            {
                var top = Peers("CMU3DMapEyewearRMCGlassesReagentHUDGlasses").Max(e =>
                    offsets.GetValueOrDefault(e.Shape.Uid).Z + e.Shape.Parts.Max(p => p.Max.Z));
                if (top >= height)
                    offsets[unit.Uid] = new(.15625f, -.125f, top + .002f);
            }
            else if (units.Length == 1 && Peers("CMU3DRMCRecharger").Count() == 1 &&
                     Peers("CMU3DMapSurgeryToolCMBoneGel").Count() == 1)
            {
                offsets[Peers("CMU3DRMCRecharger").First().Shape.Uid] = new(0, .3125f, height);
                offsets[unit.Uid] = new(0, -.28125f, height);
                offsets[Peers("CMU3DMapSurgeryToolCMBoneGel").First().Shape.Uid] =
                    new(0, -.1875f, height + unit.Parts.Max(p => p.Max.Z) + .002f);
            }
        }
    }

    private void PlaceTrainingSets(Dictionary<EntityUid, Vector3> offsets)
    {
        const string dummy = "CMU3DMapCPRDummy";
        const string lamp = "CMU3DEmptyLightReplacerCloud";
        const string box = "CMU3DRMCBoxBodyBag";
        const string stand = "CMU3DMapFoldedIV";
        if (!_trainingSets.Any(e => e.ModelId is dummy or stand))
            return;
        foreach (var group in _trainingSets.GroupBy(e => (e.Parent, e.Shape.Position)))
        {
            var folded = group.All(e => e.ModelId == stand);
            var molds = group.Where(e => e.ModelId == (folded ? stand : dummy)).ToArray();
            if (molds.Length == 0 || group.Count() < 2)
                continue;
            var mixed = group.Count(e => e.ModelId == lamp) == 1 && group.Any(e => e.ModelId == box);
            if (!mixed && molds.Length != group.Count())
                continue;
            var height = molds.Min(e => offsets.GetValueOrDefault(e.Shape.Uid).Z);
            if (mixed && height <= 0)
                continue;
            var tops = new Dictionary<string, float>();
            foreach (var item in group.OrderBy(e => FlowerSortOrder(e.Shape.Uid, e.Sprite)))
            {
                var id = item.ModelId!;
                var shift = !mixed ? Vector2.Zero : id switch
                {
                    dummy => new Vector2(-.25f, 0),
                    lamp => new Vector2(.21875f, -.25f),
                    _ => new Vector2(.21875f, .125f),
                };
                var z = tops.GetValueOrDefault(id, height);
                offsets[item.Shape.Uid] = new(shift, z);
                tops[id] = z + item.Shape.Parts.Max(p => p.Max.Z) + .002f;
            }
        }
    }

    private void SeatContainers(Dictionary<EntityUid, Vector3> offsets, List<SheetContact> stock, List<SheetContact> edges, bool meals = false)
    {
        if (stock.Any(item => item.Primary))
        {
            // Match the saved display order and keep already seated containers fixed.
            foreach (var index in Enumerable.Range(0, stock.Count).Where(i => stock[i].Primary)
                         .OrderBy(i => stock[i].ModelId?.EndsWith("FoodSaladCaesar", StringComparison.Ordinal) == true)
                         .ThenBy(i => stock[i].ModelId, StringComparer.Ordinal)
                         .ThenByDescending(i => stock[i].Shape.Position.X)
                         .ThenBy(i => stock[i].Shape.Position.Y))
            {
                var one = new List<SheetContact>(1) { stock[index] };
                ClearPropEdges(offsets, one, edges, nearestFirst: true);
                if (one[0].ModelId == "CMU3DMapStationFoodFoodBowlBigTrash" && one[0].Shape.Yaw == 0 &&
                    one[0].Shape.Position != stock[index].Shape.Position)
                {
                    foreach (var pile in stock)
                    {
                        if (pile.Parent != one[0].Parent || pile.ModelId != "CMU3DDecorFloorTrashbags6")
                            continue;
                        var delta = pile.Shape.Position - one[0].Shape.Position;
                        if (Math.Max(Math.Abs(delta.X), Math.Abs(delta.Y)) >= .25f)
                            continue;
                        var shift = delta + new Vector2(0, 3f / 32);
                        offsets[one[0].Shape.Uid] += new Vector3(shift, 0);
                        one[0] = one[0] with { Shape = one[0].Shape with { Position = one[0].Shape.Position + shift } };
                        break;
                    }
                }
                if (!meals || one[0].ModelId?.StartsWith("CMU3DMapStationFoodFoodSoup", StringComparison.Ordinal) == true ||
                    one[0].ModelId?.StartsWith("CMU3DMapStationFoodFoodSalad", StringComparison.Ordinal) == true)
                    edges.Add(one[0]);
                stock[index] = one[0];
            }
            PlaceOrderedPiles(stock, offsets, false, supportsFirst: true);
        }
    }

    // Match the portable renderer's same-grid edge clearance before computing heights.
    private void ClearCoffeeEdges(Dictionary<EntityUid, Vector3> offsets)
    {
        for (var i = 0; i < _coffeeMugs.Count; i++)
        {
            var item = _coffeeMugs[i];
            if (!item.Primary || Math.Abs(item.Shape.Yaw) >= .0001f)
                continue;
            offsets.TryGetValue(item.Shape.Uid, out var current);
            var offset = current;
            foreach (var edge in _coffeeEdges)
            {
                var delta = edge.Shape.Position - item.Shape.Position;
                if (edge.Parent != item.Parent || Math.Abs(edge.Shape.Yaw) >= .0001f ||
                    Math.Abs(delta.X) > 1 || Math.Abs(delta.Y) > 1)
                    continue;
                var above = edge.ModelId is "CMU3DMetalAlmayerStructuralWall" or
            "CMU3DCameraTerminalEast" or
            "CMU3DDrinkMugOneDrinksExtraCloud" ||
                    edge.ModelId == "CMU3DRMCCoffeeCupFilledDrinksExtraCloud" && delta.Y > Math.Abs(delta.X);
                if ((above ? delta.Y : delta.X) <= .1f)
                    continue;
                offsets.TryGetValue(edge.Shape.Uid, out var other);
                foreach (var a in item.Shape.Parts)
                foreach (var b in edge.Shape.Parts)
                {
                    if (offset.Z + a.Min.Z >= other.Z + b.Max.Z || offset.Z + a.Max.Z <= other.Z + b.Min.Z)
                        continue;
                    if (above && a.Min.X < delta.X + b.Max.X && a.Max.X > delta.X + b.Min.X)
                        offset.Y = Math.Min(offset.Y, delta.Y + b.Min.Y - a.Max.Y - .002f);
                    if (!above && a.Min.Y < delta.Y + b.Max.Y && a.Max.Y > delta.Y + b.Min.Y)
                        offset.X = Math.Min(offset.X, delta.X + b.Min.X - a.Max.X - .002f);
                }
            }
            if (offset == current)
                continue;
            offsets[item.Shape.Uid] = offset;
            var move = new Vector2(offset.X - current.X, offset.Y - current.Y);
            _coffeeMugs[i] = item with { Shape = item.Shape with { Position = item.Shape.Position + move } };
        }
    }

    private void ClearCylinderEdges(Dictionary<EntityUid, Vector3> offsets)
    {
        const string bottle = "CMU3DEmptyLightReplacerCloud";
        // Test the bottle against the corrected position after clearing the walls.
        var edges = _cylinderEdges.OrderBy(edge => edge.ModelId == bottle).ToArray();
        for (var i = 0; i < _medicalCylinders.Count; i++)
        {
            var item = _medicalCylinders[i];
            if (!item.Primary || Math.Abs(item.Shape.Yaw) >= .0001f)
                continue;
            offsets.TryGetValue(item.Shape.Uid, out var current);
            var offset = current;
            foreach (var edge in edges)
            {
                var delta = edge.Shape.Position - item.Shape.Position;
                var west = edge.ModelId is "CMU3DHybrisaMedicalWall" or "CMU3DSolarisReinforcedStructuralWall";
                var south = edge.ModelId == bottle;
                if (edge.Parent != item.Parent || Math.Abs(edge.Shape.Yaw) >= .0001f ||
                    Math.Abs(delta.X) > 1 || Math.Abs(delta.Y) > 1 ||
                    (west ? delta.X >= 0 : south ? delta.Y >= 0 : delta.Y <= 0))
                    continue;
                offsets.TryGetValue(edge.Shape.Uid, out var other);
                foreach (var a in item.Shape.Parts)
                foreach (var b in edge.Shape.Parts)
                {
                    if (offset.Z + a.Min.Z >= other.Z + b.Max.Z || offset.Z + a.Max.Z <= other.Z + b.Min.Z)
                        continue;
                    if (west && a.Min.Y < delta.Y + b.Max.Y && a.Max.Y > delta.Y + b.Min.Y)
                        offset.X = Math.Max(offset.X, delta.X + Math.Max(.5f, b.Max.X) - a.Min.X + .002f);
                    if (west || offset.X + a.Min.X >= delta.X + b.Max.X || offset.X + a.Max.X <= delta.X + b.Min.X)
                        continue;
                    offset.Y = south
                        ? Math.Max(offset.Y, delta.Y + b.Max.Y - a.Min.Y + .002f)
                        : Math.Min(offset.Y, delta.Y + Math.Min(-.5f, b.Min.Y) - a.Max.Y - .002f);
                }
            }
            if (offset == current)
                continue;
            offsets[item.Shape.Uid] = offset;
            var move = new Vector2(offset.X - current.X, offset.Y - current.Y);
            _medicalCylinders[i] = item with { Shape = item.Shape with { Position = item.Shape.Position + move } };
        }
    }

    private void ClearPackWheels(Dictionary<EntityUid, Vector3> offsets)
    {
        for (var i = 0; i < _emptyPacks.Count; i++)
        {
            var pack = _emptyPacks[i];
            if (!pack.Primary || offsets.TryGetValue(pack.Shape.Uid, out var current) && current.Z > 0)
                continue;
            foreach (var edge in _packWheels)
            {
                if (edge.Parent != pack.Parent || Math.Abs(edge.Shape.Yaw) >= .0001f)
                    continue;
                var delta = pack.Shape.Position - edge.Shape.Position;
                Vector2 move;
                if (edge.ModelId == "CMU3DIVStand" && Math.Abs(delta.X) < .0001f &&
                    Math.Abs(delta.Y) < .0001f && Math.Abs(pack.Shape.Yaw) < .0001f)
                {
                    // The loose pack is not the stand's attached bag. Clear the
                    // two caster spokes with its 7px half-width and 11px ports.
                    move = new(.038f + 7f / 32 + .002f, .023f + 11f / 32 + .002f);
                }
                else if (edge.ModelId == "CMU3DInteriorCMRollerBedAlternate" &&
                         Math.Abs(Math.Abs(pack.Shape.Yaw) - MathF.PI) < .0001f &&
                         Math.Abs(delta.X - .4f) < .038f && delta.Y > .25f && delta.Y < .244f + 10f / 32 + .002f)
                {
                    move = new(0, .244f + 10f / 32 + .002f - delta.Y);
                }
                else
                    continue;
                offsets[pack.Shape.Uid] = new Vector3(move, 0);
                _emptyPacks[i] = pack with { Shape = pack.Shape with { Position = pack.Shape.Position + move } };
                break;
            }
        }
    }

    private void SeparateColonyCones(Dictionary<EntityUid, Vector3> offsets)
    {
        // Fit close matching cones on the same grid. Keep the simulation transforms intact.
        foreach (var item in _colonyCones)
        {
            var pos = item.Shape.Position;
            SheetContact? peer = null;
            foreach (var other in _colonyCones)
            {
                var dy = Math.Abs(other.Shape.Position.Y - pos.Y);
                if (item.Parent != other.Parent || item.ModelId != other.ModelId ||
                    other.Shape.Position.X != pos.X || dy == 0 || dy > .125f)
                    continue;
                if (peer != null)
                {
                    peer = null;
                    break;
                }
                peer = other;
            }

            if (peer is not { } adjacent)
                continue;
            var cy = (pos.Y + adjacent.Shape.Position.Y) / 2;
            var half = pos.Y > cy ? .127f : -.127f;
            var target = new Vector2(pos.X, cy + half);
            foreach (var other in _colonyCones)
            {
                if (item.Parent != other.Parent || other.Shape.Uid == item.Shape.Uid ||
                    other.Shape.Uid == adjacent.Shape.Uid || Math.Abs(other.Shape.Position.X - pos.X) >= .25f ||
                    Math.Abs(other.Shape.Position.Y - cy) >= .39f)
                    continue;
                var tile = MathF.Floor(pos.X);
                target = new Vector2(tile + Math.Clamp(pos.X - tile, .265625f, .734375f) + half, cy);
                break;
            }

            offsets.TryGetValue(item.Shape.Uid, out var current);
            offsets[item.Shape.Uid] = current + new Vector3(target - pos, 0);
        }
    }

    private void SeparateCanRows(Dictionary<EntityUid, Vector3> offsets)
    {
        const float pitch = 9f / 32 + .002f;
        // Keep all six original positions available while fitting each row.
        var cans = _drinkCans.Where(v => v.Primary && Math.Abs(v.Shape.Yaw) < .0001f).ToArray();
        if (cans.Length < 6)
            return;
        for (var i = 0; i < _drinkCans.Count; i++)
        {
            var item = _drinkCans[i];
            if (!item.Primary || Math.Abs(item.Shape.Yaw) >= .0001f)
                continue;
            var pos = item.Shape.Position;
            var group = cans.Where(v => v.Parent == item.Parent && v.ModelId == item.ModelId &&
                Math.Abs(v.Shape.Position.X - pos.X) < .7f && Math.Abs(v.Shape.Position.Y - pos.Y) < .43f)
                .Select(v => v.Shape.Position).OrderBy(p => p.Y).ToArray();
            if (group.Length != 6 || group.Max(p => p.X) - group.Min(p => p.X) >= .7f ||
                group[5].Y - group[0].Y >= .43f || group[2].Y - group[0].Y > .05f ||
                group[5].Y - group[3].Y > .05f || group[3].Y - group[2].Y < .12f)
                continue;
            var upper = pos.Y >= group[3].Y;
            var row = group.Skip(upper ? 3 : 0).Take(3).Select(p => p.X).OrderBy(x => x).ToArray();
            if (Math.Min(row[1] - row[0], row[2] - row[1]) < .10f)
                continue;
            var cx = row.Average();
            var cy = group.Average(p => p.Y);
            foreach (var table in _drinkCans)
            {
                var center = table.Shape.Position;
                if (table.Parent != item.Parent || table.ModelId is not ("CMU3DPoorWoodTable" or "CMU3DStorageRack") ||
                    Math.Abs(center.X - cx) >= .5f || Math.Abs(center.Y - cy) >= .5f)
                    continue;
                (cx,cy) = (center.X,center.Y);
                break;
            }
            var spacing = group.Skip(3).Average(p => p.Y) - group.Take(3).Average(p => p.Y);
            var gap = item.ModelId == "CMU3DMapDrinkCanDrinkGrapeCan" ? .252f : Math.Max(pitch, spacing);
            var target = new Vector2(cx + (Array.IndexOf(row, pos.X) - 1) * Math.Max(pitch, (row[2] - row[0]) / 2),
                cy + (upper ? .5f : -.5f) * gap);
            offsets.TryGetValue(item.Shape.Uid, out var current);
            offsets[item.Shape.Uid] = new Vector3(target - pos, current.Z);
            _drinkCans[i] = item with { Shape = item.Shape with { Position = target } };
        }
    }

    private void ClearBeltEdges(Dictionary<EntityUid, Vector3> offsets)
    {
        for (var i = 0; i < _beltItems.Count; i++)
        {
            var item = _beltItems[i];
            if (!item.Primary || Math.Abs(item.Shape.Yaw) > .0001f)
                continue;
            var left = item.Shape.Parts.Min(p => p.Min.X);
            var right = item.Shape.Parts.Max(p => p.Max.X);
            var bottom = item.Shape.Parts.Min(p => p.Min.Y);
            offsets.TryGetValue(item.Shape.Uid, out var current);
            var offset = current;
            foreach (var edge in _beltEdges)
            {
                var delta = edge.Shape.Position - item.Shape.Position;
                if (edge.Parent != item.Parent || Math.Abs(delta.X) > 1.15f || Math.Abs(delta.Y) > .75f)
                    continue;
                if (edge.ModelId == "CMU3DMapRMCSeatWhite")
                {
                    if (Math.Abs(delta.X) < .5f && delta.Y is > -.7f and < -.4f)
                        offset.Y = Math.Max(offset.Y, delta.Y + edge.Shape.Parts.Max(p => p.Max.Y) - bottom + .002f);
                }
                else if (Math.Abs(delta.Y) < .5f)
                {
                    if (delta.X > .85f)
                        offset.X = Math.Min(offset.X, delta.X + edge.Shape.Parts.Min(p => p.Min.X) - right - .002f);
                    else if (delta.X < -.85f)
                        offset.X = Math.Max(offset.X, delta.X + edge.Shape.Parts.Max(p => p.Max.X) - left + .002f);
                }
            }
            if (current == offset)
                continue;
            offsets[item.Shape.Uid] = offset;
            var move = new Vector2(offset.X - current.X, offset.Y - current.Y);
            _beltItems[i] = item with { Shape = item.Shape with { Position = item.Shape.Position + move } };
        }
    }

    private static readonly Vector2[] SmallGoodsSteps =
        (from x in Enumerable.Range(-10, 21)
         from y in Enumerable.Range(-10, 21)
         let distance = x * x + y * y
         where distance is > 0 and <= 100
         orderby distance, x, y
         select new Vector2(x, y) / 32).ToArray();

    private void PlaceMedicalRackStock(SheetContact[] goods, Dictionary<EntityUid, Vector3> offsets)
    {
        static (EntityUid, float, float) Cell(SheetContact item) =>
            (item.Parent, MathF.Floor(item.Shape.Position.X), MathF.Floor(item.Shape.Position.Y));

        var items = goods.Where(s => s.ModelId is ("CMU3DMapSmallGoodsCMHypospray" or
                "CMU3DMapSmallGoodsCMHyposprayWithVial") && Math.Abs(s.Shape.Yaw) < .0001f).ToArray();
        if (items.Length == 0)
            return;
        var tanks = _canisterGauges.Where(s => s.ModelId == "CMU3DMapGaugeCMMiniTank").Select(Cell).ToHashSet();
        foreach (var rack in goods)
        {
            if (rack.ModelId != "CMU3DStorageRack" || Math.Abs(rack.Shape.Yaw) > .0001f || !tanks.Contains(Cell(rack)))
                continue;
            var stock = items.Where(s => Cell(s) == Cell(rack))
                .OrderBy(s => offsets.TryGetValue(s.Shape.Uid, out var move) ? move.Z : 0f).ToArray();
            var shelves = rack.Shape.Parts.Where(p => p.Label == "open shelf")
                .Select(p => p.Max.Z).OrderByDescending(z => z).ToArray();
            if (stock.Length > 2 * shelves.Length)
                continue;
            // Leave the row of tanks on top and use the two lower shelf faces.
            var top = 0f;
            for (var i = 0; i < stock.Length; i++)
            {
                if (i % 2 == 0)
                    top = shelves[i / 2];
                var shape = stock[i].Shape;
                var delta = rack.Shape.Position - shape.Position + new Vector2(0, .075f);
                offsets[shape.Uid] = new Vector3(delta, top + .002f);
                top += .002f + shape.Parts.Max(p => p.Max.Z);
            }
        }
    }

    private void SeparateSupplyStacks(Dictionary<EntityUid, Vector3> offsets, bool small = false)
    {
        var supplies = small ? _smallGoods : _supplyStacks;
        foreach (var item in supplies.OrderBy(s => s.Shape.Position.X).ThenBy(s => s.Shape.Position.Y))
        {
            if (small && (Math.Abs(item.Shape.Yaw) >= .0001f ||
                item.ModelId is not ("CMU3DMapSmallGoodsSunglasses" or "CMU3DMapSmallGoodsShipKey" or
                    "CMU3DMapSmallGoodsColonyKey" or "CMU3DMapSmallGoodsWeYaKey" or
                    "CMU3DMapSmallGoodsZipTie" or "CMU3DMapSmallGoodsUnlitRoll" or
                    "CMU3DMapSmallGoodsCMHypospray" or "CMU3DMapSmallGoodsCMHyposprayWithVial")))
                continue;
            if (!item.Primary)
                continue;
            offsets.TryGetValue(item.Shape.Uid, out var offset);
            var origin = new Vector3(item.Shape.Position, 0) + offset;
            // This full pile of fabric bears on the highest planks. The
            // lower-Y fabric draws over them at the saved table position.
            if (!small && item.ModelId == "CMU3DMapSupplyMaterialDurathread" &&
                Math.Abs(item.Shape.Parts.Max(p => p.Max.Z) - .136f) < .0001f)
            {
                var supported = false;
                foreach (var wood in supplies)
                {
                    if (wood.ModelId != "CMU3DMapSupplyMaterialWoodPlank" || wood.Parent != item.Parent)
                        continue;
                    offsets.TryGetValue(wood.Shape.Uid, out var baseOffset);
                    var delta = origin - new Vector3(wood.Shape.Position, 0) - baseOffset;
                    if (Vector3.Distance(delta, new Vector3(.09027f, -.402778f, 0)) >= .0001f)
                        continue;
                    var top = wood.Shape.Parts.Max(p => p.Max.Z);
                    if (Math.Abs(top - .178f) >= .0001f)
                        continue;
                    offsets[item.Shape.Uid] = new Vector3(offset.X, offset.Y, baseOffset.Z + top + .002f);
                    supported = true;
                    break;
                }
                if (supported)
                    continue;
            }
            var limits = new List<(Vector2 Min, Vector2 Max)>();
            foreach (var peer in supplies)
            {
                if (peer.ModelId == "CMU3DMapSupplyMaterialWoodPlank")
                    continue;
                var earlierTie = item.ModelId == "CMU3DMapSmallGoodsZipTie" && peer.ModelId == item.ModelId &&
                                 (peer.Shape.Position.X < item.Shape.Position.X ||
                                  peer.Shape.Position.X == item.Shape.Position.X && peer.Shape.Position.Y < item.Shape.Position.Y);
                var turns = small && peer.ModelId == "CMU3DSteelTable"
                    ? (int) MathF.Round(peer.Shape.Yaw / (MathF.PI / 2)) : 0;
                if (small && (Math.Abs(peer.Shape.Yaw - turns * (MathF.PI / 2)) >= .0001f ||
                    !earlierTie &&
                    peer.ModelId is not ("CMU3DBareClipboard" or "CMU3DCMPenClickyInheritedMiscCloud" or
                        "CMU3DMapDropCMFlare" or "CMU3DHandRMCRadioHandheldColonyOffCloud" or "CMU3DPaperSheet" or
                        "CMU3DRMCSpaceCash100" or "CMU3DSteelTable" or "CMU3DRequisitionDesk" or "CMU3DPrisonTable")))
                    continue;
                if (peer.Primary && !earlierTie || peer.Parent != item.Parent ||
                    Vector2.DistanceSquared(peer.Shape.Position, item.Shape.Position) >= 1.25f * 1.25f)
                    continue;
                offsets.TryGetValue(peer.Shape.Uid, out var peerOffset);
                var delta = new Vector3(peer.Shape.Position, 0) + peerOffset - origin;
                foreach (var part in item.Shape.Parts)
                {
                    // Relief sits fully inside the base footprint.
                    if (part.Label.StartsWith("Facet ", StringComparison.Ordinal))
                        continue;
                    foreach (var edge in peer.Shape.Parts)
                    {
                        if (edge.Label.StartsWith("Facet ", StringComparison.Ordinal) ||
                            small && peer.ModelId == "CMU3DPrisonTable" && edge.Label != "corner rivet" ||
                            small && peer.ModelId == "CMU3DRequisitionDesk" && !edge.Label.EndsWith("border rivet", StringComparison.Ordinal) ||
                            small && peer.ModelId == "CMU3DSteelTable" && edge.Label != "worn surface scratch" ||
                            (!small || Math.Abs(edge.Min.Z + delta.Z - part.Min.Z) >= .9f) &&
                            (edge.Min.Z + delta.Z >= part.Max.Z || part.Min.Z >= edge.Max.Z + delta.Z))
                            continue;
                        var min = edge.Min;
                        var max = edge.Max;
                        for (var turn = 0; turn < (turns & 3); turn++)
                            (min, max) = (new Vector3(-max.Y, min.X, min.Z), new Vector3(-min.Y, max.X, max.Z));
                        var lo = min + delta - part.Max;
                        var hi = max + delta - part.Min;
                        limits.Add((new(lo.X - .001f, lo.Y - .001f), new(hi.X + .001f, hi.Y + .001f)));
                    }
                }
            }

            bool Touches(Vector2 p) => limits.Any(b => b.Min.X < p.X && p.X < b.Max.X &&
                                                       b.Min.Y < p.Y && p.Y < b.Max.Y);
            if (!Touches(Vector2.Zero))
                continue;
            foreach (var step in small ? SmallGoodsSteps : CounterSteps)
            {
                if (Touches(step))
                    continue;
                offsets[item.Shape.Uid] = offset + new Vector3(step, 0);
                break;
            }
        }
    }

    private void SeparateGardenBottles(Dictionary<EntityUid, Vector3> offsets)
    {
        // Clear the empty dropper from the tray by moving the housing north
        // on the same counter. The dropper and adjacent bottles stay put.
        foreach (var machine in _gardenBottles)
        {
            if (machine.ModelId != "CMU3DMapShipGrinderLarge" || Math.Abs(machine.Shape.Yaw) > .0001f ||
                !_counterSupports.TryGetValue(machine.Shape.Uid, out var table))
                continue;
            var move = 0f;
            foreach (var other in _gardenBottles)
            {
                if (other.ModelId != "CMU3DMapShipGlassDropper" || other.Parent != machine.Parent ||
                    Math.Abs(other.Shape.Yaw) > .0001f || !_counterSupports.TryGetValue(other.Shape.Uid, out var support) ||
                    table != support)
                    continue;
                var delta = machine.Shape.Position - other.Shape.Position;
                if (Math.Abs(delta.X) < .1f && delta.Y is > .16f and < .27375f)
                    move = MathF.Max(move, MathF.Ceiling((.18f + 3f / 32f + .002f - delta.Y) * 32) / 32);
            }
            if (move > 0)
                Move(machine, new Vector3(0, move, 0));
        }
        foreach (var group in _gardenBottles.Where(b => Math.Abs(b.Shape.Yaw) <= .0001f)
                     .GroupBy(b => (b.Parent, b.ModelId)))
        {
            if (group.Key.ModelId == "CMU3DMapMedicalBottleMindbreaker")
            {
                // The saved four-across arrangement fits in two staggered
                // columns. Empty slots stay empty when a bottle is removed.
                foreach (var bottle in group)
                foreach (var shelf in _dressings)
                {
                    if (shelf.Parent != bottle.Parent || shelf.ModelId != "CMU3DStorageRack" ||
                        Math.Abs(shelf.Shape.Yaw) > .0001f)
                        continue;
                    var pivot = bottle.Shape.Position - shelf.Shape.Position;
                    var col = (int) MathF.Round(pivot.X * 8) + 1;
                    var row = (int) MathF.Round((.25f - pivot.Y) / .375f);
                    if (col is < 0 or > 3 || row is < 0 or > 1 ||
                        Vector2.Distance(pivot, new Vector2((col - 1) / 8f, .25f - .375f * row)) > .0001f)
                        continue;
                    var display = new Vector2(col < 2 ? -.16f : .192f, .186f - .124f * (2 * row + col % 2));
                    Move(bottle, new Vector3(display - pivot, 0));
                    break;
                }
                continue;
            }
            if (group.Key.ModelId == "CMU3DMapGardenChemistryBottleUnstableMutagen")
            {
                var pair = group.OrderBy(b => b.Shape.Position.Y).ToArray();
                if (pair.Length != 2)
                    continue;
                var delta = pair[1].Shape.Position - pair[0].Shape.Position;
                if (Math.Abs(delta.X) < .12f && delta.Y is > .12f and < .25f)
                {
                    var shift = new Vector3(0, (.26f - delta.Y) / 2, 0);
                    Move(pair[0], -shift);
                    Move(pair[1], shift);
                }
                continue;
            }

            if (group.Key.ModelId != "CMU3DMapGardenChemistryBottleEZNutrient")
                continue;
            foreach (var stand in _gardenSprays)
            {
                if (stand.Parent != group.Key.Parent || Math.Abs(stand.Shape.Yaw) > .0001f ||
                    stand.ModelId is not ("CMU3DStorageRack" or "CMU3DSteelTable"))
                    continue;
                var row = group.Where(b => b.Shape.Position == stand.Shape.Position)
                    .OrderBy(b => FlowerSortOrder(b.Shape.Uid, b.Sprite)).ToArray();
                if (row.Length is not (3 or 4))
                    continue;
                var rack = stand.ModelId == "CMU3DStorageRack";
                Vector2[] slots = rack
                    ? [new(-.23f, .11f), new(.03125f, .11f), new(.2925f, .11f), new(.03125f, -.11f)]
                    : [new(-.26f, .402f), new(.03125f, .402f), new(.32f, .402f)];
                for (var i = 0; i < Math.Min(slots.Length, row.Length); i++)
                {
                    offsets.TryGetValue(row[i].Shape.Uid, out var offset);
                    // Upper-deck tools leave the .578 to .920 middle bay clear.
                    Move(row[i], new Vector3(slots[i], rack ? .58f - offset.Z : 0));
                }
            }
        }

        void Move(SheetContact item, Vector3 change)
        {
            offsets.TryGetValue(item.Shape.Uid, out var current);
            offsets[item.Shape.Uid] = current + change;
        }
    }

    private void SeparateGardenSprays(Dictionary<EntityUid, Vector3> offsets)
    {
        // The two Hybrisa racks have different contents beneath the pump row.
        // Preserve saved transforms and move the rendered contact shape with each bottle.
        var groups = _gardenSprays.Where(item => Math.Abs(item.Shape.Yaw) <= .0001f)
            .GroupBy(item => (item.Parent, MathF.Floor(item.Shape.Position.X), MathF.Floor(item.Shape.Position.Y)));
        foreach (var group in groups)
        {
            var stands = group.Where(s => s.ModelId is "CMU3DStorageRack" or "CMU3DPrisonTable").ToArray();
            if (stands.Length != 1)
                continue;
            var bottles = group.Where(s => s.Primary).ToArray();
            if (bottles.Select(b => b.ModelId).Distinct().Count() != 1)
                continue;
            var stand = stands[0];
            if (bottles.Length == 2 && bottles.All(b => b.Shape.Position == stand.Shape.Position))
            {
                var cutter = group.Any(s => s.ModelId == "CMU3DHandCMWirecutterCloud");
                var left = new Vector2(-.18f, cutter ? .09375f : 0);
                var ordered = bottles.OrderBy(b => FlowerSortOrder(b.Shape.Uid, b.Sprite)).ToArray();
                Move(ordered[0], left);
                Move(ordered[1], -left);
            }
            else if (bottles.Length == 4 && bottles[0].ModelId == "CMU3DMapGardenPlantBGoneSpray" &&
                     stand.ModelId == "CMU3DStorageRack")
            {
                var boxes = group.Any(s => s.ModelId == "CMU3DRMCBoxFlashlights");
                var row = bottles.OrderBy(b => b.Shape.Position.X).ToArray();
                for (var i = 0; i < row.Length; i++)
                {
                    var slot = new Vector2(1f / 128 + (i - 1.5f) * .22f, (i % 2 == 1 ? .174f : .088f) - (boxes ? .12f : 0));
                    Move(row[i], stand.Shape.Position + slot - row[i].Shape.Position);
                }
            }
        }

        void Move(SheetContact item, Vector2 move)
        {
            var index = _gardenSprays.IndexOf(item);
            offsets.TryGetValue(item.Shape.Uid, out var current);
            offsets[item.Shape.Uid] = current + new Vector3(move, 0);
            _gardenSprays[index] = item with { Shape = item.Shape with { Position = item.Shape.Position + move } };
        }
    }

    // Same nearest-pixel search as sheet_pile_placement. A wall edge should
    // slide a loose prop inward instead of lifting it onto the roof.
    private static readonly Vector2[] CounterSteps =
        (from x in Enumerable.Range(-5, 11)
         from y in Enumerable.Range(-5, 11)
         let distance = x * x + y * y
         where distance is > 0 and <= 29
         orderby distance, x, y
         select new Vector2(x, y) / 32).ToArray();

    private void SeatDroppedSupplies(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var rack in _droppedSupplies.Where(s => s.ModelId == "CMU3DStorageRack" &&
                     MathF.Abs(s.Shape.Yaw) <= .0001f).ToArray())
        {
            var center = rack.Shape.Position;
            var groups = _droppedSupplies.Where(s => s.Primary && s.Parent == rack.Parent &&
                    MathF.Abs(s.Shape.Yaw) < .0001f && MathF.Abs(s.Shape.Position.X - center.X) < .31f &&
                    MathF.Abs(s.Shape.Position.Y - center.Y) < .35f)
                .GroupBy(s => MetaData(s.Shape.Uid).EntityPrototype?.ID).ToArray();
            foreach (var group in groups)
            {
                var row = group.OrderByDescending(s => s.Shape.Position.Y).ThenBy(s => s.Shape.Position.X).ToArray();
                Vector2[] slots;
                if (group.Key == "CMFlare" && row.Length == 5 && row.All(s => s.Shape.Position.Y > center.Y + .2f))
                {
                    slots = [new(.045f,.281f), new(.045f,.281f), new(.045f,.155f), new(.045f,.155f), new(.045f,.155f)];
                }
                else if (group.Key == "AU14DrugDealerDrugBottle" && row.Length == 8 ||
                         group.Key == "PillCanisterTricordrazine" && row.Length == 4)
                {
                    var n = row.Length / 2;
                    if (row.Count(s => s.Shape.Position.Y > center.Y) != n)
                        continue;
                    row = row.Take(n).OrderBy(s => s.Shape.Position.X)
                        .Concat(row.Skip(n).OrderBy(s => s.Shape.Position.X)).ToArray();
                    float[] xs = n == 2 ? [-.125f,.125f] : [-.2f,.025f,.25f,.25f];
                    slots = xs.Select(x => new Vector2(x,.219f)).Concat(xs.Select(x => new Vector2(x,-.095f))).ToArray();
                }
                else
                    continue;
                for (var i = 0; i < row.Length; i++)
                {
                    var item = row[i];
                    var target = center + slots[i];
                    offsets.TryGetValue(item.Shape.Uid, out var current);
                    offsets[item.Shape.Uid] = current + new Vector3(target - item.Shape.Position, 0);
                    _droppedSupplies[_droppedSupplies.IndexOf(item)] = item with { Shape = item.Shape with { Position = target } };
                }
            }
        }
    }

    private void ClearSmallCaseEdges(Dictionary<EntityUid, Vector3> offsets)
    {
        var original = _smallCases.ToArray();
        for (var i = 0; i < original.Length; i++)
        {
            var item = original[i];
            if (!item.Primary || MathF.Abs(item.Shape.Yaw) > .0001f)
                continue;
            var origin = item.Shape.Position;
            var move = Vector2.Zero;
            foreach (var host in original)
            {
                if (host.Parent != item.Parent || Vector2.DistanceSquared(origin, host.Shape.Position) >= 2)
                    continue;
                var delta = origin - host.Shape.Position;
                if (host.ModelId is ("CMU3DStorageRack" or "CMU3DSoroStorageRack") && MathF.Abs(host.Shape.Yaw) < .0001f)
                {
                    if (MathF.Abs(delta.X) > .3f || MathF.Abs(delta.Y) > .25f)
                        continue;
                    if (item.ModelId == "CMU3DMapSmallCaseCMPackFlare")
                    {
                        if (MathF.Abs(delta.X) < .0001f && MathF.Abs(delta.Y) < .0001f &&
                            (host.ModelId != "CMU3DSoroStorageRack" || item.Shape.Parts.Max(p => p.Max.Y) < .49f))
                            move = Vector2.UnitY / 32;
                    }
                    else if (item.Shape.Parts.Min(p => p.Min.X) < -.27f &&
                             delta.X is > -.125f and < -.096f && delta.Y > .18f)
                        move = Vector2.UnitX / 32;
                    else if (MetaData(item.Shape.Uid).EntityPrototype?.ID == "CMPillCanisterTricordrazine")
                    {
                        var group = original.Where(v => v.Parent == item.Parent && v.Primary &&
                                MetaData(v.Shape.Uid).EntityPrototype?.ID == "CMPillCanisterTricordrazine")
                            .Select(v => v.Shape.Position - host.Shape.Position)
                            .Where(v => MathF.Abs(v.X) < .3f && MathF.Abs(v.Y) < .25f).ToArray();
                        if (group.Length == 4 && group.Select(v => (v.X > 0, v.Y > 0)).Distinct().Count() == 4)
                            move = new Vector2(delta.X > 0 ? .22f : -.22f, delta.Y > 0 ? .06f : 0) - delta;
                    }
                    else if (delta.Y is > -.12f and < -.08f && SheetContactHeight(item, host, 0) > 0)
                        move = Vector2.UnitY * (3f / 32);
                    break;
                }
                if (host.ModelId is not ("CMU3DInteriorCMRollerBed" or "CMU3DDeskLamp") ||
                    SheetContactHeight(item, host, 0) <= 0)
                    continue;
                for (var step = 1; step <= 5; step++)
                {
                    var shift = Vector2.UnitX * (step / 32f);
                    var moved = item with { Shape = item.Shape with { Position = origin + shift } };
                    if (SheetContactHeight(moved, host, 0) > 0)
                        continue;
                    move = shift;
                    break;
                }
                break;
            }
            if (move == Vector2.Zero)
                continue;
            offsets.TryGetValue(item.Shape.Uid, out var current);
            offsets[item.Shape.Uid] = current + new Vector3(move, 0);
            _smallCases[i] = item with { Shape = item.Shape with { Position = origin + move } };
        }
    }

    private void ClearCartonEdges(Dictionary<EntityUid, Vector3> offsets)
    {
        // Match the portable 19-pixel carton against the front lip and rear wires.
        for (var i = 0; i < _printedBoxes.Count; i++)
        {
            var carton = _printedBoxes[i];
            if (!carton.Primary || carton.ModelId == "CMU3DMapPrintBoxBoxMouthSwab" ||
                MathF.Abs(carton.Shape.Yaw) > .0001f)
                continue;
            foreach (var rack in _printedBoxes)
            {
                if (rack.Parent != carton.Parent || MathF.Abs(rack.Shape.Yaw) > .0001f ||
                    rack.ModelId is not ("CMU3DStorageRack" or "CMU3DMapStationRack"))
                    continue;
                var delta = carton.Shape.Position - rack.Shape.Position;
                if (MathF.Abs(delta.X) > .1f || delta.Y < -.0001f || delta.Y >= .0575f ||
                    rack.ModelId == "CMU3DMapStationRack" && MathF.Abs(delta.Y) > .0001f)
                    continue;
                var steps = rack.ModelId == "CMU3DStorageRack" ? MathF.Ceiling((10f/32-.255f-delta.Y)*32) : -1;
                var move = Vector2.UnitY * (steps/32);
                offsets.TryGetValue(carton.Shape.Uid, out var current);
                offsets[carton.Shape.Uid] = current + new Vector3(move, 0);
                _printedBoxes[i] = carton with { Shape = carton.Shape with { Position = carton.Shape.Position + move } };
                break;
            }
        }
    }

    private void SeatBeverageBottles(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var rack in _beverageBottles.Where(s => s.ModelId == "CMU3DStorageRack" && MathF.Abs(s.Shape.Yaw) < .0001f).ToArray())
        {
            var center = rack.Shape.Position;
            var row = _beverageBottles.Where(s => s.Primary && s.Parent == rack.Parent &&
                    MathF.Abs(s.Shape.Yaw) < .0001f && MathF.Abs(s.Shape.Position.X - center.X) < .25f &&
                    MathF.Abs(s.Shape.Position.Y - center.Y) < .25f).OrderBy(s => s.Shape.Position.Y).ToArray();
            if (row.Length != 3 || row[0].Shape.Position.Y >= center.Y || row[1].Shape.Position.Y <= center.Y)
                continue;
            var item = row[0];
            var dy = row[1].Shape.Position.Y - .26f - item.Shape.Position.Y;
            if (dy >= 0)
                continue;
            offsets.TryGetValue(item.Shape.Uid, out var current);
            offsets[item.Shape.Uid] = current + Vector3.UnitY * dy;
            _beverageBottles[_beverageBottles.IndexOf(item)] = item with
            {
                Shape = item.Shape with { Position = item.Shape.Position + Vector2.UnitY * dy }
            };
        }
        foreach (var group in _beverageBottles.Where(s => s.Primary)
                     .GroupBy(s => (s.Parent, s.Shape.Position)).ToArray())
        {
            var items = group.OrderBy(s => FlowerSortOrder(s.Shape.Uid, s.Sprite)).ToArray();
            if (items.Any(v => MathF.Abs(v.Shape.Yaw) > .0001f))
                continue;
            if (items.Length != 3 && (items.Length != 1 || !_beverageBottles.Any(h =>
                h.Parent == group.Key.Parent && h.Shape.Position == group.Key.Position &&
                h.ModelId == "CMU3DMapSequoiaBeerCan")))
                continue;
            for (var i = 0; i < items.Length; i++)
            {
                var item = items[i];
                var move = Vector2.UnitX * (items.Length == 1 ? .28f : (i - 1) * .28f);
                offsets.TryGetValue(item.Shape.Uid, out var current);
                offsets[item.Shape.Uid] = current + new Vector3(move, 0);
                _beverageBottles[_beverageBottles.IndexOf(item)] = item with
                {
                    Shape = item.Shape with { Position = item.Shape.Position + move }
                };
            }
        }
    }

    private void SeatCanisterGauges(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var group in _canisterGauges.Where(s => s.Primary)
                     .GroupBy(s => (s.Parent, s.Shape.Position, s.ModelId)).ToArray())
        {
            var items = group.OrderBy(s => FlowerSortOrder(s.Shape.Uid, s.Sprite)).ToArray();
            if (items.Any(v => MathF.Abs(v.Shape.Yaw) > .0001f))
                continue;
            var center = group.Key.Position;
            var hosts = _canisterGauges.Where(h => !h.Primary && h.Parent == group.Key.Parent &&
                MathF.Abs(h.Shape.Yaw) < .0001f && MathF.Abs(h.Shape.Position.X - center.X) < .3f &&
                MathF.Abs(h.Shape.Position.Y - center.Y) < .3f).ToArray();
            Vector2[] slots;
            if (items.Length is 3 or 6 && hosts.Any(h => h.ModelId == "CMU3DStorageRack"))
            {
                center = hosts.First(h => h.ModelId == "CMU3DStorageRack").Shape.Position;
                var rows = items.Length == 6 ? new[] { .12f, -.12f } : new[] { 0f };
                slots = (from y in rows from x in new[] { -.29f, 0f, .29f }
                         select new Vector2(x + 1f/64, y)).ToArray();
            }
            else if (items.Length == 2 && hosts.Any(h => h.ModelId == "CMU3DPrisonTable"))
                slots = [new(-.16f,0), new(.16f,0)];
            else if (items.Length == 1 && hosts.Any(h => h.ModelId == "CMU3DRMCRecharger"))
                slots = [new(0,.3f)];
            else if (items.Length == 1 && hosts.Any(h => h.ModelId == "CMU3DMapRMCWeldingGoggles"))
                slots = [new(0,-.27f)];
            else
                continue;
            for (var i = 0; i < items.Length; i++)
            {
                var item = items[i];
                var target = center + slots[i];
                offsets.TryGetValue(item.Shape.Uid, out var current);
                offsets[item.Shape.Uid] = current + new Vector3(target - item.Shape.Position, 0);
                _canisterGauges[_canisterGauges.IndexOf(item)] = item with { Shape = item.Shape with { Position = target } };
            }
        }
    }

    private void PlaceNeonSigns(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var item in _neonSigns.Where(s => s.Primary))
        {
            var origin = item.Shape.Position;
            var walls = _neonSigns.Where(s => !s.Primary && s.Parent == item.Parent &&
                Vector2.DistanceSquared(s.Shape.Position, origin) <= 1.003f).ToArray();
            var metal = item.Shape.Parts.Where(p => p.Surface == null)
                .Select(p => ShopSideBounds(p, item.Shape.Yaw)).ToArray();
            if (metal.Length == 0)
                continue;

            // Centre the two-bay casino fascia above the seam, clear of the neighbouring airlock.
            var shift = 0f;
            if (item.ModelId == "CMU3DMapNeonNightCasino" &&
                walls.Any(w => Vector2.DistanceSquared(w.Shape.Position, origin) < .000001f) &&
                walls.Any(w => Vector2.DistanceSquared(w.Shape.Position, origin - Vector2.UnitX) < .000001f))
                shift = -.5f - (metal.Min(b => b.Low.X) + metal.Max(b => b.High.X)) / 2;

            var priority = 3;
            var adjustment = Vector2.Zero;
            foreach (var wall in walls)
            {
                var delta = wall.Shape.Position - origin;
                var side = MathF.Abs(MathF.Abs(delta.X) - 1) < .001f && MathF.Abs(delta.Y) < .001f;
                var centre = MathF.Abs(delta.X) < .001f && MathF.Abs(delta.Y) < .001f;
                if (!side && !centre && (MathF.Abs(delta.X) >= .001f || MathF.Abs(MathF.Abs(delta.Y) - 1) >= .001f))
                    continue;
                var rank = centre ? 0 : side ? 1 : 2;
                if (rank > priority)
                    continue;
                var positive = centre || (side ? delta.X : delta.Y) > 0;
                var distance = float.PositiveInfinity;
                foreach (var part in wall.Shape.Parts)
                {
                    var (lo, hi) = ShopSideBounds(part, wall.Shape.Yaw);
                    lo += new Vector3(delta, 0);
                    hi += new Vector3(delta, 0);
                    foreach (var (a, b) in metal)
                    {
                        if (b.Z <= lo.Z || a.Z >= hi.Z)
                            continue;
                        if (side && b.Y > lo.Y && a.Y < hi.Y)
                            distance = Math.Min(distance, positive ? lo.X - b.X - shift : a.X + shift - hi.X);
                        if (!side && b.X + shift > lo.X && a.X + shift < hi.X)
                            distance = Math.Min(distance, positive ? lo.Y - b.Y : a.Y - hi.Y);
                    }
                }
                // The two registered face prints add .002 tile to the metal on each side.
                var move = (positive ? 1 : -1) * (distance - (side ? .002f : .004f));
                if (!float.IsFinite(move) || rank == priority && MathF.Abs(move) >= adjustment.Length())
                    continue;
                priority = rank;
                adjustment = (side ? Vector2.UnitX : Vector2.UnitY) * move;
            }
            if (priority < 3)
            {
                offsets.TryGetValue(item.Shape.Uid, out var current);
                offsets[item.Shape.Uid] = current + new Vector3(adjustment + Vector2.UnitX * shift, 0);
            }
        }
    }

    private static readonly Vector2[] DessertSteps =
        (from x in Enumerable.Range(-8, 17)
         from y in Enumerable.Range(-8, 17)
         let distance = x * x + y * y
         where distance is > 0 and <= 64
         orderby distance, x, y
         select new Vector2(x, y) / 32).ToArray();

    private void SeparateCounterGoods(Dictionary<EntityUid, Vector3> offsets, List<SheetContact> goods, bool desserts)
    {
        foreach (var item in goods.Where(s => s.Primary).OrderBy(s => s.Shape.Position.Y).ToArray())
        {
            var origin = item.Shape.Position;
            var solids = goods.Where(s => s.Parent == item.Parent &&
                Vector2.DistanceSquared(origin, s.Shape.Position) < 2 &&
                (desserts
                    ? s.ModelId is "CMU3DBakedPieCherry" or "CMU3DFoldingChair" ||
                      s.ModelId == "CMU3DMapFoodCakeVanillaSlice" && item.ModelId == s.ModelId && s.Shape.Position.Y > origin.Y
                    : s.ModelId is "CMU3DStrataReinforcedStructuralWall" or "CMU3DWoodStructuralWall" or "CMU3DMapConsoleSystemsEast" ||
                 s.ModelId == "CMU3DTakeawayCoffee" && Vector2.DistanceSquared(origin, s.Shape.Position) > .04f ||
                 s.ModelId == "CMU3DMapCounterBrokenBottle" && item.ModelId == s.ModelId && s.Shape.Position.Y < origin.Y))
                .ToArray();
            bool Touches(ShopFootprint shape)
            {
                foreach (var solid in solids)
                foreach (var box in shape.Parts)
                foreach (var part in solid.Shape.Parts)
                    if (VerticalRangeOverBox(solid.Shape, part, shape, box, excludeTouch: true) is { } span &&
                        (!desserts || solid.ModelId != "CMU3DFoldingChair" || span.Y > .86f))
                        return true;
                return false;
            }

            if (!Touches(item.Shape))
                continue;
            foreach (var step in desserts ? DessertSteps : CounterSteps)
            {
                var moved = item.Shape with { Position = origin + step };
                if (Touches(moved))
                    continue;
                offsets.TryGetValue(item.Shape.Uid, out var current);
                offsets[item.Shape.Uid] = current + new Vector3(step, 0);
                goods[goods.IndexOf(item)] = item with { Shape = moved };
                break;
            }
        }
    }

    private void SeparateRackCans(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var pair in _fuelCans.Where(item => item.Primary && Math.Abs(item.Shape.Yaw) <= .0001f)
                     .GroupBy(item => (item.Parent, item.Shape.Position)))
        {
            var cans = pair.OrderBy(item => FlowerSortOrder(item.Shape.Uid, item.Sprite)).ToArray();
            if (cans.Length != 2 || cans[0].ModelId != cans[1].ModelId ||
                !_fuelCans.Any(host => host.ModelId == "CMU3DMapStationRack" && host.Parent == pair.Key.Parent &&
                    host.Shape.Position == pair.Key.Position && Math.Abs(host.Shape.Yaw) <= .0001f))
                continue;
            for (var i = 0; i < 2; i++)
            {
                var item = cans[i];
                // Keep both .212-deep bases between the front lip and the rear wire loops.
                var dy = i == 0 ? .084f : -.133f;
                var index = _fuelCans.IndexOf(item);
                offsets.TryGetValue(item.Shape.Uid, out var current);
                offsets[item.Shape.Uid] = current + Vector3.UnitY * dy;
                _fuelCans[index] = item with { Shape = item.Shape with { Position = item.Shape.Position + Vector2.UnitY * dy } };
            }
        }
    }

    private void ClearEyewearCasters(Dictionary<EntityUid, Vector3> offsets)
    {
        if (_eyewearChairs.Count == 0)
            return;
        for (var i = 0; i < _eyewearItems.Count; i++)
        {
            var item = _eyewearItems[i];
            if (item.ModelId != "CMU3DMapEyewearRMCGlassesReagentHUDGlasses")
                continue;
            offsets.TryGetValue(item.Shape.Uid, out var offset);
            bool Intersects(ShopFootprint glasses)
            {
                foreach (var chair in _eyewearChairs)
                {
                    if (chair.Parent != item.Parent || Vector2.DistanceSquared(item.Shape.Position, chair.Shape.Position) >= 1.5625f)
                        continue;
                    foreach (var part in chair.Shape.Parts)
                    foreach (var box in glasses.Parts)
                        if (VerticalRangeOverBox(chair.Shape, part, glasses, box, excludeTouch: true) is { } span &&
                            span.X < offset.Z + box.Max.Z && span.Y > offset.Z + box.Min.Z)
                            return true;
                }
                return false;
            }

            if (!Intersects(item.Shape))
                continue;
            foreach (var direction in new[] { Vector2.UnitY, -Vector2.UnitY, Vector2.UnitX, -Vector2.UnitX })
            {
                var step = direction / 64;
                var moved = item.Shape with { Position = item.Shape.Position + step };
                if (Intersects(moved))
                    continue;
                offsets[item.Shape.Uid] = offset + new Vector3(step, 0);
                _eyewearItems[i] = item with { Shape = moved };
                break;
            }
        }
    }

    private void SeparateVisorPairs(Dictionary<EntityUid, Vector3> offsets)
    {
        const string helmet = "CMU3DRiotHelmetCloud";
        const string visor = "CMU3DMapVisorsPensAU14HelmetGarbRiotVisor";
        foreach (var group in _looseGear.Where(e => e.ModelId is helmet or visor)
                     .GroupBy(e => (e.Parent, e.Shape.Position)).ToArray())
        {
            if (group.Count(e => e.ModelId == helmet) != 2 || group.Count(e => e.ModelId == visor) != 2 ||
                group.Any(e => Math.Abs(e.Shape.Yaw) > .0001f))
                continue;
            foreach (var column in group.GroupBy(e => e.ModelId))
            {
                var shift = -.236f;
                foreach (var entry in column.OrderBy(e => FlowerSortOrder(e.Shape.Uid, e.Sprite)))
                {
                    var shape = entry.Shape;
                    offsets.TryGetValue(shape.Uid, out var current);
                    offsets[shape.Uid] = current + new Vector3(shift, 0, 0);
                    _looseGear[_looseGear.IndexOf(entry)] = entry with
                    {
                        Shape = shape with { Position = shape.Position + new Vector2(shift, 0) }
                    };
                    if (entry.ModelId == visor)
                    {
                        var index = _outerwear.FindIndex(value => value.Shape.Uid == shape.Uid);
                        if (index >= 0)
                            _outerwear[index] = _outerwear[index] with
                            {
                                Shape = shape with { Position = shape.Position + new Vector2(shift, 0) }
                            };
                    }
                    shift = -shift;
                }
            }
        }
    }

    // CMU14 - colony drink stock.
    private void ArrangeCanStock(Dictionary<EntityUid, Vector3> offsets)
    {
        // A full rack holds three columns and two rows per tier. The
        // shorter Bobda cans go on top of a mixed display.
        var arranged = new HashSet<EntityUid>();
        foreach (var host in _canStock.Where(h => !h.Sheet))
        {
            var center = host.Shape.Position;
            var rack = host.ModelId == "CMU3DStorageRack";
            if (rack && Math.Abs(host.Shape.Yaw) > .0001f ||
                Math.Abs(center.X - MathF.Floor(center.X) - .5f) > .0001f ||
                Math.Abs(center.Y - MathF.Floor(center.Y) - .5f) > .0001f)
                continue;
            var group = _canStock.Where(p => p.Sheet && p.Parent == host.Parent &&
                Math.Abs(p.Shape.Yaw) < .0001f &&
                MathF.Floor(p.Shape.Position.X) == MathF.Floor(center.X) &&
                MathF.Floor(p.Shape.Position.Y) == MathF.Floor(center.Y))
                .OrderBy(p => !p.Primary).ThenByDescending(p => p.Shape.Position.Y)
                .ThenBy(p => p.Shape.Uid).ToArray();
            if (rack && group.Length is not (6 or 9 or 11 or 12 or 15) ||
                !rack && group.Length is not (3 or 6) ||
                group.Count(p => !p.Primary) != (rack && group.Length == 9 ? 3 : 0))
                continue;
            var surface = Enumerable.Repeat(rack ? .95f : .867f, 6).ToArray();
            for (var start = 0; start < group.Length; start += 3)
            {
                var row = group.Skip(start).Take(3).OrderBy(p => p.Shape.Position.X).ToArray();
                for (var col = 0; col < row.Length; col++)
                {
                    var can = row[col];
                    arranged.Add(can.Shape.Uid);
                    var slot = (start + col) % 6;
                    var x = (col - 1) * .286f + (can.Primary ? .015625f : 0f);
                    var y = rack ? (slot < 3 ? .125f : -.125f) :
                        group.Length == 6 ? (slot < 3 ? .24f : -.04f) : 0f;
                    var move = center + new Vector2(x, y) - can.Shape.Position;
                    offsets[can.Shape.Uid] = new(move, surface[slot] - (can.Primary ? 0f : .008f));
                    surface[slot] += (can.ModelId!.Contains("Bobda", StringComparison.Ordinal) ? .65625f : .5f) + .002f;
                }
            }
        }
        foreach (var sheet in _canStandContacts.Where(p => p.ModelId == "CMU3DMapSheetCardboard"))
        {
            var center = sheet.Shape.Position;
            var pair = _canStock.Where(p => p.Parent == sheet.Parent &&
                p.ModelId is ("CMU3DMapCMDrinkCanBobdaBlueDiet" or "CMU3DMapCMDrinkCanBobdaCherryDiet") &&
                Math.Abs(p.Shape.Position.X - center.X) < .52f && Math.Abs(p.Shape.Position.Y - center.Y) < .52f)
                .OrderByDescending(p => p.Shape.Position.Y).ToArray();
            if (pair.Length != 2)
                continue;
            for (var i = 0; i < 2; i++)
            {
                var drink = pair[i];
                var position = center + new Vector2(.14f, i == 0 ? .125f : -.125f);
                offsets.TryGetValue(drink.Shape.Uid, out var current);
                offsets[drink.Shape.Uid] = new(position - drink.Shape.Position, current.Z);

            }
        }
        foreach (var can in _canStock.Where(p => p.Primary && !arranged.Contains(p.Shape.Uid))
                     .OrderBy(p => p.Shape.Uid))
        {
            foreach (var table in _canStandContacts)
            {
                if (table.Parent != can.Parent || table.ModelId != "CMU3DPrisonTable")
                    continue;
                var delta = can.Shape.Position - table.Shape.Position;
                if (Math.Abs(delta.X) >= .4f || delta.Y is <= .5f or >= .56f)
                    continue;
                offsets.TryGetValue(can.Shape.Uid, out var prior);
                offsets[can.Shape.Uid] = new(0, .4f - delta.Y, prior.Z);
                break;
            }
            var single = new List<SheetContact> { can };
            ClearPropEdges(offsets, single, _canObstacles, nearestFirst: true, allLimits: true);
            var planar = offsets[can.Shape.Uid];
            var final = can with
            {
                Shape = can.Shape with { Position = can.Shape.Position + new Vector2(planar.X, planar.Y) },
                ReliefContact = true
            };
            _canObstacles.Add(final);
            _canStandContacts.Add(final);
        }
        PlaceOrderedPiles(_canStandContacts, offsets, false, supportsFirst: true);
    }

    private void SeatDroppedFood(Dictionary<EntityUid, Vector3> offsets)
    {
        const string pocket = "CMU3DMapSweetRMCFoodDonkpocket";
        const string candy = "CMU3DMapSweetCMUMREFoodTWELemonDropCandy";
        for (var i = 0; i < _sweetStock.Count; i++)
        {
            var food = _sweetStock[i];
            if (!food.Primary || food.ModelId == candy)
                continue;
            var edges = _sweetEdges.Where(e => (e.ModelId == "CMU3DMicrowave") != (food.ModelId == pocket)).ToList();
            var single = new List<SheetContact> { food };
            ClearPropEdges(offsets, single, edges, nearestFirst: true);
            _sweetStock[i] = single[0];
        }

        void Move(SheetContact food, Vector2 shift)
        {
            offsets.TryGetValue(food.Shape.Uid, out var current);
            offsets[food.Shape.Uid] = current + new Vector3(shift, 0);
            _sweetStock[_sweetStock.IndexOf(food)] = food with
            {
                Shape = food.Shape with { Position = food.Shape.Position + shift }
            };
        }

        foreach (var host in _sweetStock.Where(p => p.ModelId is "CMU3DMapStationRack" or "CMU3DSteelTable").ToArray())
        {
            var rack = host.ModelId == "CMU3DMapStationRack";
            var radius = rack ? 0f : .5f;
            var group = _sweetStock.Where(p => p.Parent == host.Parent && p.ModelId == (rack ? candy : pocket) &&
                Math.Abs(p.Shape.Yaw) < .0001f && Math.Abs(p.Shape.Position.X - host.Shape.Position.X) <= radius &&
                Math.Abs(p.Shape.Position.Y - host.Shape.Position.Y) <= radius).ToArray();
            if (rack && group.Length == 8)
            {
                var ordered = group.OrderBy(p => FlowerSortOrder(p.Shape.Uid, p.Sprite)).ToArray();
                for (var i = 0; i < ordered.Length; i++)
                    Move(ordered[i], new Vector2((i % 4 - 1.5f) * .192f, (.5f - i / 4) * .192f));
            }
            else if (!rack && group.Length == 3)
            {
                var row = group.OrderBy(p => p.Shape.Position.Y).ToArray();
                foreach (var sign in new[] { -1, 1 })
                {
                    var food = row[1 + sign];
                    var dy = Math.Abs(food.Shape.Position.Y - row[1].Shape.Position.Y);
                    Move(food, new Vector2(0, sign * Math.Max(0, .252f - dy)));
                }
            }
        }
        PlaceOrderedPiles(_sweetStock, offsets, false, supportsFirst: true);
    }

    private static void ClearPropEdges(Dictionary<EntityUid, Vector3> offsets,
        List<SheetContact> items, List<SheetContact> edges, bool nearestFirst = false, bool allLimits = false)
    {
        static (Vector2 Low, Vector2 High) Extent(ShopFootprint shape)
        {
            var low = new Vector2(float.PositiveInfinity);
            var high = new Vector2(float.NegativeInfinity);
            foreach (var part in shape.Parts)
            {
                part.Bounds(out var a, out var b);
                for (var i = 0; i < 4; i++)
                {
                    var corner = new Vector2((i & 1) == 0 ? a.X : b.X, (i & 2) == 0 ? a.Y : b.Y);
                    var point = shape.Position + CMU3DSpriteAppearance.RotateOffset(corner, shape.Yaw);
                    low = Vector2.Min(low, point);
                    high = Vector2.Max(high, point);
                }
            }
            return (low, high);
        }

        for (var i = 0; i < items.Count; i++)
        {
            var item = items[i];
            if (!item.Primary)
                continue;
            var bounds = Extent(item.Shape);
            offsets.TryGetValue(item.Shape.Uid, out var current);
            var move = new Vector2(current.X, current.Y);
            List<(Vector2 Low, Vector2 High)>? limits =
                allLimits || item.ModelId?.StartsWith("CMU3DMapStationDrink", StringComparison.Ordinal) == true ||
                item.ModelId?.StartsWith("CMU3DMapEngineeringStock", StringComparison.Ordinal) == true ||
                item.ModelId?.StartsWith("CMU3DMapPeriodical", StringComparison.Ordinal) == true ||
                item.ModelId?.StartsWith("CMU3DMapLetterhead", StringComparison.Ordinal) == true ||
                item.ModelId?.StartsWith("CMU3DMapOfficePaper", StringComparison.Ordinal) == true ||
                item.ModelId?.StartsWith("CMU3DMapStationFood", StringComparison.Ordinal) == true ? [] : null;
            IEnumerable<SheetContact> adjacent = nearestFirst
                ? edges.OrderBy(e => Vector2.DistanceSquared(e.Shape.Position, item.Shape.Position))
                : edges;
            foreach (var edge in adjacent)
            {
                var delta = edge.Shape.Position - item.Shape.Position;
                if (item.Parent != edge.Parent || Math.Abs(delta.X) > 1.25f || Math.Abs(delta.Y) > 1.25f)
                    continue;
                // Only the cup foot reaches the hem. Its rim overhangs the fabric.
                if (limits != null && item.ModelId == "CMU3DMapOuterwearClothingOuterHospitalGown" &&
                    edge.ModelId == "CMU3DMapStationDrinkDrinkTeacup")
                {
                    foreach (var hem in item.Shape.Parts)
                    {
                        if (hem.Label.EndsWith(" finish", StringComparison.Ordinal))
                            continue;
                        var cloth = Extent(item.Shape with { Parts = [hem] });
                        foreach (var foot in edge.Shape.Parts)
                        {
                            if (foot.Min.Z >= hem.Max.Z + .002f)
                                continue;
                            var cup = Extent(edge.Shape with { Parts = [foot] });
                            limits.Add((cup.Low - cloth.High - move - new Vector2(.002f),
                                        cup.High - cloth.Low - move + new Vector2(.002f)));
                        }
                    }
                    continue;
                }
                var barrier = Extent(edge.Shape);
                var lo = barrier.Low - bounds.High - move - new Vector2(.002f);
                var hi = barrier.High - bounds.Low - move + new Vector2(.002f);
                if (limits != null)
                {
                    limits.Add((lo, hi));
                    continue;
                }
                if (lo.X >= 0 || lo.Y >= 0 || hi.X <= 0 || hi.Y <= 0)
                    continue;
                var x = -lo.X <= hi.X ? lo.X : hi.X;
                var y = -lo.Y <= hi.Y ? lo.Y : hi.Y;
                move += Math.Abs(x) <= Math.Abs(y) ? new Vector2(x, 0) : new Vector2(0, y);
            }
            if (limits is { Count: > 0 })
            {
                bool Clear(Vector2 v) => limits.All(r => v.X <= r.Low.X || v.X >= r.High.X ||
                                                         v.Y <= r.Low.Y || v.Y >= r.High.Y);
                if (!Clear(Vector2.Zero))
                {
                    var xs = limits.SelectMany(r => new[] { r.Low.X, r.High.X }).Append(0f).Distinct();
                    var ys = limits.SelectMany(r => new[] { r.Low.Y, r.High.Y }).Append(0f).Distinct().ToArray();
                    move += xs.SelectMany(x => ys.Select(y => new Vector2(x, y)))
                        .Where(Clear).OrderBy(v => Math.Round(v.Length(), 4))
                        .ThenBy(v => Math.Abs(v.Y)).ThenBy(v => v.X).ThenBy(v => v.Y).FirstOrDefault();
                }
            }
            offsets[item.Shape.Uid] = new Vector3(move, current.Z);
            move -= new Vector2(current.X, current.Y);
            items[i] = item with { Shape = item.Shape with { Position = item.Shape.Position + move } };
        }
    }

    private void ClearDinerLamps(Dictionary<EntityUid, Vector3> offsets)
    {
        for (var i = 0; i < _dinerItems.Count; i++)
        {
            var item = _dinerItems[i];
            if (item.ModelId != "CMU3DMapDinerFoodPizzaMushroom" || Math.Abs(item.Shape.Yaw) > .0001f)
                continue;
            offsets.TryGetValue(item.Shape.Uid, out var current);
            var offset = current;
            foreach (var lamp in _dinerLamps)
            {
                var delta = lamp.Shape.Position - item.Shape.Position;
                if (lamp.Parent != item.Parent || Math.Abs(delta.X) > .6f || delta.Y >= 0 || delta.Y <= -.5f)
                    continue;
                foreach (var box in item.Shape.Parts)
                foreach (var part in lamp.Shape.Parts)
                {
                    if (box.Min.X < delta.X + part.Max.X && box.Max.X > delta.X + part.Min.X &&
                        part.Min.Z < box.Max.Z)
                        offset.Y = Math.Max(offset.Y, delta.Y + part.Max.Y - box.Min.Y + .002f);
                }
            }
            if (offset == current)
                continue;
            offsets[item.Shape.Uid] = offset;
            var move = new Vector2(0, offset.Y - current.Y);
            _dinerItems[i] = item with { Shape = item.Shape with { Position = item.Shape.Position + move } };
        }
    }

    private void ClearDressingEdges(Dictionary<EntityUid, Vector3> offsets)
    {
        for (var i = 0; i < _dressings.Count; i++)
        {
            var item = _dressings[i];
            var mask = item.ModelId == "CMU3DMapDressingCMMaskGasMedical";
            if ((!mask && item.ModelId != "CMU3DMapDressingCMGauze1") || Math.Abs(item.Shape.Yaw) >= .0001f)
                continue;
            offsets.TryGetValue(item.Shape.Uid, out var current);
            var offset = current;
            foreach (var edge in _dressingEdges)
            {
                var delta = edge.Shape.Position - item.Shape.Position;
                if (edge.Parent != item.Parent || Math.Abs(edge.Shape.Yaw) >= .0001f ||
                    Math.Abs(delta.X) > 1 || Math.Abs(delta.Y) > 1)
                    continue;
                if (mask ? edge.ModelId != "CMU3DEmptyLightReplacerCloud" || delta.X >= 0 || delta.Y >= 0 :
                    edge.ModelId != "CMU3DPlanetTerrainSolaris" || delta.Y <= 0)
                    continue;
                offsets.TryGetValue(edge.Shape.Uid, out var other);
                foreach (var a in item.Shape.Parts)
                foreach (var b in edge.Shape.Parts)
                {
                    if (offset.Z + a.Min.Z >= other.Z + b.Max.Z || offset.Z + a.Max.Z + (mask ? .176f : 0f) <= other.Z + b.Min.Z)
                        continue;
                    if (mask && a.Min.Y < delta.Y + b.Max.Y && a.Max.Y > delta.Y + b.Min.Y)
                        offset.X = Math.Max(offset.X, delta.X + b.Max.X - a.Min.X + .002f);
                    if (!mask && a.Min.X < delta.X + b.Max.X && a.Max.X > delta.X + b.Min.X)
                        offset.Y = Math.Min(offset.Y, delta.Y + b.Min.Y - a.Max.Y - .002f);
                }
            }
            if (offset == current)
                continue;
            offsets[item.Shape.Uid] = offset;
            var move = new Vector2(offset.X - current.X, offset.Y - current.Y);
            _dressings[i] = item with { Shape = item.Shape with { Position = item.Shape.Position + move } };
        }
    }

    private void ClearBouquetMarkers(Dictionary<EntityUid, Vector3> offsets)
    {
        for (var i = 0; i < _bouquets.Count; i++)
        {
            var item = _bouquets[i];
            if (!item.Primary || Math.Abs(Math.Sin(item.Shape.Yaw) + 1) > 1e-8)
                continue;
            var shift = 0f;
            foreach (var grave in _bouquets)
            {
                if (grave.Primary || grave.Parent != item.Parent || Math.Abs(grave.Shape.Yaw) >= .0001f)
                    continue;
                var delta = grave.Shape.Position - item.Shape.Position;
                if (Math.Abs(delta.X) >= .25f || delta.Y is < 0 or >= .5f)
                    continue;
                // At the saved quarter turn the leftmost source edge faces the marker.
                foreach (var part in grave.Shape.Parts)
                {
                    if (part.Label.StartsWith("Timber", StringComparison.Ordinal) ||
                        part.Label.StartsWith("Inscribed", StringComparison.Ordinal))
                        shift = Math.Min(shift, delta.Y + part.Min.Y + item.Shape.Parts.Min(p => p.Min.X) - .002f);
                }
            }
            if (shift == 0)
                continue;
            offsets.TryGetValue(item.Shape.Uid, out var offset);
            offsets[item.Shape.Uid] = offset + new Vector3(0, shift, 0);
            _bouquets[i] = item with { Shape = item.Shape with { Position = item.Shape.Position + new Vector2(0, shift) } };
        }
    }

    private void ClearKeepsakeEdges(Dictionary<EntityUid, Vector3> offsets)
    {
        for (var i = 0; i < _keepsakes.Count; i++)
        {
            var item = _keepsakes[i];
            var stamp = item.ModelId == "CMU3DMapKeepsakeAU14StampApproved";
            if ((!stamp && item.ModelId != "CMU3DRMCSpaceCash500") || Math.Abs(item.Shape.Yaw) >= .0001f)
                continue;
            var shift = Vector2.Zero;
            foreach (var edge in _keepsakeEdges)
            {
                if (edge.Parent != item.Parent || Math.Abs(edge.Shape.Yaw) >= .0001f)
                    continue;
                var delta = edge.Shape.Position - item.Shape.Position;
                if (stamp && edge.ModelId == "CMU3DHybrisaRibbedWall" &&
                    delta.X is >= .5f and < 1f && Math.Abs(delta.Y) < .5f)
                    shift.X = Math.Min(shift.X, delta.X + edge.Shape.Parts.Min(p => p.Min.X)
                        - item.Shape.Parts.Max(p => p.Max.X) - .002f);
                if (!stamp && edge.ModelId == "CMU3DCurtainRMCCurtainRedClosed" &&
                    Math.Abs(delta.X) < .0001f && Math.Abs(delta.Y) < .0001f)
                    shift.Y = Math.Max(shift.Y, edge.Shape.Parts.Max(p => p.Max.Y)
                        - item.Shape.Parts.Min(p => p.Min.Y) + .002f);
            }
            if (shift == Vector2.Zero)
                continue;
            offsets.TryGetValue(item.Shape.Uid, out var offset);
            offsets[item.Shape.Uid] = offset + new Vector3(shift, 0);
            _keepsakes[i] = item with { Shape = item.Shape with { Position = item.Shape.Position + shift } };
        }
    }

    private void AlignCompactCars(Dictionary<EntityUid, Vector3> offsets)
    {
        for (var i = 0; i < _vehicleProps.Count; i++)
        {
            var car = _vehicleProps[i];
            if (car.ModelId?.StartsWith("CMU3DMapVehicleMonoSupron", StringComparison.Ordinal) != true ||
                Math.Abs(car.Shape.Yaw) > .0001f)
                continue;
            var depth = car.Shape.Parts.Max(p => -p.Min.Y);
            var shift = 0f;
            foreach (var (parent, center, rock) in _compactBlockers)
            {
                var delta = car.Shape.Position - center;
                if (parent != car.Parent || Math.Abs(delta.X) >= (rock ? 1.45f : 1.85f))
                    continue;
                if (delta.Y >= .5f && delta.Y < .5f + depth)
                    shift = Math.Max(shift, rock ? .502f + depth - delta.Y : Math.Min(.25f, 1 - delta.Y));
            }
            // Keep foreground furniture ahead of the damaged body at the source draw order.
            if (_damagedCompacts.Contains(car.Shape.Uid))
            {
                foreach (var (parent, body, stool) in _wreckForeground)
                {
                    if (parent != car.Parent || Math.Abs(body.Yaw) > .0001f)
                        continue;
                    // A rider and its seat must keep their shared transform.
                    if (stool && TryComp<StrapComponent>(body.Uid, out var strap) &&
                        ((IReadOnlySet<EntityUid>)strap.BuckledEntities).Count > 0)
                        continue;
                    offsets.TryGetValue(body.Uid, out var move);
                    var delta = body.Position + new Vector2(move.X, move.Y) - car.Shape.Position - new Vector2(0, shift);
                    if (delta.Y <= -.8f || delta.Y >= 0 || Math.Abs(delta.X) >= 1.35f)
                        continue;
                    if (stool && Math.Abs(delta.X) < 1)
                        move.Y -= Math.Max(0, depth + body.Parts.Max(p => p.Max.Y) + delta.Y + .002f);
                    else if (!stool && Math.Abs(delta.X) >= 1 && delta.Y > -.7f)
                    {
                        var edge = car.Shape.Parts.Max(p => delta.X > 0 ? p.Max.X : -p.Min.X);
                        var radius = body.Parts.Max(p => delta.X > 0 ? -p.Min.X : p.Max.X);
                        move.X += MathF.CopySign(Math.Max(0, edge + radius - Math.Abs(delta.X) + .002f), delta.X);
                    }
                    else
                        continue;
                    offsets[body.Uid] = move;
                }
            }
            if (shift <= 0)
                continue;
            offsets.TryGetValue(car.Shape.Uid, out var offset);
            offsets[car.Shape.Uid] = offset + new Vector3(0, shift, 0);
            _vehicleProps[i] = car with { Shape = car.Shape with { Position = car.Shape.Position + new Vector2(0, shift) } };
        }
    }

    // Match the saved, unrotated layout. Keep all adjustments in the render transform.
    private void PlacePortCanisters(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var port in _portContacts)
        {
            if (port.ModelId is not ("CMU3DMapGasPort" or "CMU3DMapGasMiner") || port.Shape.Parts.Count == 0)
                continue;
            offsets.TryGetValue(port.Shape.Uid, out var baseOffset);
            var pivot = port.Shape.Position + new Vector2(baseOffset.X, baseOffset.Y);
            var top = baseOffset.Z + port.Shape.Parts.Max(p => ShopSideBounds(p, 0).High.Z);
            foreach (var tank in _portContacts)
            {
                if (port.Parent != tank.Parent ||
                    !(port.ModelId == "CMU3DMapGasPort" && tank.ModelId == "CMU3DReduxCMUCanisterOxygen" ||
                      tank.ModelId?.StartsWith("CMU3DMapPressureVessel", StringComparison.Ordinal) == true))
                    continue;
                offsets.TryGetValue(tank.Shape.Uid, out var offset);
                if (pivot != tank.Shape.Position + new Vector2(offset.X, offset.Y))
                    continue;
                offset.Z = MathF.Max(offset.Z, top + .002f);
                offsets[tank.Shape.Uid] = offset;
            }
        }
    }

    private void PlacePeels(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var item in _floatContacts)
        {
            if (item.ModelId != "CMU3DMapPeelTrashBananaPeel" || MathF.Abs(item.Shape.Yaw) >= .0001f ||
                offsets.TryGetValue(item.Shape.Uid, out var placed) && placed != Vector3.Zero)
                continue;
            foreach (var peer in _floatContacts)
            {
                if (peer.Parent != item.Parent || MathF.Abs(peer.Shape.Yaw) >= .0001f)
                    continue;
                var delta = peer.Shape.Position - item.Shape.Position;
                if (peer.ModelId == "CMU3DBookcase" && MathF.Abs(delta.X) < .1f && delta.Y is > .15f and < .25f)
                {
                    offsets[item.Shape.Uid] = new Vector3(0, delta.Y - .125f, 1.462f);
                    break;
                }
                if (peer.ModelId != "CMU3DMapInflatableDuck" || delta.Y >= 0 ||
                    !offsets.TryGetValue(peer.Shape.Uid, out var duck) || MathF.Abs(duck.Z - .692f) >= .0001f)
                    continue;
                var relative = delta + new Vector2(duck.X, duck.Y);
                if (MathF.Abs(relative.X) < .16f && relative.Y is > 0 and < .04f)
                {
                    // The tied sack supports the peel, then the duck rests on its flat center.
                    offsets[item.Shape.Uid] = new Vector3(relative, duck.Z);
                    offsets[peer.Shape.Uid] = duck + new Vector3(0, 0, .042f);
                    break;
                }
            }
        }
    }

    private void PlaceChitinCoins(Dictionary<EntityUid, Vector3> offsets)
    {
        // Use the saved pivot before the sprite offset. Rebuild each column after a pickup.
        foreach (var group in _chitinCoins.GroupBy(e => (e.Parent, e.Pivot)))
        {
            if (!group.Any(e => e.Table))
                continue;
            foreach (var column in group.Where(e => !e.Table).GroupBy(e => e.Ground.X))
            {
                var stack = column.OrderByDescending(e => e.Ground.Y).ThenBy(e => e.Uid.Id).ToArray();
                for (var rank = 0; rank < stack.Length; rank++)
                {
                    var item = stack[rank];
                    var y = stack.Length == 1 ? Math.Clamp(item.Ground.Y * 32, 8.25f, 11.25f)
                        : 11.25f - 3f * rank / (stack.Length - 1);
                    offsets[item.Uid] = new Vector3(0, y / 32 - item.Ground.Y, .862f + .026f * rank);
                }
            }
        }
    }

    private void PlaceInflatables(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var item in _floatContacts)
        {
            if (item.ModelId != "CMU3DMapInflatableDuck" || MathF.Abs(item.Shape.Yaw) > .0001f)
                continue;
            offsets.TryGetValue(item.Shape.Uid, out var offset);
            if (offset.X != 0 || offset.Y != 0)
                continue;
            foreach (var peer in _floatContacts)
            {
                if (peer.Parent != item.Parent || peer.ModelId == item.ModelId)
                    continue;
                offsets.TryGetValue(peer.Shape.Uid, out var lift);
                var delta = peer.Shape.Position - item.Shape.Position + new Vector2(lift.X, lift.Y);
                var distance = MathF.Max(MathF.Abs(delta.X), MathF.Abs(delta.Y));
                if (distance > 1.1f || peer.Shape.Parts.Count == 0)
                    continue;
                if (peer.ModelId is "CMU3DRMCEntityDesertWaterShallow" or "CMU3DRMCEntityDesertWaterDeep" or
                    "CMU3DCMFloorShallowWaterEntity")
                {
                    if (distance < .001f)
                        offset.Z = MathF.Max(offset.Z, lift.Z + peer.Shape.Parts.Max(p => ShopSideBounds(p, 0).High.Z));
                    continue;
                }
                if (MathF.Abs(peer.Shape.Yaw) > .0001f)
                    continue;
                if (peer.ModelId == "CMU3DFullTrashBag" && MathF.Abs(delta.X) < .05f &&
                    delta.Y is > 0 and < .25f && offset.Z == 0)
                {
                    offset = new Vector3(delta, lift.Z + peer.Shape.Parts.Max(p => ShopSideBounds(p, 0).High.Z) + .002f);
                }
                else if (peer.ModelId == "CMU3DColonyPlatformRMCPlatformKutjevo" && distance < .001f && offset.Z < .02f)
                {
                    var edge = peer.Shape.Parts.Max(p => ShopSideBounds(p, 0).High.Y);
                    offset.Y = MathF.Max(offset.Y, delta.Y + edge + .002f - item.Shape.Parts.Min(p => ShopSideBounds(p, 0).Low.Y));
                }
                else if (peer.ModelId == "CMU3DHybrisaRibbedWall" && delta.X is > .9f and < 1.1f && MathF.Abs(delta.Y) < .25f)
                {
                    foreach (var rib in peer.Shape.Parts)
                    {
                        rib.Bounds(out var low, out var high);
                        if (low.X + delta.X > .5f)
                            continue;
                        foreach (var part in item.Shape.Parts)
                        {
                            part.Bounds(out var bottom, out var top);
                            if (bottom.Y < high.Y + delta.Y && top.Y > low.Y + delta.Y &&
                                bottom.Z + offset.Z < high.Z + lift.Z && top.Z + offset.Z > low.Z + lift.Z)
                                offset.X = MathF.Min(offset.X, low.X + delta.X - top.X - .002f);
                        }
                    }
                }
            }
            if (offset != Vector3.Zero)
                offsets[item.Shape.Uid] = offset;
        }
    }

    private void PlaceScarfEdges(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var scarf in _tornScarves)
        {
            offsets.TryGetValue(scarf.Shape.Uid, out var offset);
            if (offset.X != 0 || offset.Y != 0 || MathF.Abs(scarf.Shape.Yaw) > .0001f)
                continue;
            foreach (var edge in _scarfEdges)
            {
                if (edge.Parent != scarf.Parent)
                    continue;
                var delta = edge.Shape.Position - scarf.Shape.Position;
                if (edge.ModelId is ("CMU3DBrownStorageRack" or "CMU3DStorageRack") &&
                    delta == Vector2.Zero && MathF.Abs(offset.Z - .95f) < .0001f)
                {
                    offsets[scarf.Shape.Uid] = new Vector3(0, 11f / 32 - .275f + .002f, offset.Z);
                    break;
                }
                if (edge.ModelId != "CMU3DPoorWoodTable" || MathF.Abs(offset.Z - .862f) >= .0001f ||
                    delta.X is <= -.5f or >= -.25f || delta.Y is <= -.25f or >= 0)
                    continue;
                if (_scarfEdges.Any(p => p.Parent == scarf.Parent && p.ModelId == "CMU3DMapCandleInfinite" &&
                        p.Shape.Position == edge.Shape.Position) &&
                    _scarfEdges.Any(p => p.Parent == scarf.Parent && p.ModelId == "CMU3DWoodStructuralWall" &&
                        Vector2.Distance(p.Shape.Position, edge.Shape.Position + Vector2.UnitX) < .0001f))
                {
                    offsets[scarf.Shape.Uid] = new Vector3(delta.X + .5f - 9f / 32 - .002f, delta.Y + .394f, .867f);
                    break;
                }
            }
        }
    }

    private void PlaceDeskBadges(Dictionary<EntityUid, Vector3> offsets)
    {
        var badges = _badgeSites.Where(site => site.Primary).ToList();
        for (var index = 0; index < badges.Count; index++)
        {
            var badge = badges[index];
            if (MathF.Abs(badge.Shape.Yaw) > .0001f)
                continue;
            foreach (var desk in _badgeSites)
            {
                if (desk.Primary || desk.Parent != badge.Parent)
                    continue;
                var delta = badge.Shape.Position - desk.Shape.Position;
                if (MathF.Abs(delta.X) >= .5f || delta.Y <= .112f || delta.Y >= .5f)
                    continue;
                // The north wall projects .04 tiles into the desk. Keep the
                // 11-pixel upper tip below it, with .00425 tiles clearance.
                var north = desk.Shape.Position + Vector2.UnitY;
                if (!_fuelWalls.Any(wall => wall.Parent == desk.Parent && wall.ModelId == "CMU3DReinforcedPrisonWall" &&
                                            Vector2.DistanceSquared(wall.Shape.Position, north) < .000001f))
                    continue;
                offsets.TryGetValue(badge.Shape.Uid, out var offset);
                offset.Y = .112f - delta.Y;
                offsets[badge.Shape.Uid] = offset;
                var pos = badge.Shape.Position + new Vector2(0, offset.Y);
                badges[index] = badge with { Shape = badge.Shape with { Position = pos } };
                break;
            }
        }
        PlaceOrderedPiles(badges, offsets, false);
    }

    private void PlaceCoincidentItems(Dictionary<EntityUid, Vector3> offsets, IEnumerable<SheetContact> items, bool stackDuplicates)
    {
        // Released garden-crate contents can share both their exact pivot and rotation.
        foreach (var pile in items.GroupBy(t => (t.Parent, t.Shape.Position, t.Shape.Yaw)))
        {
            if (!stackDuplicates && !pile.Any(t => t.ModelId == "CMU3DMapPlantBag"))
                continue;
            var placed = new List<(SheetContact Tool, float Height, (Vector3 Low, Vector3 High)[] Bounds)>();
            foreach (var tool in pile.OrderBy(t => t.ModelId != "CMU3DSteelCrate")
                         .ThenBy(t => FlowerSortOrder(t.Shape.Uid, t.Sprite)))
            {
                var bounds = tool.Shape.Parts.Select(p =>
                {
                    p.Bounds(out var low, out var high);
                    return (Low: low, High: high);
                }).ToArray();
                offsets.TryGetValue(tool.Shape.Uid, out var offset);
                if (tool.ModelId == "CMU3DSteelCrate")
                {
                    placed.Add((tool, offset.Z, bounds));
                    continue;
                }
                foreach (var host in placed)
                {
                    if (tool.ModelId == "CMU3DStorageRack" ||
                        !stackDuplicates && tool.ModelId != "CMU3DMapPlantBag" && tool.ModelId == host.Tool.ModelId &&
                        ReferenceEquals(tool.Shape.Parts, host.Tool.Shape.Parts))
                        continue;
                    foreach (var part in bounds)
                    foreach (var face in host.Bounds)
                    {
                        if (part.Low.X < face.High.X && part.High.X > face.Low.X &&
                            part.Low.Y < face.High.Y && part.High.Y > face.Low.Y)
                            offset.Z = Math.Max(offset.Z, host.Height + face.High.Z - part.Low.Z + .002f);
                    }
                }
                placed.Add((tool, offset.Z, bounds));
                offsets[tool.Shape.Uid] = offset;
            }
        }
    }

    private void FitShelfDisplay(Dictionary<EntityUid, Vector3> offsets)
    {
        // Keep the stock sort key. Only shift the displayed folds when the
        // same prison table holds them, clear of the west and south walls.
        for (var i = 0; i < _kitDisplays.Count; i++)
        {
            var item = _kitDisplays[i];
            var center = item.ModelId switch
            {
                "CMU3DHunterShelfDisplayHat" => new Vector2(-4, 11),
                "CMU3DHunterShelfDisplayGloves" => new Vector2(8, -1),
                "CMU3DHunterShelfDisplayBoots" => new Vector2(-6, -5),
                "CMU3DHunterShelfDisplayUniform" => new Vector2(0, -1),
                _ => Vector2.Zero,
            };
            if (center == Vector2.Zero)
                continue;
            var anchor = Transform(item.Shape.Uid).LocalPosition;
            var index = _kitDisplays.FindIndex(table => table.ModelId == "CMU3DHunterTablePrisontableSouth" &&
                table.Parent == item.Parent && Transform(table.Shape.Uid).LocalPosition == anchor);
            if (index < 0)
                continue;
            var move = _kitDisplays[index].Shape.Position + center / 32 - item.Shape.Position;
            offsets.TryGetValue(item.Shape.Uid, out var offset);
            offsets[item.Shape.Uid] = offset + new Vector3(move, 0);
            _kitDisplays[i] = item with
            {
                Shape = item.Shape with { Position = item.Shape.Position + move },
                Sheet = true,
                Primary = true,
            };
            _hunterShelfContents.RemoveAll(s => s.Shape.Uid == item.Shape.Uid);
        }
    }

    private void PlaceOrderedPiles(List<SheetContact> contacts, Dictionary<EntityUid, Vector3> offsets,
        bool preserveDuplicatePrints, bool supportsFirst = false, float gap = .002f)
    {
        var authored = contacts.Where(s => s.Primary).ToArray();
        if (authored.Length == 0)
            return;

        static bool Nearby(SheetContact first, SheetContact second) => first.Parent == second.Parent &&
            Vector2.DistanceSquared(first.Shape.Position, second.Shape.Position) <
            (first.ModelId == "CMU3DMapVehicleLoaderTruckBlackFilledF" ||
             second.ModelId == "CMU3DMapVehicleLoaderTruckBlackFilledF" ||
             first.ModelId?.StartsWith("CMU3DMapVehicleMonoSupron", StringComparison.Ordinal) == true ||
             second.ModelId?.StartsWith("CMU3DMapVehicleMonoSupron", StringComparison.Ordinal) == true ? 4 : 2);
        var sheets = contacts.Where(s => s.Sheet && (s.Primary ||
            authored.Any(p => Nearby(s, p) && (SheetContactHeight(s, p, 0) > 0 ||
                s.CurvedParts && SheetContactHeight(p, s, 0) > 0)))).ToHashSet();
        var neighbors = contacts.Where(h => (h.Sheet ? sheets.Contains(h) : sheets.Any(s => Nearby(h,s))))
            .OrderBy(h => supportsFirst && h.Sheet).ThenBy(h => FlowerSortOrder(h.Shape.Uid, h.Sprite)).ToArray();
        for (var index = 0; index < neighbors.Length; index++)
        {
            var item = neighbors[index];
            if (!item.Sheet)
                continue;
            offsets.TryGetValue(item.Shape.Uid, out var offset);
            SheetContact? chair = null;
            for (var i = 0; i < index; i++)
            {
                var host = neighbors[i];
                if (!Nearby(item, host))
                    continue;
                if (host.ModelId == "CMU3DRMCBedAlt" && ReferenceEquals(contacts, _looseGear) &&
                    item.ModelId?.StartsWith("CMU3DMapVisorsPensRMCHelmetGarbNetting", StringComparison.Ordinal) != true)
                    continue;
                if (preserveDuplicatePrints && item.ModelId is not ("CMU3DMapPlantBag" or "CMU3DRMCCoatSnowSurvivorWorldCloud" or "CMU3DEmptyLightReplacerCloud") && item.Shape.Position == host.Shape.Position &&
                    item.Shape.Yaw == host.Shape.Yaw && ReferenceEquals(item.Shape.Parts, host.Shape.Parts))
                    continue;
                offsets.TryGetValue(host.Shape.Uid, out var hostOffset);
                // A mop on the neighboring rack overhangs a lower cart.
                if (item.ModelId == "CMU3DMapRefuseSackTrashBag" && host.ModelId == "CMU3DJanitorialMop" &&
                    hostOffset.Z > .8f && Vector2.Distance(item.Shape.Position, host.Shape.Position) > .65f)
                    continue;
                if (item.ModelId?.StartsWith("CMU3DMapHunterKitLantern", StringComparison.Ordinal) == true)
                {
                    // Ignore the overhead gallery and two measured transparent rug corners.
                    var relative = item.Shape.Position - host.Shape.Position;
                    if (host.ModelId?.StartsWith("CMU3DGalleryCMUHunterShip", StringComparison.Ordinal) == true &&
                        host.Shape.Parts.All(part => part.Min.Z + hostOffset.Z > .75f))
                        continue;
                    if (MathF.Abs(relative.X - .7812f) < .0001f &&
                        (host.ModelId == "CMU3DPlanetCMUHunterShipPlacedObjStructurePropIceColonyTigerRugWhiteSouthOffset15x12"
                            && MathF.Abs(relative.Y + .4688f) < .0001f ||
                         host.ModelId == "CMU3DPlanetCMUHunterShipPlacedObjStructurePropIceColonyTigerRugWhiteWestOffset9x22"
                            && MathF.Abs(relative.Y - .5938f) < .0001f))
                        continue;
                }
                var miniCrate = item.ModelId == "CMU3DMapRMCCrateMini";
                var height = SheetContactHeight(item, host, hostOffset.Z, miniCrate ? 0 : gap, offset.Z);
                if (height > offset.Z)
                {
                    // The crate print stays on its source pixels along the oblique projection ray.
                    if (miniCrate)
                        offset.Y -= height - offset.Z;
                    offset.Z = height;
                    chair = host.ModelId == "CMU3DFoldingChair" ? host : null;
                }
            }
            if (chair is { } support && IsCorporateCap(item.ModelId) && _shopSideWalls.Count > 0)
                offset += new Vector3(ChairCapWallClearance(item, support, offsets, offset), 0);
            offsets[item.Shape.Uid] = offset;
        }
    }

    private Vector2 ChairCapWallClearance(SheetContact cap, SheetContact chair,
        Dictionary<EntityUid, Vector3> offsets, Vector3 offset)
    {
        var position = cap.Shape.Position + new Vector2(offset.X, offset.Y);
        offsets.TryGetValue(chair.Shape.Uid, out var chairOffset);
        var solid = cap.Shape.Parts.Where(part => part.Surface == null).ToArray();
        foreach (var wall in _shopSideWalls)
        {
            var delta = wall.Position - position;
            if (Transform(wall.Uid).ParentUid != cap.Parent || Math.Abs(delta.X) > 1 || Math.Abs(delta.Y) > 1)
                continue;
            offsets.TryGetValue(wall.Uid, out var wallOffset);
            if (!CMU3DSceneLayout.TryBackWallMountOffset(solid, cap.Shape.Yaw, wall.Parts, wall.Yaw, delta,
                    out var shift, heightOffset: offset.Z - wallOffset.Z, clearance: .002f) ||
                shift.Length() >= .5f / 32)
                continue;
            var moved = cap with { Shape = cap.Shape with { Position = position + shift } };
            if (Math.Abs(SheetContactHeight(moved, chair, chairOffset.Z) - offset.Z) < .00001f)
                return shift;
        }
        return Vector2.Zero;
    }
}

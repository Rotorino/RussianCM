using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Gameplay;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Storage.Components;
using Robust.Client.GameObjects;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;
using Robust.Shared.Maths;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Prototypes;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DShipDeskRowsTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };


    [TestCase(0, 5)]
    [TestCase(1, 4)]
    [TestCase(2, 3)]
    public Task SavedBushRowsRemainOnTheDesk(int level, int expected) =>
        CheckDeskRows($"USSBush/USSBushMultiZ{level}", expected, Family.Bush);

    [TestCase("Legacy/daybreak", 2)]
    [TestCase("Legacy/station", 3)]
    [TestCase("USSBush/USSBushMultiZ0", 8)]
    public Task SavedStockTerminalsMeetTheirSupports(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Stock);

    [TestCase("Legacy/USSRiptide", 3)]
    [TestCase("Legacy/almayer_rucm", 9)]
    public Task SavedWatchAndMappingStations(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Watch);

    [Test]
    public Task SavedLexingtonTandemScreens() =>
        CheckDeskRows("lexingtonsmall", 2, Family.Tandem);

    [TestCase("HunterShip/huntership", 6)]
    [TestCase("HunterShip/huntership_upper", 8)]
    public Task SavedHunterBarEquipment(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Bar);

    [TestCase("HunterShip/huntership", 28)]
    [TestCase("HunterShip/huntership_lower", 2)]
    [TestCase("HunterShip/huntership_upper", 20)]
    public Task SavedHunterBarProps(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Props);

    [TestCase("HunterShip/huntership", 42)]
    [TestCase("HunterShip/huntership_lower", 4)]
    [TestCase("HunterShip/huntership_upper", 10)]
    public Task SavedHunterTableSettings(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Settings);

    [TestCase("HunterShip/huntership", 6)]
    [TestCase("HunterShip/huntership_lower", 2)]
    [TestCase("HunterShip/huntership_upper", 4)]
    public Task SavedHunterTankGauges(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Tanks);

    [TestCase("HunterShip/huntership", 10)]
    [TestCase("HunterShip/huntership_lower", 3)]
    [TestCase("HunterShip/huntership_upper", 2)]
    public Task SavedHunterAppliances(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Appliances);

    [TestCase("HunterShip/huntership", 14)]
    [TestCase("HunterShip/huntership_lower", 24)]
    public Task SavedHunterFreightDisplays(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Freight);

    [TestCase("HunterShip/huntership", 7)]
    public Task SavedHunterShowerMounts(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Showers);

    [TestCase("HunterShip/huntership", 2)]
    [TestCase("HunterShip/huntership_lower", 1)]
    public Task SavedHunterBasinMounts(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Sinks);

    [TestCase("HunterShip/huntership", 6)]
    [TestCase("HunterShip/huntership_lower", 3)]
    public Task SavedHunterGrowingTrays(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Trays);

    [TestCase("HunterShip/huntership", 19)]
    [TestCase("HunterShip/huntership_lower", 2)]
    public Task SavedHunterKitchenDisplays(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Kitchen);

    [TestCase("HunterShip/huntership_lower", 5)]
    public Task SavedHunterLibraryDisplays(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Library);

    [TestCase("HunterShip/huntership", 4)]
    [TestCase("HunterShip/huntership_lower", 1)]
    public Task SavedHunterInfirmaryEquipment(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Infirmary);

    [TestCase("Mohawk/midway_lower", 1)]
    [TestCase("Mohawk/omaha_navy_lower", 1)]
    [TestCase("Mohawk/midway", 9)]
    [TestCase("Mohawk/midway_navy", 9)]
    [TestCase("Mohawk/omaha", 11)]
    [TestCase("Mohawk/omaha_navy", 13)]
    public Task SavedMohawkStations(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Mohawk);

    [TestCase(-1, 1)]
    [TestCase(0, 5)]
    [TestCase(1, 10)]
    public Task SavedBushSuitLockers(int level, int expected) =>
        CheckDeskRows($"USSBush/USSBushMultiZ{level}", expected, Family.Suits);

    [TestCase(-1, 11)]
    [TestCase(1, 3)]
    public Task SavedBushGymMachines(int level, int expected) =>
        CheckDeskRows($"USSBush/USSBushMultiZ{level}", expected, Family.Gym);

    [TestCase("Legacy/osprey", 1)]
    [TestCase("genericthirdpartyshuttle", 3)]
    [TestCase("icrctransport_ert", 1)]
    [TestCase("rmc_ert_tsepa_shuttle", 1)]
    public Task SavedShuttleConsoleBays(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Shuttle);

    [TestCase("Legacy/daybreak", 2)]
    [TestCase("ShepherdsPride/SheperdsMultiZ0", 3)]
    [TestCase("USSBush/USSBushMultiZ1", 3)]
    [TestCase("Legacy/almayer_rucm", 9)]
    public Task SavedBrigScreens(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Timer);

    [TestCase("rmc_ert_clf_shuttle", 1)]
    [TestCase("rmc_ert_pmc_shuttle", 1)]
    [TestCase("rmc_ert_tse_shuttle", 1)]
    [TestCase("cmu_wy_whiteout_shuttle", 1)]
    public Task SavedReliefConsoleBays(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Shuttle);

    [TestCase("Legacy/USSRiptide", 2)]
    [TestCase("Legacy/almayer_rucm", 16)]
    public Task SavedDepartmentLockers(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Lockers);

    [TestCase("Legacy/USSBush", 1)]
    [TestCase("Legacy/USSRiptide", 1)]
    [TestCase("Legacy/almayer_rucm", 2)]
    [TestCase("Legacy/station", 1)]
    public Task SavedCommandCabinets(string save, int expected) =>
        CheckDeskRows(save, expected, Family.CommandCase);

    [TestCase("Legacy/USSRiptide", 5)]
    [TestCase("Legacy/almayer_rucm", 3)]
    public Task SavedOperationsConsoles(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Operations);

    [TestCase("Mohawk/midway")]
    [TestCase("Mohawk/omaha_navy")]
    public Task SavedCabinRadio(string save) =>
        CheckDeskRows(save, 1, Family.Radio);

    [TestCase("USSBush/USSBushMultiZ0")]
    public Task SavedBushCoffeeCounter(string save) =>
        CheckDeskRows(save, 2, Family.Coffee);

    [TestCase("USSBush/USSBushMultiZ0")]
    public Task SavedBushWallCameras(string save) =>
        CheckDeskRows(save, 3, Family.WallCameras);

    [TestCase("HunterShip/huntership_lower")]
    public Task SavedHunterRugs(string save) =>
        CheckDeskRows(save, 12, Family.Rugs);

    [TestCase("USSBush/USSBushMultiZ0", 3)]
    public Task SavedBushSystems(string save, int expected) =>
        CheckDeskRows(save, expected, Family.BushSystems);

    [TestCase("USSBush/USSBushMultiZ0", 2)]
    public Task SavedDispenseTables(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Dispense);

    [TestCase("rmc_ert_clf_shuttle")]
    [TestCase("rmc_ert_cmb_shuttle")]
    [TestCase("rmc_ert_spp_shuttle")]
    [TestCase("rmc_ert_tse_shuttle")]
    public Task SavedReliefRedLights(string save) =>
        CheckDeskRows(save, 2, Family.ReliefLights);

    [TestCase("Legacy/USSRiptide")]
    [TestCase("Legacy/almayer_rucm")]
    public Task SavedShipFurnishings(string save) =>
        CheckDeskRows(save, 3, Family.Furnishings);

    [TestCase("Legacy/USSRiptide")]
    [TestCase("Legacy/almayer_rucm")]
    [TestCase("Legacy/USSBush")]
    public Task SavedShipTelevisions(string save) =>
        CheckDeskRows(save, 1, Family.Televisions);

    [TestCase("Legacy/USSBush", 1)]
    [TestCase("Legacy/almayer_rucm", 5)]
    [TestCase("Legacy/station", 2)]
    [TestCase("USSBush/USSBushMultiZ0", 2)]
    public Task SavedShipMixers(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Mixers);

    [TestCase("Legacy/USSRiptide")]
    [TestCase("Legacy/almayer_rucm")]
    public Task SavedRequisitionsLifts(string save) =>
        CheckDeskRows(save, 1, Family.Elevator);

    [TestCase("USSBush/USSBushMultiZ0", 2)]
    [TestCase("USSBush/USSBushMultiZ1", 3)]
    public Task SavedBushLab(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Lab);

    [TestCase("Legacy/USSBush", 1)]
    [TestCase("Legacy/USSBush_2025", 2)]
    [TestCase("Legacy/station", 1)]
    [TestCase("USSBush/USSBushMultiZ0", 1)]
    public Task SavedWaterCarts(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Water);

    [TestCase("USSBush/USSBushMultiZ1")]
    public Task SavedSupplyBank(string save) =>
        CheckDeskRows(save, 1, Family.Bank);

    [TestCase("Legacy/almayer_rucm")]
    public Task SavedCellChargers(string save) =>
        CheckDeskRows(save, 4, Family.Cells);

    [TestCase("Legacy/almayer_rucm", 4)]
    [TestCase("USSBush/USSBushMultiZ0", 3)]
    public Task SavedShipVendorBanks(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Vendors);

    [TestCase("Legacy/almayer_rucm", 2)]
    [TestCase("USSBush/USSBushMultiZ0", 1)]
    public Task SavedGalleyRacks(string save, int expected) =>
        CheckDeskRows(save, expected, Family.GalleyRacks);

    [TestCase("Legacy/USSBush_2025")]
    public Task SavedGalleyMicrowaves(string save) =>
        CheckDeskRows(save, 2, Family.Microwaves);

    [TestCase("Legacy/USSBush_2025")]
    [TestCase("Legacy/almayer_rucm")]
    public Task SavedGalleyCases(string save) =>
        CheckDeskRows(save, save == "Legacy/USSBush_2025" ? 2 : 1, Family.GalleyCases);

    [TestCase("Legacy/USSBush_2025", 9)]
    [TestCase("cmbsquadcar", 1)]
    [TestCase("osprey", 1)]
    public Task SavedShipPrints(string save, int expected) =>
        CheckDeskRows(save, expected, Family.Prints);

    [TestCase("Legacy/almayer_rucm")]
    [TestCase("USSBush/USSBushMultiZ-1")]
    [TestCase("USSBush/USSBushMultiZ2")]
    public Task SavedShipCores(string save) =>
        CheckDeskRows(save, 1, Family.Cores);

    [TestCase("Legacy/almayer_rucm")]
    [TestCase("USSBush/USSBushMultiZ-1")]
    public Task SavedShipPortables(string save) =>
        CheckDeskRows(save, 2, Family.Portables);

    [TestCase("Legacy/almayer_rucm")]
    public Task SavedAlmayerPlant(string save) =>
        CheckDeskRows(save, 2, Family.Plant);

    [TestCase("Legacy/almayer_rucm")]
    [TestCase("USSBush/USSBushMultiZ-1")]
    public Task SavedShipLampAndAlarms(string save) =>
        CheckDeskRows(save, 1, Family.Alarm);

    [TestCase("USSBush/USSBushMultiZ1")]
    public Task SavedShipSwitchAndCooler(string save) =>
        CheckDeskRows(save, 1, Family.Cooler);

    [TestCase("USSBush/USSBushMultiZ-1")]
    public Task SavedBushLaptop(string save) =>
        CheckDeskRows(save, 1, Family.Laptop);

    [TestCase("Legacy/USSRiptide")]
    public Task SavedBrokenFloodlight(string save) =>
        CheckDeskRows(save, 1, Family.Alarm);

    [TestCase("arv")]
    public Task SavedArvThreshold(string save) =>
        CheckDeskRows(save, 1, Family.Arv);

    [Test]
    public Task SavedAssemblyFrame() =>
        CheckDeskRows("Legacy/almayer_rucm", 1, Family.Assembly);

    [Test]
    public Task SavedMopCart() =>
        CheckDeskRows("Legacy/USSBush_2025", 1, Family.MopCart);

    private enum Family { Plant, Portables, Cooler, Cores, Laptop, Alarm, Arv, Assembly, MopCart, Prints, GalleyCases, Microwaves, GalleyRacks, Vendors, Cells, Bank, Water, Lab, Elevator, Mixers, Televisions, Furnishings, ReliefLights, BushSystems, Dispense, CommandCase, Operations, Radio, Coffee, WallCameras, Rugs, Lockers, Timer, Shuttle, Gym, Suits, Mohawk, Infirmary, Library, Kitchen, Trays, Sinks, Showers, Bush, Stock, Watch, Tandem, Bar, Props, Settings, Tanks, Appliances, Freight }

    private static float SettingHeight(string item, Vector2 pivot) => (item, pivot.X, pivot.Y) switch
    {
        ("FoodPlateTraySouthOffset0x4", 74.5f, 58.5f) => .92225f,
        ("FoodPlateTraySouthOffset0x7", 74.5f, 58.5f) => .892125f,
        ("ForkForkSouthOffset10x3", 70.5f, 62.5f) => .882125f,
        ("BaseItemTraySouthOffset0x23" or "BaseItemTraySouthOffset0x6", 66.5f or 67.5f, _) => .892125f,
        ("FoodPieXenoXenomeatpieSouth", 72.5f, 58.5f) => .892125f,
        ("FoodPieXenoXenomeatpieSouthOffset0x9", _, _) => .892125f,
        ("DrinkGlassGlassEmptySouthOffset0x3" or "DrinkGlassGlassEmptySouthOffset0x7" or
            "DrinkGlassGlassEmptySouthOffset8x3" or "DrinkGlassGlassEmptySouthOffset8x7" or
            "DrinkGlassGlassEmptySouthOffsetNeg8x3" or "DrinkGlassGlassEmptySouthOffsetNeg8x7",
            75.5f, 66.5f) => .892125f,
        _ when item.StartsWith("FoodBreadMeatXeno", StringComparison.Ordinal) => .892125f,
        _ => .862f
    };

    private async Task CheckDeskRows(string save, int expected, Family family)
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid root = default;
        EntityUid observer = default;
        CMU3DModelLibrary.Lease? library = null;
        var remaining = new List<(NetEntity Net, EntityCoordinates Location, string Model, float Bottom)>();
        var bank = new Dictionary<string, NetEntity>();
        NetEntity? recycler = null;
        try
        {
            var freightModels = new Dictionary<string, string>();
            if (family is Family.Freight or Family.Kitchen or Family.Mohawk)
                await Client.WaitPost(() =>
                {
                    library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                    foreach (var entry in CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>())
                    {
                        if (family == Family.Mohawk)
                        {
                            if (entry.ID.StartsWith("CMU3DMohawkStation", StringComparison.Ordinal) ||
                                entry.ID.StartsWith("CMU3DMohawkChartTable", StringComparison.Ordinal) ||
                                entry.ID.StartsWith("CMU3DMohawkNanoMed", StringComparison.Ordinal) ||
                                entry.ID.StartsWith("CMU3DMohawkFlightDeck", StringComparison.Ordinal) ||
                                entry.ID.StartsWith("CMU3DMohawkBelly", StringComparison.Ordinal) ||
                                entry.ID.StartsWith("CMU3DMohawkCabinSeat", StringComparison.Ordinal) &&
                                entry.ID.Contains("Station", StringComparison.Ordinal))
                            {
                                foreach (var source in entry.SourcePrototypes)
                                    freightModels.Add(source, entry.ID.StartsWith("CMU3DMohawkCabinSeatMidway", StringComparison.Ordinal)
                                        ? "CMU3DMohawkCabinSeatMidwayStationNorth"
                                        : entry.ID.StartsWith("CMU3DMohawkCabinSeatNavy", StringComparison.Ordinal)
                                            ? "CMU3DMohawkCabinSeatNavyOmahaStationEast"
                                            : entry.ID);
                            }
                            continue;
                        }
                        if (family == Family.Kitchen
                            ? !entry.ID.StartsWith("CMU3DHunterKitchen", StringComparison.Ordinal)
                            : !entry.ID.StartsWith("CMU3DHunterFreight", StringComparison.Ordinal) &&
                            !entry.ID.StartsWith("CMU3DHunterShelfCMUHunterShipPlacedRollerBedSpawnFolded", StringComparison.Ordinal))
                            continue;
                        foreach (var source in entry.SourcePrototypes)
                            freightModels.Add(source, entry.ID);
                    }
                });
            await Server.WaitAssertion(() =>
            {
                var tandem = family == Family.Tandem;
                var vehiclePoster = family == Family.Prints && save is "cmbsquadcar" or "osprey";
                var planetTimer = family == Family.Timer && save == "ShepherdsPride/SheperdsMultiZ0";
                var folder = planetTimer ? "Planets" : family == Family.Arv ? "Vehicles/Interiors" : vehiclePoster || tandem || family is Family.ReliefLights or Family.Radio or Family.Mohawk or Family.Shuttle ? "Dropships" : "Ships";
                var path = new ResPath($"/Maps/CMU14/{folder}/{save}.yml");
                var loader = Server.System<MapLoaderSystem>();
                if (family is Family.Mohawk or Family.Radio or Family.ReliefLights ||
                    family == Family.Shuttle && (save.StartsWith("rmc_ert_", StringComparison.Ordinal) ||
                                                 save == "cmu_wy_whiteout_shuttle"))
                {
                    root = Server.System<SharedMapSystem>().CreateMap(out var mapId);
                    Assert.That(loader.TryLoadGrid(mapId, path, out _), Is.True, save);
                }
                else
                {
                    Assert.That(loader.TryLoadMap(path, out var map, out _,
                        DeserializationOptions.Default with { InitializeMaps = true }), Is.True, save);
                    root = map!.Value.Owner;
                }
                var entities = SEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                while (entities.MoveNext(out var uid, out var meta, out var transform))
                {
                    if (transform.MapUid != root || meta.EntityPrototype?.ID is not {} id)
                        continue;
                    if (family is Family.MopCart or Family.Assembly)
                    {
                        var caseModel = (family, id) switch
                        {
                            (Family.MopCart, "MopBucketFull") => "CMU3DShipMopCart",
                            (Family.Assembly, "CMAirlockAssembly") => "CMU3DShipAirlockAssembly",
                            _ => null,
                        };
                        if (caseModel != null)
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, caseModel, 0f));
                        continue;
                    }
                    if (family == Family.Arv)
                    {
                        if (id == "VehicleTankExitHatch")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipArvExitWest", 0f));
                        continue;
                    }
                    if (family == Family.Alarm)
                    {
                        if (id == "AirAlarm")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipAirAlarmSouth", 1.205f));
                        if (id == "AU14FloodlightBroken")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipBrokenFloodlight", .037f));
                        continue;
                    }
                    if (family == Family.Cooler)
                    {
                        if (id == "CMUGasThermoMachineFreezer")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipFreezer", 0f));
                        continue;
                    }
                    if (family == Family.Plant)
                    {
                        if (id is "Recycler" or "LiquidOxygenCanister")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates,
                                id == "Recycler" ? "CMU3DShipRecyclerNorth" : "CMU3DMapGasCanisterLiquidOxygen", 0f));
                        continue;
                    }
                    if (family == Family.Portables)
                    {
                        if (id is "PortableGeneratorJrPacman" or "CMUGasMinerNitrogenPortable" or "CMUGasMinerOxygenPortable")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates,
                                id == "PortableGeneratorJrPacman" ? "CMU3DShipPortableGenerator" : "CMU3DShipPortableMiner", 0f));
                        continue;
                    }
                    if (family == Family.Laptop)
                    {
                        if (id == "CMUBosenmoriExact52a504fb335e4b61")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipRequisitionLaptop", .862f));
                        continue;
                    }
                    if (family == Family.Cores)
                    {
                        var processor = id switch
                        {
                            "RMCAICore" => "CMU3DShipAresCabinet",
                            "AU14AICoreApolloGOVFOR" => "CMU3DShipApolloCabinet",
                            "AU14CommsArrayShipGovfor" => "CMU3DShipCommsArray",
                            _ => null
                        };
                        if (processor != null)
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, processor, 0f));
                        continue;
                    }
                    if (family == Family.Prints)
                    {
                        var lowerEdge = id switch
                        {
                            "CMPosterMissApril35" => 1.9f - 13f / 32,
                            "PosterContrabandCybersun600" or "PosterLegitAnatomyPoster" => 1.75f - 13f / 32,
                            "PosterLegit12Gauge" or "PosterLegitBlessThisSpess" or "PosterLegitNoERP" or
                                "PosterLegitSpaceCops" => 1.75f - 14f / 32,
                            "PosterLegitOppenhopper" => 1.75f - 15f / 32,
                            "PosterMapBagel" => 1.75f - 12f / 32,
                            _ => 0f
                        };
                        if (lowerEdge > 0)
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates,
                                (id == "CMPosterMissApril35" ? "CMU3DShipPrint" : "CMU3DMapStationPrint") + id, lowerEdge));
                        continue;
                    }
                    if (family == Family.GalleyCases)
                    {
                        if (id == "SinkStemless")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipBasinSouth", .852f));
                        if (id == "SmartFridge")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipSmartFridge", 0f));
                        continue;
                    }
                    if (family == Family.Microwaves)
                    {
                        if (id == "KitchenMicrowave")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipMicrowave", .837f));
                        continue;
                    }
                    if (family == Family.GalleyRacks)
                    {
                        if (id == "KitchenSpike")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates,
                                "CMU3DShipGalleyRack", save == "Legacy/almayer_rucm" ? .037f : 0f));
                        continue;
                    }
                    if (family == Family.Vendors)
                    {
                        var vendor = id switch
                        {
                            "CMVendorChess" => "CMU3DShopCabinetShipChess",
                            "CMVendorCircuits" => "CMU3DShopCabinetShipCircuits",
                            "CMVendorSEA" or "RMCVendorSecArmory" => "CMU3DShipEquipmentVendor",
                            _ => null
                        };
                        if (vendor != null)
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, vendor,
                                id == "RMCVendorSecArmory" ? .037f : 0f));
                        continue;
                    }
                    if (family == Family.Cells)
                    {
                        if (id == "PowerCellRecharger")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipCellCharger", .862f));
                        continue;
                    }
                    if (family == Family.Bank)
                    {
                        if (transform.LocalPosition == new Vector2(7.5f, 53.5f) &&
                            id is "RMCChemStorageDrinks" or "RMCChemStorageMedbay" or "RMCChemStorageOCP" or
                                "RMCChemStorageResearch" or "RMCChemStorageGround" or "RMCChemStorageGroundWeYu")
                        {
                            bank.Add(id, SEntMan.GetNetEntity(uid));
                            if (id == "RMCChemStorageGroundWeYu")
                                remaining.Add((bank[id], transform.Coordinates, "CMU3DShipSupplyBankSouth", 0f));
                        }
                        continue;
                    }
                    if (family == Family.Water)
                    {
                        if (id == "WaterTankHighCapacity")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipWaterCart", 0f));
                        continue;
                    }
                    if (family == Family.Lab)
                    {
                        if (id is "CMUChemDispenserEngineeringMedbay" or "CMUChemDispenserEngineeringResearch")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipLabDispenser", 0f));
                        if (id == "CMUStimmaster")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipLabStim", 0f));
                        if (id == "CMUXRFScannerGovfor")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipLabScanner", .837f));
                        continue;
                    }
                    if (family == Family.Elevator)
                    {
                        if (id == "CMCargoElevator")
                        {
                            // Stay outside the chasm, one tile south of the saved railing or shutter.
                            var center = transform.Coordinates;
                            var approach = new EntityCoordinates(center.EntityId, center.Position - new Vector2(0, 4));
                            remaining.Add((SEntMan.GetNetEntity(uid), approach, "CMU3DShipCargoElevator", -1.12f));
                        }
                        continue;
                    }
                    if (family == Family.Mixers)
                    {
                        if (id == "RMCChemDispenserCorpsmanMedbay")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipMedbayDispenser", 0f));
                        if (id == "RMCChemMasterIndustrial")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipIndustrialMixer", 0f));
                        continue;
                    }
                    if (family == Family.Televisions)
                    {
                        if (id == "ComputerTelevision")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipWoodTelevision", .862f));
                        if (id == "WallmountTelevisionFrame")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipWallTelevision", 2.12f - 26f / 32));
                        if (id == "RMCMultiMonitorMedium")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipVideoBankSouth", 2.12f - 31f / 32));
                        continue;
                    }
                    if (family == Family.Furnishings)
                    {
                        if (id == "DogBed")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipBasket", 0f));
                        if (id == "RMCKeycardDevice")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipDeskIndicator", .862f));
                        continue;
                    }
                    if (family == Family.ReliefLights)
                    {
                        if (id is "RMCLightFixtureSmallRedOffset" or "RMCLightFixtureRedOffset")
                        {
                            var small = id == "RMCLightFixtureSmallRedOffset";
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates,
                                small ? "CMU3DReliefRedBulb" : "CMU3DReliefRedTube", 0f));
                        }
                        continue;
                    }
                    if (family == Family.BushSystems)
                    {
                        if (id == "CMUShipGravityGenerator")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DBushGravityGenerator", .035f));
                        if (id == "CMUTechTreeConsoleShipGovfor")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DBushMappingTower", 0f));
                        if (id == "CMUButtonKitchenOpenForBusiness")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DBushKitchenSwitch", 1.1475f));
                        continue;
                    }
                    if (family == Family.Dispense)
                    {
                        if (id is "CMUTableReinforcedRequisitionDispenseNorth" or "CMUTableReinforcedRequisitionDispenseSouth")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DBushDispenseDesk", 0f));
                        continue;
                    }
                    if (family == Family.CommandCase)
                    {
                        if (id is "CMLockerCMDCabinet" or "CMLockerCMDCabinetFilled")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipLockerCMDCabinet", 1.62f));
                        continue;
                    }
                    if (family == Family.Operations)
                    {
                        if (id is not ("RMCGroundsideOperationsConsole" or "RMCWarshipControlConsole"))
                            continue;
                        var desk = (transform.LocalPosition.X, transform.LocalPosition.Y) switch
                        {
                            (-13.5f, -6.5f) => ("West", .862f),
                            (-24.5f or -29.5f, -8.5f) => ("North", .862f),
                            (-52.5f, 4.5f or 5.5f) => ("South", 0f),
                            (-66.5f, _) => ("East", .862f),
                            (-59.5f, 119.5f) => ("West", .867f),
                            _ => throw new InvalidOperationException($"Unexpected operations station {transform.LocalPosition}")
                        };
                        remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipOperations" + desk.Item1, desk.Item2));
                        continue;
                    }
                    if (family == Family.Radio)
                    {
                        if (id == "AU14DropshipRadioSet")
                            remaining.Add((SEntMan.GetNetEntity(uid), new EntityCoordinates(transform.ParentUid,
                                transform.LocalPosition + Vector2.UnitX), "CMU3DMohawkDropshipRadio", 1.3625f));
                        continue;
                    }
                    if (family == Family.Coffee)
                    {
                        if (id == "CMUMugRack")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipMugRack", 0f));
                        if (id == "RMCCoffeeMachine")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DCoffeeMachineCloud", .862f));
                        continue;
                    }
                    if (family == Family.WallCameras)
                    {
                        if (id == "CMUSurveillanceCameraBush")
                        {
                            var facing = transform.LocalPosition.Y < -10f ? "South" :
                                transform.LocalPosition.X < -10f ? "North" : "West";
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DMapShipCameraSweep" + facing, 1.92f));
                        }
                        continue;
                    }
                    if (family == Family.Rugs)
                    {
                        const string prefix = "CMUHunterShipOverlayHybrisafloorsRugColorable";
                        if (id.StartsWith(prefix, StringComparison.Ordinal) && id.EndsWith("Tint756e6a", StringComparison.Ordinal))
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DHunterRug" + id[prefix.Length..^10], 0f));
                        continue;
                    }
                    if (family == Family.Lockers)
                    {
                        if (id is "CMLockerCargo" or "CMLockerCMO" or "CMLockerCMP" or "CMLockerCommander" or
                            "CMLockerCommanderSecure" or "CMLockerCommanderSecureFilled" or "CMLockerPilot" or
                            "CMLockerQM" or "CMLockerStaff")
                        {
                            var suffix = id == "CMLockerCommanderSecureFilled" ? "CommanderSecure" : id["CMLocker".Length..];
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipLocker" + suffix, 0f));
                        }
                        continue;
                    }
                    if (family == Family.Timer)
                    {
                        if (id == "RMCCatClock")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipCatClock", 2.05f));
                        if (id == "BrigTimer")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipBrigTimer", 1.8925f));
                        continue;
                    }
                    if (family == Family.Shuttle)
                    {
                        if (id is "CMComputerDropshipNavigationERTCLFThirdParty" or "CMComputerDropshipNavigationERTTSEThirdParty")
                        {
                            var suffix = id.EndsWith("CLFThirdParty", StringComparison.Ordinal) ? "CLF" : "TSE";
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipRelief" + suffix, 0f));
                            continue;
                        }
                        var bay = id switch
                        {
                            "CMComputerDropshipCamerasAlamo" => "Consoleleft",
                            "CMComputerDropshipNavigationThirdParty" or "CMComputerDropshipNavigation" => "Console",
                            "CMComputerDropshipNavigationOldThirdParty" => "Consoleold",
                            "CMComputerDropshipNavigationERTThirdParty" => "Syndishuttle",
                            _ => null
                        };
                        if (bay != null)
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipShuttle" + bay, 0f));
                        continue;
                    }
                    if (family == Family.Gym)
                    {
                        var equipment = id switch
                        {
                            "CMUFitnessWeightsBench" => "CMU3DShipGymBench",
                            "CMUFitnessWeightLifter" => "CMU3DShipGymLifter",
                            "CMUTreadmill" => "CMU3DShipTreadmillEast",
                            "CMUFitnessPunchingBag" => "CMU3DShipGymBag",
                            _ => null
                        };
                        if (id == "CMUTreadmill")
                        {
                            var belt = SEntMan.GetComponent<Content.Shared.CMU14.Gym.CMUTreadmillComponent>(uid);
                            Assert.That(belt.Other, Is.Not.Null);
                            var rear = SEntMan.GetComponent<TransformComponent>(belt.Other!.Value);
                            Assert.That(rear.LocalPosition.X, Is.EqualTo(transform.LocalPosition.X - 1).Within(.00001f));
                            Assert.That(rear.LocalPosition.Y, Is.EqualTo(transform.LocalPosition.Y).Within(.00001f));
                        }
                        if (equipment != null)
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, equipment,
                                id == "CMUFitnessPunchingBag" ? 2.75f - 30f / 14f : 0f));
                        continue;
                    }
                    if (family == Family.Suits)
                    {
                        if (id != "CMUSuitStorageUnitCompressionUSCM")
                            continue;
                        var locker = SEntMan.GetComponent<EntityStorageComponent>(uid);
                        Assert.That(locker.Open, Is.False, id);
                        var stored = locker.Contents.ContainedEntities.Select(e =>
                            SEntMan.GetComponent<MetaDataComponent>(e).EntityPrototype?.ID).ToArray();
                        Assert.That(stored.Count(item => item == "RMCSuitEVAUNMC"), Is.EqualTo(10), id);
                        Assert.That(stored.Count(item => item == "RMCHelmetEVAUNMC"), Is.EqualTo(10), id);
                        remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipSuitStorage", 0f));
                        continue;
                    }
                    if (family == Family.Mohawk)
                    {
                        if (freightModels.TryGetValue(id, out var station))
                        {
                            // Look from the aft landing pad. The print owner is off the hull.
                            var underside = station.StartsWith("CMU3DMohawkBelly", StringComparison.Ordinal);
                            var at = underside
                                ? new EntityCoordinates(transform.ParentUid, new Vector2(-3.5f, -6.5f))
                                : transform.Coordinates;
                            var height = underside ? 2.72f :
                                station.StartsWith("CMU3DMohawkNanoMed", StringComparison.Ordinal) ? 1f : 0f;
                            remaining.Add((SEntMan.GetNetEntity(uid), at, station, height));
                        }
                        continue;
                    }
                    if (family == Family.Infirmary)
                    {
                        if (id == "CMUHunterShipPlacedBaseMachinePoweredSouthOffset15x15")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DHunterIVStand", 0f));
                        if (id == "CMUHunterShipPlacedCryoPodPredCellSouthOffset1x16")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DHunterCryoCell", 0f));
                        continue;
                    }
                    if (family == Family.Library)
                    {
                        if (id.StartsWith("CMUHunterShipBookcaseBookRandomx", StringComparison.Ordinal))
                        {
                            var books = SEntMan.GetComponent<Content.Shared.Storage.StorageComponent>(uid).Container.ContainedEntities;
                            var count = id[^1] - '0';
                            Assert.That(books.Count, Is.EqualTo(count), id);
                            Assert.That(books.All(b => SEntMan.GetComponent<MetaDataComponent>(b).EntityPrototype?.ID == "BookRandom"));
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates,
                                count == 7 ? "CMU3DHunterBookcase" : "CMU3DHunterBookcaseRaisedDeck", count == 7 ? 0f : .054f));
                        }
                        else if (id.StartsWith("CMUHunterShipPlacedCMPaperBinPaperBin1SouthOffset", StringComparison.Ordinal))
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates,
                                "CMU3DHunterPaperBin" + id.Split("Offset")[1], .862f));
                        continue;
                    }
                    if (family == Family.Trays)
                    {
                        if (id == "CMUHunterShipPlacedCMHydroponicsTrayYautjaTraySouth")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DHunterGrowingTray", 0f));
                        continue;
                    }
                    if (family == Family.Kitchen)
                    {
                        if (!freightModels.TryGetValue(id, out var kitchenModel) || transform.ParentUid != transform.GridUid)
                            continue;
                        var onGrate = save == "HunterShip/huntership";
                        remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates,
                            onGrate ? kitchenModel + "RaisedDeck" : kitchenModel, onGrate ? .05f : 0f));
                        continue;
                    }
                    if (family == Family.Freight)
                    {
                        if (!freightModels.TryGetValue(id, out var freight) || transform.ParentUid != transform.GridUid)
                            continue;
                        if (id.StartsWith("CMUHunterShipObjStructureClosetCrate", StringComparison.Ordinal))
                        {
                            var steel = SEntMan.GetComponent<EntityStorageComponent>(uid);
                            Assert.That(steel.Open, Is.False, id);
                            Assert.That(steel.Contents.ContainedEntities.Count,
                                Is.EqualTo(id.EndsWith("ClosedBasicSouth", StringComparison.Ordinal) ? 3 : 5), id);
                        }
                        // The saved case begins on rack 101916. Before the first viewport
                        // refresh the live unanchored case settles south of the rack.
                        if (freight == "CMU3DHunterFreightSecureCrateStrapped" &&
                            transform.LocalPosition == new Vector2(37.5f, 61.5f))
                            recycler = SEntMan.GetNetEntity(uid);
                        remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, freight,
                            id.StartsWith("CMUHunterShipPlacedCMUYautja", StringComparison.Ordinal) ? .682f :
                            id.StartsWith("CMUHunterShipPlacedRollerBedSpawnFolded", StringComparison.Ordinal)
                                ? id.Split("Offset")[1] switch
                                {
                                    "0x7" => .752f,
                                    "2x0" => 1.03725f,
                                    "Neg2x3" => .894625f,
                                    "1x0" => 1.03725f,
                                    "1x8" => .752f,
                                    "Neg2x5" => .894625f,
                                    _ => throw new System.InvalidOperationException(id),
                                }
                                : 0f));
                        continue;
                    }
                    if (save.StartsWith("HunterShip/", StringComparison.Ordinal))
                    {
                        const string prefix = "CMUHunterShipPlaced";
                        if (!id.StartsWith(prefix, StringComparison.Ordinal))
                            continue;
                        var item = id[prefix.Length..];
                        if (family == Family.Sinks)
                        {
                            const string sink = "BaseStructureSinkEmptiedAnimation";
                            if (!item.StartsWith(sink, StringComparison.Ordinal))
                                continue;
                            var facing = item[sink.Length..].Split("Offset")[0];
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates,
                                "CMU3DHunterSink" + facing, 1f));
                            continue;
                        }
                        if (family == Family.Showers)
                        {
                            if (!item.StartsWith("BaseMachinePoweredShower", StringComparison.Ordinal))
                                continue;
                            var facing = item["BaseMachinePoweredShower".Length..].Split("Offset")[0];
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates,
                                "CMU3DHunterShower" + facing, 1.28f));
                            continue;
                        }
                        if (family == Family.Appliances)
                        {
                            string[] machineTypes = ["CMAutolathe", "CMChemMaster", "CMOperatingTable", "CMVendorDinnerware",
                                "CMVendorNutri", "CMVendorSeeds", "RecyclerGrinder", "RMCChemDispenserGround", "CMMicrowave"];
                            if (!machineTypes.Any(s => item.StartsWith(s, StringComparison.Ordinal)))
                                continue;
                            var elevation = item switch
                            {
                                "CMAutolatheAutolatheSouth" when save == "HunterShip/huntership" => .054f,
                                "RecyclerGrinderSouthOffsetNeg2x3" => .05f,
                                "CMMicrowaveLockedPoweredMwSouthOffset0x10" => .862f,
                                _ => 0f
                            };
                            var raised = elevation is .05f or .054f;
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates,
                                "CMU3DHunterAppliance" + item + (raised ? "RaisedDeck" : ""), elevation));
                            continue;
                        }
                        if (family == Family.Tanks)
                        {
                            var variant = item switch
                            {
                                "WeldingFuelTankFullWeldtankSouth" when transform.LocalPosition == new Vector2(59.5f, 70.5f) => "FuelWindow",
                                "WeldingFuelTankFullWeldtankSouth" => "Fuel",
                                "WaterTankFullWatertankSouthOffset1x0" => "WaterOffset",
                                "WaterTankFullWatertankSouth" when transform.LocalPosition == new Vector2(67.5f, 48.5f) => "WaterRaisedDeck",
                                "WaterTankFullWatertankSouth" => "Water",
                                _ => null
                            };
                            if (variant != null)
                                remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates,
                                    "CMU3DHunterTank" + variant, variant == "WaterRaisedDeck" ? .054f : 0f));
                            continue;
                        }
                        if (family == Family.Settings)
                        {
                            string[] stems = ["FoodPlateTray", "BaseItemTray", "BaseItemPlate", "ForkFork", "SpoonSpoon",
                                "FoodBreadMeatXeno", "FoodPieXeno", "KitchenKnifeKnife"];
                            if (!stems.Any(s => item.StartsWith(s, StringComparison.Ordinal)) ||
                                transform.LocalPosition == new Vector2(60.5f, 61.5f) ||
                                transform.LocalPosition == new Vector2(39.5f, 61.5f))
                                continue;
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates,
                                "CMU3DHunterShelfSetting" + item, SettingHeight(item, transform.LocalPosition)));
                            continue;
                        }
                        if (family == Family.Props)
                        {
                            if (id.StartsWith(prefix + "DrinkGlassGlassEmpty", StringComparison.Ordinal) ||
                                id == prefix + "BaseItemVialSouth")
                                remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates,
                                    "CMU3DHunterBarProp" + item, SettingHeight(item, transform.LocalPosition)));
                            continue;
                        }
                        if (id.StartsWith(prefix + "RMCKitchenReagentGrinder", StringComparison.Ordinal) ||
                            id.StartsWith(prefix + "CMDispenser", StringComparison.Ordinal))
                        {
                            var bottom = id.Contains("Processor", StringComparison.Ordinal) ? 0f : .862f;
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates,
                                "CMU3DHunterBar" + item, bottom));
                        }
                        continue;
                    }
                    if (tandem)
                    {
                        if (id == "AU14GovforComputerDropshipPilotSmall")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipLexingtonPilotSouth", .72f));
                        if (id == "AU14GovforComputerDropshipWeaponsSmall")
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipLexingtonWeaponsSouth", .70f));
                        continue;
                    }
                    if (family == Family.Watch)
                    {
                        var almayer = save == "Legacy/almayer_rucm";
                        var (variant, height) = id switch
                        {
                            "RMCTechTreeConsole" when !almayer => ("Techweb", 0f),
                            "RMCTechTreeConsole" when transform.LocalPosition.X > 0 => ("TechwebAIWall", 0f),
                            "RMCTechTreeConsole" => ("TechwebGrate", .035f),
                            "RMCOverwatchConsoleRotating" => ("WatchEast", .862f),
                            "RMCOverwatchConsole" when almayer => ("WatchWest", .862f),
                            "RMCOverwatchConsole" => ("WatchNorth", 0f),
                            "RMCSupplyDropConsole" when almayer => ("SupplySouthWall", .862f),
                            "RMCSupplyDropConsole" => ("SupplyEast", 0f),
                            _ => (null, 0f)
                        };
                        if (variant != null)
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShip" + variant, height));
                        continue;
                    }
                    if (family == Family.Stock)
                    {
                        if (id is "AU14AllianceConsoleGovfor" or "RMCSecurityRecordsConsole")
                        {
                            var records = id == "RMCSecurityRecordsConsole";
                            remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates,
                                records ? "CMU3DShipRecordsSouth" : "CMU3DShipAllianceSouth", .862f));
                            continue;
                        }
                        if (id is not ("RMCComputerIntelGovfor" or "CMURequisitionsStockConsole"))
                            continue;
                        var variant = (id, save) switch
                        {
                            ("RMCComputerIntelGovfor", "Legacy/daybreak") => "IntelWestWall",
                            ("CMURequisitionsStockConsole", "Legacy/station") => "StockSouthWall",
                            ("RMCComputerIntelGovfor", _) => "IntelSouth",
                            _ => "StockSouth"
                        };
                        remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipStockTerminal" + variant, .862f));
                        continue;
                    }
                    var model = id switch
                    {
                        "CMUIDComputerGovfor" or "CMUCallsignConsoleGovfor" => "IdTerminalSouth",
                        "CMUStationAlertComputer" => "StationAlertTerminalSouth",
                        "CMUMonitorCameraBush" => "CameraTerminalSouth",
                        "CMUTacticalMapComputerGovfor" => "Map",
                        _ => null
                    };
                    if (model != null)
                        remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DShipDesk" + model, .862f));
                }
                Assert.That(remaining.Count, Is.EqualTo(expected));
                if (family == Family.Freight && save.EndsWith("_lower", StringComparison.Ordinal))
                    Assert.That(recycler.HasValue, Is.True, "Saved recycler on rack 101916");
                observer = SSpawnAtPosition("MobHuman", remaining[0].Location);
                Server.PlayerMan.SetAttachedEntity(session, observer);
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await Client.WaitPost(() => library ??= Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld());
            while (remaining.Count > 0)
            {
                var center = remaining[0].Location;
                var group = remaining.Where(e => e.Location.EntityId == center.EntityId &&
                    Vector2.Distance(e.Location.Position, center.Position) <= 4).ToList();
                remaining.RemoveAll(group.Contains);
                await Server.WaitPost(() => Server.System<SharedTransformSystem>().SetCoordinates(observer, center));
                await RunTicksSync(12);
                await Pair.RunUntilSynced();
                await Client.WaitAssertion(() =>
                {
                    CMU3DHunterMortuaryTest.FinishViewportRefresh(Client.System<CMU3DLiveSceneSystem>());
                    var view = (CMU3DSceneControl)Client.ResolveDependency<IEyeManager>().MainViewport!;
                    var snapshot = CMU3DLiveSceneTest.Snapshot(view);
                    foreach (var (net, _, name, bottom) in group)
                    {
                        var uid = CEntMan.GetEntity(net);
                        if (net == recycler)
                        {
                            var settled = CEntMan.GetComponent<TransformComponent>(uid).LocalPosition;
                            Assert.That(settled.X, Is.EqualTo(37.5f).Within(.02f), name);
                            Assert.That(61.5f - settled.Y, Is.InRange(.62f, .75f), name);
                        }
                        var model = CProtoMan.Index(new ProtoId<CMU3DModelPrototype>(name));
                        var stock = CEntMan.GetComponent<SpriteComponent>(uid);
                        var visible = stock.AllLayers.Cast<SpriteComponent.Layer>()
                            .Where(l => l.Visible && (family != Family.Televisions || l.State.IsValid || l.Texture != null))
                            .ToArray();
                        if (family == Family.ReliefLights)
                        {
                            Assert.That(visible.Length, Is.EqualTo(1));
                            var light = model.PoweredLightStates[visible[0].State.Name];
                            var fitted = snapshot.Where(p => p.Source == uid).ToArray();
                            Assert.That(fitted.Length, Is.EqualTo(light.Parts.Count));
                            var pos = Client.System<SharedTransformSystem>().GetWorldPosition(uid) - view.SceneOrigin;
                            var rotation = (float) Client.System<SharedTransformSystem>().GetWorldRotation(uid).Theta;
                            var normal = new Vector2(MathF.Sin(rotation), -MathF.Cos(rotation));
                            var reach = fitted.Max(p => (p.Center.X - pos.X) * normal.X + (p.Center.Y - pos.Y) * normal.Y +
                                MathF.Abs(normal.X) * p.AxisAlignedHalfSize.X + MathF.Abs(normal.Y) * p.AxisAlignedHalfSize.Y);
                            Assert.That(reach, Is.EqualTo(.5f).Within(.00002f));
                            continue;
                        }
                        if (family == Family.Cooler)
                        {
                            var fitted = snapshot.Where(p => p.Source == uid).ToArray();
                            Assert.That(fitted.Min(p => p.Center.Z - p.HalfSize.Z), Is.EqualTo(bottom).Within(.00002f));
                            Assert.That(name, Is.EqualTo("CMU3DShipFreezer"));
                            Assert.That(visible.Length, Is.EqualTo(2));
                            Assert.That(visible[0].State.Name, Is.AnyOf("freezerOff", "freezerOn"));
                            Assert.That(visible[1].State.Name, Is.EqualTo("pipe"));
                            Assert.That(visible[1].Color, Is.EqualTo(Color.FromHex("#0335FC")));
                            var connector = CProtoMan.Index(new ProtoId<CMU3DModelPrototype>("CMU3DShipFreezerPipe0"));
                            var frame = model.SpriteStates[visible[0].State.Name].Frames[visible[0].AnimationFrame];
                            Assert.That(fitted.Length, Is.EqualTo(frame.Parts.Count + connector.Parts.Count));
                            Assert.That(fitted.Max(p => p.Center.Z + p.HalfSize.Z), Is.EqualTo(.838f).Within(.00002f));
                            continue;
                        }
                        if (name == "CMU3DShipAirAlarmSouth")
                        {
                            Assert.That(visible[0].State.Name, Is.EqualTo("base"));
                            var count = model.Parts.Count;
                            foreach (var overlay in visible.Skip(1))
                            {
                                var stateName = overlay.State.Name;
                                Assert.That(stateName, Is.AnyOf("alarm0", "alarm1", "alarm2", "panel"));
                                count += model.SpriteStates[stateName].Frames[overlay.AnimationFrame].Parts
                                    .Count(p => p.Label == stateName);
                            }
                            var fitted = snapshot.Where(p => p.Source == uid).ToArray();
                            Assert.That(fitted.Length, Is.EqualTo(count));
                            var hub = Client.System<SharedTransformSystem>().GetWorldPosition(uid) - view.SceneOrigin;
                            Assert.That(fitted.Max(p => p.Center.Y + p.AxisAlignedHalfSize.Y) - hub.Y,
                                Is.EqualTo(-.478f).Within(.00003f));
                            Assert.That(fitted.Max(p => p.Center.Z + p.HalfSize.Z), Is.EqualTo(1.58f).Within(.00003f));
                            continue;
                        }
                        if (family == Family.Dispense)
                        {
                            var top = snapshot.Where(b => b.Source == uid).ToArray();
                            Assert.That(top.Max(p => p.Center.Z + p.HalfSize.Z), Is.EqualTo(.87f).Within(.00001f));
                            Assert.That(top.Min(p => p.Center.Z - p.HalfSize.Z), Is.EqualTo(0f).Within(.00001f));
                            var pivot = Client.System<SharedTransformSystem>().GetWorldPosition(uid);
                            var shutter = CEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                            var found = 0;
                            while (shutter.MoveNext(out var door, out var meta, out var doorTransform))
                            {
                                if (meta.EntityPrototype?.ID != "RMCShutterHybrisa" ||
                                    doorTransform.ParentUid != CEntMan.GetComponent<TransformComponent>(uid).ParentUid ||
                                    Vector2.DistanceSquared(Client.System<SharedTransformSystem>().GetWorldPosition(door), pivot) > .00001f)
                                    continue;
                                var stop = snapshot.Where(p => p.Source == door).Min(p => p.Center.Z - p.HalfSize.Z);
                                Assert.That(stop, Is.InRange(.85999f, .87001f));
                                found++;
                            }
                            Assert.That(found, Is.EqualTo(1));
                            continue;
                        }
                        if (name == "CMU3DBushGravityGenerator")
                        {
                            var lit = visible[0].State.Name == "on";
                            Assert.That(visible[0].State.Name, Is.AnyOf("on", "off"));
                            Assert.That(visible.Length, Is.EqualTo(lit ? 2 : 1));
                            if (lit)
                                Assert.That(visible[1].State.Name, Is.EqualTo("activated"));
                            var frame = model.SpriteStates[visible[0].State.Name].Frames[lit ? visible[1].AnimationFrame : 0];
                            var generator = snapshot.Where(b => b.Source == uid).ToArray();
                            Assert.That(generator.Length, Is.EqualTo(frame.Parts.Count));
                            Assert.That(generator.Min(p => p.Center.Z - p.HalfSize.Z), Is.EqualTo(bottom).Within(.00001f));
                            continue;
                        }
                        var medical = name.StartsWith("CMU3DMohawkNanoMed", StringComparison.Ordinal);
                        if (name == "CMU3DShipBrigTimer")
                        {
                            Assert.That(visible.Length, Is.EqualTo(7), name);
                            foreach (var glyph in visible.Skip(1))
                                Assert.That(CMU3DLiveSceneSystem.TimerGlyph(glyph.State.Name), Is.GreaterThanOrEqualTo(0));
                        }
                        else if (name == "CMU3DShipMugRack")
                        {
                            Assert.That(visible.Length, Is.EqualTo(2), name);
                            Assert.That(visible[0].State.Name, Is.EqualTo("mug-rack"));
                        }
                        else if (family is Family.Lockers or Family.CommandCase)
                        {
                            Assert.That(visible.Length, Is.EqualTo(3), name);
                            Assert.That(visible[0].State.Name, Is.EqualTo("base"), name);
                            Assert.That(visible[1].State.Name, Is.EqualTo("closed"), name);
                            Assert.That(visible[2].State.Name, Is.AnyOf("locked", "unlocked"), name);
                        }
                        else if (family == Family.Suits)
                        {
                            Assert.That(visible.Length, Is.InRange(1, 2), name);
                            if (visible.Length == 2)
                                Assert.That(visible[1].State.Name, Is.AnyOf("locked", "unlocked"), name);
                        }
                        else if (medical)
                        {
                            Assert.That(visible.Length, Is.EqualTo(2), name);
                            Assert.That(visible[0].State.Name, Is.EqualTo("off"));
                        }
                        else if (family == Family.Cores && name != "CMU3DShipCommsArray")
                        {
                            Assert.That(visible.Length, Is.InRange(1, 2), name);
                            Assert.That(visible[0].State.Name, Is.EqualTo("hydra-off"));
                            if (visible.Length == 2)
                                Assert.That(visible[1].State.Name, Is.EqualTo("hydra"));
                        }
                        else if (name == "CMU3DShipSmartFridge")
                        {
                            var states = visible.Select(l => l.State.Name).ToArray();
                            Assert.That(states[0], Is.EqualTo("off"));
                            var withoutCover = states.Where(s => s != "panel");
                            if (states.Contains("smartfridge"))
                                Assert.That(withoutCover, Is.EqualTo(new[] { "off", "smartfridge", "smartfridge_open", "smartfridge_door" }));
                            else
                                Assert.That(withoutCover, Is.EqualTo(new[] { "off" }));
                        }
                        else if (family == Family.Microwaves)
                        {
                            Assert.That(stock.Offset, Is.EqualTo(new Vector2(0, .2f)));
                            Assert.That(visible.Length, Is.InRange(1, 2), name);
                            Assert.That(visible[0].State.Name, Is.AnyOf("mw0", "mw"), name);
                            if (visible.Length == 2)
                                Assert.That(visible[1].State.Name, Is.EqualTo("mw_unlit"), name);
                        }
                        else if (family == Family.Vendors)
                        {
                            Assert.That(visible[0].State.Name, Is.EqualTo("off"), name);
                            Assert.That(visible.Length, Is.InRange(1, 3), name);
                            if (name != "CMU3DShipEquipmentVendor")
                            {
                                Assert.That(visible.Length, Is.EqualTo(2), name);
                                Assert.That(visible[1].State.Name, Is.EqualTo("normal-unshaded"), name);
                                Assert.That(visible[1].ShaderPrototype,
                                    Is.EqualTo(name == "CMU3DShopCabinetShipChess" ? null : "unshaded"), name);
                            }
                        }
                        else if (family == Family.Cells)
                        {
                            Assert.That(visible.Length, Is.InRange(1, 2), name);
                            Assert.That(visible[0].State.Name, Is.EqualTo("empty"), name);
                            if (visible.Length == 2)
                                Assert.That(visible[1].State.Name, Is.AnyOf("light-off", "light-empty"), name);
                        }
                        else if (family == Family.MopCart)
                        {
                            Assert.That(visible.Length, Is.EqualTo(2), name);
                            Assert.That(visible[0].State.Name, Is.EqualTo("mopbucket"));
                            Assert.That(visible[1].Color, Is.EqualTo(Color.FromHex("#0064C8")));
                        }
                        else if (family == Family.Water)
                        {
                            Assert.That(visible.Length, Is.EqualTo(2), name);
                            Assert.That(visible[1].State.Name, Is.EqualTo("highwatertank-2-7"));
                            Assert.That(visible[1].Color, Is.EqualTo(Color.FromHex("#0064C8")));
                        }
                        else if (family == Family.Tanks)
                        {
                            Assert.That(visible.Length, Is.EqualTo(2), name);
                            var water = model.ReferenceState == "watertank";
                            Assert.That(visible[1].State.Name, Is.EqualTo(water ? "watertank-2-5" : "fueltank-2-3"));
                            Assert.That(visible[1].Color, Is.EqualTo(Color.FromHex(water ? "#0064C8" : "#660000")));
                        }
                        else if (name == "CMU3DHunterIVStand")
                        {
                            Assert.That(visible.Length, Is.EqualTo(2), name);
                            Assert.That(visible[0].Color, Is.EqualTo(Color.FromHex("#9BB1BE")));
                            Assert.That(visible[1].State.Name, Is.EqualTo("reagent0"));
                        }
                        else if (name.StartsWith("CMU3DHunterBookcase", StringComparison.Ordinal))
                        {
                            Assert.That(visible.Length, Is.EqualTo(2), name);
                            Assert.That(visible[0].State.Name, Is.EqualTo("book-0"), name);
                        }
                        else if (family is Family.Mixers or Family.Televisions || family == Family.Lab && name != "CMU3DShipLabScanner")
                        {
                            Assert.That(visible.Length, Is.InRange(1, 2), name);
                            Assert.That(visible[0].State.Name, Is.EqualTo(model.ReferenceState), name);
                            if (visible.Length == 2)
                                Assert.That(visible[1].State.Name, Is.EqualTo(model.ReferenceState switch
                                {
                                    "base" => "onlight",
                                    "mixer_empty" => "mixer_screen",
                                    "industry_mixer0_nopower" => "industry_mixer0_screen",
                                    "television" => "detective_television",
                                    "television_wall" => "television_wallscreen",
                                    _ => "multimonitormedium_on"
                                }), name);
                        }
                        else if (family == Family.Plant)
                        {
                            if (name == "CMU3DMapGasCanisterLiquidOxygen")
                                Assert.That(visible.Select(l => l.State.Name), Is.EquivalentTo(new[] { "blue", "unlocked", "can-o3" }));
                            else
                            {
                                Assert.That(visible.Length, Is.EqualTo(1));
                                Assert.That(visible[0].State.Name, Is.AnyOf("recycler-o0", "recycler-o1"));
                            }
                        }
                        else if (family == Family.Assembly)
                        {
                            // The construction visualizer repeats the stock frame on its overlay.
                            Assert.That(visible.Length, Is.EqualTo(2), name);
                            Assert.That(visible.All(l => l.State.Name == "as_0"), Is.True, name);
                        }
                        else if (family != Family.Appliances)
                            Assert.That(visible.Length, Is.EqualTo(1), name);
                        var shelf = name.StartsWith("CMU3DHunterBookcase", StringComparison.Ordinal);
                        var layer = family is Family.Cores or Family.MopCart or Family.Lab or Family.Mixers or Family.Televisions or Family.Appliances or Family.Lockers or Family.CommandCase || name == "CMU3DShipMugRack" || shelf || medical ? visible.Last() : visible[0];
                        if (name == "CMU3DMapGasCanisterLiquidOxygen")
                            layer = visible.Single(l => l.State.Name == "can-o3");
                        if (family == Family.Vendors)
                            layer = visible.Last(l => l.State.Name != "panel");
                        var state = shelf && CEntMan.GetComponent<MetaDataComponent>(uid).EntityPrototype?.ID ==
                            "CMUHunterShipBookcaseBookRandomx8" ? "book-4" : model.ReferenceState;
                        if (family == Family.CommandCase)
                            state = save == "Legacy/station" ? "unlocked" : "locked";
                        if (family is not (Family.Plant or Family.Cores or Family.Microwaves or Family.Lockers or Family.Televisions or Family.Mixers or Family.Lab or Family.Vendors) || name == "CMU3DShipLabScanner")
                            Assert.That(layer.State.Name, Is.EqualTo(state), name);
                        var parts = snapshot.Where(b => b.Source == uid).ToArray();
                        if (family == Family.Bank)
                        {
                            Assert.That(bank.Count, Is.EqualTo(6));
                            foreach (var (source, entity) in bank)
                            {
                                var peer = CEntMan.GetEntity(entity);
                                Assert.That(CEntMan.GetComponent<MetaDataComponent>(peer).EntityPrototype?.ID, Is.EqualTo(source));
                                Assert.That(CEntMan.GetComponent<SpriteComponent>(peer).Offset, Is.EqualTo(new Vector2(.5f, 0)));
                                Assert.That(snapshot.Any(b => b.Source == peer), Is.EqualTo(peer == uid), source);
                            }
                            Assert.That(parts.Length, Is.EqualTo(model.Parts.Count), name);
                        }
                        if (name == "CMU3DShipBrigTimer")
                        {
                            var ink = visible.Skip(1).Sum(glyph => BitOperations.PopCount(
                                (uint) CMU3DLiveSceneSystem.TimerGlyph(glyph.State.Name)));
                            Assert.That(parts.Length, Is.EqualTo(model.Parts.Count + ink), name);
                        }
                        else if (name == "CMU3DShipSmartFridge")
                        {
                            var powered = visible.Any(l => l.State.Name == "smartfridge");
                            var count = model.SpriteStates[powered ? "smartfridge" : "off"].Frames[0].Parts.Count;
                            if (visible.Any(l => l.State.Name == "panel"))
                                count += model.SpriteStates["panel"].Frames[0].Parts.Count;
                            Assert.That(parts.Length, Is.EqualTo(count));
                            var hub = Client.System<SharedTransformSystem>().GetWorldPosition(uid) - view.SceneOrigin;
                            Assert.That(parts.Min(p => p.Center.Y - p.AxisAlignedHalfSize.Y) - hub.Y, Is.GreaterThan(.145f));
                        }
                        else if (family == Family.Microwaves)
                        {
                            var count = visible.Sum(l => model.SpriteStates[l.State.Name].Frames[0].Parts.Count);
                            Assert.That(parts.Length, Is.EqualTo(count), name);
                        }
                        else if (family == Family.Rugs)
                        {
                            Assert.That(parts.Length, Is.EqualTo(1), name);
                            Assert.That(parts[0].HalfSize.Z, Is.EqualTo(.003f).Within(.00001f));
                        }
                        else if (name == "CMU3DShipGymLifter")
                        {
                            // The idle machine includes the static frame and the resting arms.
                            Assert.That(layer.State.Name, Is.EqualTo("fitnesslifter"));
                            var arms = model.SpriteStates["fitnesslifter_rest"].Frames.Single().Parts;
                            Assert.That(parts.Length, Is.EqualTo(model.Parts.Count + arms.Count), name);
                        }
                        else if (family is Family.Prints or Family.Arv || model.Folded || name.StartsWith("CMU3DMohawkBelly", StringComparison.Ordinal))
                        {
                            Assert.That(layer.ActualState!.DelayCount, Is.EqualTo(1));
                            Assert.That(parts.Length, Is.EqualTo(model.Parts.Count), name);
                        }
                        else
                        {
                            var frames = model.SpriteStates[layer.State.Name].Frames;
                            Assert.That(layer.ActualState!.DelayCount, Is.EqualTo(frames.Count));
                            var cover = family == Family.Vendors && visible.Any(l => l.State.Name == "panel") ? 1 : 0;
                            Assert.That(frames.Any(frame => frame.Parts.Count + cover == parts.Length), Is.True, name);
                        }
                        if (name == "CMU3DShipGymLifter")
                        {
                            // The tower and arms use solid colors sampled from the stock frame.
                            Assert.That(parts.All(b => b.SurfaceIndex == 0), Is.True, name);
                            Assert.That(parts.Select(b => b.Color).Distinct().Count(), Is.GreaterThan(1), name);
                        }
                        else
                            Assert.That(parts.Any(b => b.SurfaceIndex != 0), Is.True, name);
                        if (family == Family.Elevator)
                        {
                            var centerXY = Client.System<SharedTransformSystem>().GetWorldPosition(uid) - view.SceneOrigin;
                            var platform = parts.Single(b => Math.Abs(b.HalfSize.Z - .075f) < .00001f);
                            Assert.That(platform.Center.Z + platform.HalfSize.Z, Is.EqualTo(-.92f).Within(.00001f));
                            Assert.That(platform.HalfSize.X, Is.EqualTo(2.375f).Within(.00001f));
                            Assert.That(platform.HalfSize.Y, Is.EqualTo(2.375f).Within(.00001f));
                            var slabs = snapshot.Where(b => b.Source == null &&
                                Math.Abs(b.Center.Z + b.HalfSize.Z) < .00001f).ToArray();
                            for (var i = -3; i <= 3; i++)
                            for (var j = -3; j <= 3; j++)
                            {
                                var point = centerXY + new Vector2(i, j);
                                Assert.That(slabs.Any(b => Math.Abs(b.Center.X - point.X) < b.HalfSize.X &&
                                    Math.Abs(b.Center.Y - point.Y) < b.HalfSize.Y),
                                    Is.EqualTo(Math.Abs(i) == 3 || Math.Abs(j) == 3), $"Slab at {i}, {j}");
                            }
                        }
                        if (name == "CMU3DShipEquipmentVendor")
                        {
                            var hub = Client.System<SharedTransformSystem>().GetWorldPosition(uid) - view.SceneOrigin;
                            Assert.That(parts.Max(p => p.Center.Y + p.AxisAlignedHalfSize.Y) - hub.Y,
                                Is.EqualTo(bottom > 0 ? .35f : .048f).Within(.00003f), name);
                        }
                        if (family == Family.Cells)
                        {
                            var hub = Client.System<SharedTransformSystem>().GetWorldPosition(uid) - view.SceneOrigin;
                            Assert.That(parts.Min(p => p.Center.Y - p.AxisAlignedHalfSize.Y) - hub.Y,
                                Is.EqualTo(-.453125f).Within(.00003f), name);
                            Assert.That(parts.Max(p => p.Center.Y + p.AxisAlignedHalfSize.Y) - hub.Y,
                                Is.EqualTo(-.21875f).Within(.00003f), name);
                        }
                        if (family == Family.Mixers)
                        {
                            var origin = Client.System<SharedTransformSystem>().GetWorldPosition(uid) - view.SceneOrigin;
                            Assert.That(parts.Min(p => p.Center.Y - p.AxisAlignedHalfSize.Y) - origin.Y,
                                Is.EqualTo(-.38f).Within(.00002f), name);
                            Assert.That(parts.Max(p => p.Center.Y + p.AxisAlignedHalfSize.Y) - origin.Y,
                                Is.EqualTo(.35f).Within(.00002f), name);
                        }
                        if (family == Family.WallCameras)
                        {
                            var plane = name switch
                            {
                                "CMU3DMapShipCameraSweepSouth" => parts.Max(b => b.Center.Y + b.AxisAlignedHalfSize.Y) + view.SceneOrigin.Y + 11.978f,
                                "CMU3DMapShipCameraSweepNorth" => parts.Min(b => b.Center.Y - b.AxisAlignedHalfSize.Y) + view.SceneOrigin.Y + 7.022f,
                                _ => parts.Max(b => b.Center.X + b.AxisAlignedHalfSize.X) + view.SceneOrigin.X + 6.978f
                            };
                            Assert.That(plane, Is.EqualTo(0f).Within(.00002f), name);
                        }
                        if (name == "CMU3DShipTreadmillEast")
                        {
                            var hub = Client.System<SharedTransformSystem>().GetWorldPosition(uid) - view.SceneOrigin;
                            Assert.That(parts.Min(b => b.Center.X - b.HalfSize.X),
                                Is.EqualTo(hub.X - .90625f).Within(.00002f));
                        }
                        if (family is Family.Showers or Family.Sinks)
                        {
                            var pivot = Client.System<SharedTransformSystem>().GetWorldPosition(uid) - view.SceneOrigin;
                            var setback = name switch
                            {
                                "CMU3DHunterSinkEast" => parts.Max(b => b.Center.X + b.HalfSize.X) - pivot.X,
                                "CMU3DHunterShowerEast" => pivot.X - parts.Min(b => b.Center.X - b.HalfSize.X),
                                "CMU3DHunterShowerNorth" => pivot.Y - parts.Min(b => b.Center.Y - b.HalfSize.Y),
                                _ => parts.Max(b => b.Center.Y + b.HalfSize.Y) - pivot.Y,
                            };
                            Assert.That(setback, Is.EqualTo(.522f).Within(.00002f), name);
                        }
                        if (name.StartsWith("CMU3DShipStockTerminal", StringComparison.Ordinal) &&
                            name.EndsWith("Wall", StringComparison.Ordinal))
                        {
                            var pos = Client.System<SharedTransformSystem>().GetWorldPosition(uid) - view.SceneOrigin;
                            if (name.EndsWith("WestWall", StringComparison.Ordinal))
                                Assert.That(parts.Max(b => b.Center.X), Is.EqualTo(pos.X + .5205f).Within(.00002f));
                            else
                                Assert.That(parts.Max(b => b.Center.Y), Is.EqualTo(pos.Y - .4795f).Within(.00002f));
                        }
                        // The clock tail swings. The top of the casing stays fixed.
                        if (name == "CMU3DShipCatClock")
                            Assert.That(parts.Max(b => b.Center.Z + b.HalfSize.Z), Is.EqualTo(2.05f).Within(.00001f), name);
                        else
                            Assert.That(parts.Min(b => b.Center.Z - b.HalfSize.Z), Is.EqualTo(bottom).Within(.00001f), name);
                    }
                });
            }
        }
        finally
        {
            await Client.WaitPost(() =>
            {
                Client.System<CMU3DLiveSceneSystem>().Close();
                library?.Dispose();
            });
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, previous));
            if (root.IsValid())
                await Server.WaitPost(() => SEntMan.DeleteEntity(root));
        }
    }
}

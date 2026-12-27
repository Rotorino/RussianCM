using System.Linq;
using Content.IntegrationTests.Fixtures;
using Content.Server._RMC14.Xenonids.Hive;
using Content.Shared._RMC14.Xenonids.Construction.Events;
using Content.Shared._RMC14.Xenonids.Egg;
using Content.Shared._RMC14.Xenonids.Eye;
using Content.Shared._RMC14.Xenonids.Plasma;
using Content.Shared._RMC14.Xenonids.Weeds;
using Content.Shared.Actions;
using Content.Shared.Doors.Components;
using Content.Shared.Doors.Systems;
using Robust.Shared.GameObjects;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;
using Robust.Shared.Maths;

namespace Content.IntegrationTests.CMU14.Xenomorphs;

[TestFixture]
public sealed class CMURemoteWeedBlockingTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task QueenOviCannotWeedThroughWallsClosedDoorsOrBarricades()
    {
        var map = await Pair.CreateTestMap();
        NetEntity gridNet = default;
        var originTile = new Vector2i(0, 0);
        var basaltTile = new Vector2i(1, 0);
        var beyondBasaltTile = new Vector2i(2, 0);
        var metalWallTile = new Vector2i(-1, 0);
        var windowTile = new Vector2i(0, 1);
        var airlockTile = new Vector2i(0, -1);
        var resinDoorTile = new Vector2i(1, -1);
        var beyondResinDoorTile = new Vector2i(2, -1);
        var barricadeOriginTile = new Vector2i(0, 3);
        var barricadeEastTile = new Vector2i(1, 3);
        var barricadeNorthTile = new Vector2i(0, 4);
        var trappedOriginTile = new Vector2i(-3, 0);
        var trappedEscapeTile = new Vector2i(-4, 0);

        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            var weeds = Server.System<SharedXenoWeedsSystem>();
            var doors = Server.System<SharedDoorSystem>();
            var actions = Server.System<SharedActionsSystem>();
            var plasma = Server.System<XenoPlasmaSystem>();
            var hives = Server.System<XenoHiveSystem>();
            var xformSys = Server.System<SharedTransformSystem>();

            gridNet = SEntMan.GetNetEntity(map.Grid.Owner);
            var floor = new Tile(Server.ResolveDependency<ITileDefinitionManager>()["CMFloorSteel"].TileId);
            for (var x = -5; x <= 5; x++)
            for (var y = -3; y <= 5; y++)
                maps.SetTile(map.Grid, new Vector2i(x, y), floor);

            EntityCoordinates TileCoords(Vector2i tile) => maps.GridTileToLocal(map.Grid, map.Grid, tile);

            var hive = hives.CreateHive("Xenomorph");
            var queen = SSpawnAtPosition("CMXenoQueen", TileCoords(originTile));
            hives.SetHive(queen, hive);
            SEntMan.EnsureComponent<XenoAttachedOvipositorComponent>(queen);
            plasma.RegenPlasma(queen, 5000);
            Server.PlayerMan.SetAttachedEntity(ServerSession!, queen);

            SEntMan.EventBus.RaiseLocalEvent(queen, new QueenEyeActionEvent { Performer = queen });

            var source = SSpawnAtPosition("XenoWeedsSource", TileCoords(originTile));
            hives.SetHive(source, hive);
            var resinOrigin = SSpawnAtPosition("XenoWeeds", TileCoords(new Vector2i(1, -2)));
            hives.SetHive(resinOrigin, hive);
            weeds.AssignSource(resinOrigin, source);

            SSpawnAtPosition("CMUWallCharonsCrucibleRock", TileCoords(basaltTile));
            SSpawnAtPosition("CMWallMetal", TileCoords(metalWallTile));
            SSpawnAtPosition("CMWindowReinforcedAlmayer", TileCoords(windowTile));
            var airlock = SSpawnAtPosition("CMAirlock", TileCoords(airlockTile));
            doors.SetState(airlock, DoorState.Closed);

            var resinDoor = SSpawnAtPosition("DoorXenoResin", TileCoords(resinDoorTile));
            doors.SetState(resinDoor, DoorState.Closed);

            // Barricades placed on the East and North edges of barricadeOriginTile.
            var barricadeSource = SSpawnAtPosition("XenoWeedsSource", TileCoords(barricadeOriginTile));
            hives.SetHive(barricadeSource, hive);
            var eastBarricade = SSpawnAtPosition("CMBarricadeMetal", TileCoords(barricadeEastTile));
            xformSys.SetLocalRotation(eastBarricade, Angle.FromDegrees(270)); // West edge of (1, 3)
            var northBarricade = SSpawnAtPosition("CMBarricadeMetal", TileCoords(barricadeNorthTile));
            xformSys.SetLocalRotation(northBarricade, Angle.Zero); // South edge of (0, 4)

            // Existing weeds trapped under a closed marine airlock must not expand outward.
            var trappedWeeds = SSpawnAtPosition("XenoWeeds", TileCoords(trappedOriginTile));
            hives.SetHive(trappedWeeds, hive);
            weeds.AssignSource(trappedWeeds, source);
            var trappedAirlock = SSpawnAtPosition("CMAirlock", TileCoords(trappedOriginTile));
            doors.SetState(trappedAirlock, DoorState.Closed);

            var expandAction = actions.GetActions(queen).Single(a => actions.GetEvent(a) is XenoExpandWeedsActionEvent);
            void TryExpand(Vector2i target)
            {
                plasma.RegenPlasma(queen, 1000);
                var ev = new XenoExpandWeedsActionEvent
                {
                    Performer = queen,
                    Action = expandAction,
                    Target = TileCoords(target),
                };
                SEntMan.EventBus.RaiseLocalEvent(queen, ev);
            }

            // Cannot weed onto basalt wall, marine wall, window, or closed airlock.
            TryExpand(basaltTile);
            TryExpand(beyondBasaltTile);
            TryExpand(metalWallTile);
            TryExpand(windowTile);
            TryExpand(airlockTile);
            Assert.Multiple(() =>
            {
                Assert.That(weeds.GetWeedsOnFloor(map.Grid, TileCoords(basaltTile)), Is.Null,
                    "Queen ovi must not expand weeds onto a basalt wall.");
                Assert.That(weeds.GetWeedsOnFloor(map.Grid, TileCoords(beyondBasaltTile)), Is.Null,
                    "Queen ovi must not expand weeds past a basalt wall.");
                Assert.That(weeds.GetWeedsOnFloor(map.Grid, TileCoords(metalWallTile)), Is.Null,
                    "Queen ovi must not expand weeds onto a marine wall.");
                Assert.That(weeds.GetWeedsOnFloor(map.Grid, TileCoords(windowTile)), Is.Null,
                    "Queen ovi must not expand weeds onto a full-tile window.");
                Assert.That(weeds.GetWeedsOnFloor(map.Grid, TileCoords(airlockTile)), Is.Null,
                    "Queen ovi must not expand weeds onto a closed airlock.");
            });

            // Cannot expand through barricades to the East or North.
            TryExpand(barricadeEastTile);
            TryExpand(barricadeNorthTile);
            Assert.Multiple(() =>
            {
                Assert.That(weeds.GetWeedsOnFloor(map.Grid, TileCoords(barricadeEastTile)), Is.Null,
                    "Queen ovi must not expand weeds East across a barricade.");
                Assert.That(weeds.GetWeedsOnFloor(map.Grid, TileCoords(barricadeNorthTile)), Is.Null,
                    "Queen ovi must not expand weeds North across a barricade.");
            });

            // Cannot expand out of weeds trapped under a closed marine airlock.
            TryExpand(trappedEscapeTile);
            Assert.That(weeds.GetWeedsOnFloor(map.Grid, TileCoords(trappedEscapeTile)), Is.Null,
                "Queen ovi must not expand weeds out of a closed marine airlock tile.");

            // Opening the marine airlock allows expanding weeds onto it.
            doors.OnPartialOpen(airlock);
            doors.SetState(airlock, DoorState.Open);
            TryExpand(airlockTile);
            Assert.That(weeds.GetWeedsOnFloor(map.Grid, TileCoords(airlockTile)), Is.Not.Null,
                "Queen ovi should still be able to expand weeds onto an open airlock.");

            // Closed resin doors still allow expanding weeds both into and out of the door tile.
            TryExpand(resinDoorTile);
            Assert.That(weeds.GetWeedsOnFloor(map.Grid, TileCoords(resinDoorTile)), Is.Not.Null,
                "Queen ovi should still be able to expand weeds into a closed resin door tile.");
            TryExpand(beyondResinDoorTile);
            Assert.That(weeds.GetWeedsOnFloor(map.Grid, TileCoords(beyondResinDoorTile)), Is.Not.Null,
                "Queen ovi should still be able to expand weeds out of a closed resin door tile.");
        });

        await Pair.RunUntilSynced();

        await Client.WaitAssertion(() =>
        {
            var weeds = Client.System<SharedXenoWeedsSystem>();
            var gridUid = CEntMan.GetEntity(gridNet);
            var clientGrid = new Entity<MapGridComponent>(gridUid, CEntMan.GetComponent<MapGridComponent>(gridUid));

            Assert.Multiple(() =>
            {
                Assert.That(weeds.CanSpreadWeedsPopup(clientGrid, basaltTile, null, null), Is.False,
                    "Client prediction must block weeding onto a basalt wall.");
                Assert.That(weeds.CanSpreadWeedsPopup(clientGrid, metalWallTile, null, null), Is.False,
                    "Client prediction must block weeding onto a marine wall.");
                Assert.That(weeds.CanSpreadWeedsPopup(clientGrid, trappedOriginTile, null, null), Is.False,
                    "Client prediction must block weeding onto a closed airlock.");
                Assert.That(weeds.CanSpreadWeedsPopup(clientGrid, airlockTile, null, null), Is.True,
                    "Client prediction must allow weeding onto an open airlock.");
                Assert.That(weeds.CanSpreadWeedsPopup(clientGrid, resinDoorTile, null, null), Is.True,
                    "Client prediction must allow weeding onto a closed resin door.");
            });
        });
    }

    [Test]
    public async Task OvermindCannotWeedThroughWalls()
    {
        var map = await Pair.CreateTestMap();
        EntityUid overmind = default;
        var originTile = new Vector2i(0, 0);
        var basaltTile = new Vector2i(1, 0);
        var marineWallTile = new Vector2i(0, 1);
        var openTile = new Vector2i(-1, 0);

        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            var plasma = Server.System<XenoPlasmaSystem>();
            var hives = Server.System<XenoHiveSystem>();

            var floor = new Tile(Server.ResolveDependency<ITileDefinitionManager>()["CMFloorSteel"].TileId);
            for (var x = -2; x <= 3; x++)
            for (var y = -2; y <= 2; y++)
                maps.SetTile(map.Grid, new Vector2i(x, y), floor);

            EntityCoordinates TileCoords(Vector2i tile) => maps.GridTileToLocal(map.Grid, map.Grid, tile);

            var hive = hives.CreateHive("Pathogen", "CMUPathogenHive");
            overmind = SSpawnAtPosition("CMU14XenoOvermind", TileCoords(originTile));
            hives.SetHive(overmind, hive);
            plasma.RegenPlasma(overmind, 5000);
            Server.PlayerMan.SetAttachedEntity(ServerSession!, overmind);

            var source = SSpawnAtPosition("CMU14XenoMyceliumWeedsSource", TileCoords(originTile));
            hives.SetHive(source, hive);

            SSpawnAtPosition("CMUWallCharonsCrucibleRock", TileCoords(basaltTile));
            SSpawnAtPosition("CMWallMetal", TileCoords(marineWallTile));
        });

        // Allow Overmind's Timer.Spawn(0, ...) eye-form action grant to run.
        await Pair.RunTicksSync(2);

        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            var weeds = Server.System<SharedXenoWeedsSystem>();
            var actions = Server.System<SharedActionsSystem>();
            var plasma = Server.System<XenoPlasmaSystem>();

            EntityCoordinates TileCoords(Vector2i tile) => maps.GridTileToLocal(map.Grid, map.Grid, tile);

            var expandAction = actions.GetActions(overmind).First(a => actions.GetEvent(a) is XenoExpandWeedsActionEvent);
            void TryExpand(Vector2i target)
            {
                plasma.RegenPlasma(overmind, 1000);
                var ev = new XenoExpandWeedsActionEvent
                {
                    Performer = overmind,
                    Action = expandAction,
                    Target = TileCoords(target),
                    Source = "CMU14XenoMyceliumWeedsSource",
                    Expand = "CMU14XenoMyceliumWeeds",
                };
                SEntMan.EventBus.RaiseLocalEvent(overmind, ev);
            }

            TryExpand(basaltTile);
            TryExpand(marineWallTile);
            TryExpand(openTile);

            Assert.Multiple(() =>
            {
                Assert.That(weeds.GetWeedsOnFloor(map.Grid, TileCoords(basaltTile)), Is.Null,
                    "Overmind must not expand weeds onto a basalt wall.");
                Assert.That(weeds.GetWeedsOnFloor(map.Grid, TileCoords(marineWallTile)), Is.Null,
                    "Overmind must not expand weeds onto a marine wall.");
                Assert.That(weeds.GetWeedsOnFloor(map.Grid, TileCoords(openTile)), Is.Not.Null,
                    "Overmind should still expand weeds onto an adjacent open floor tile.");
            });
        });
    }
}

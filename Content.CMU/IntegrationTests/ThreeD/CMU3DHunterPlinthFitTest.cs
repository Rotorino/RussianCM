using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Gameplay;
using Content.IntegrationTests.Fixtures;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterPlinthFitTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    private sealed record Target(string Source, Vector2 Position, string Hull, Vector2 HullPosition,
        Action<CMU3DSceneBox[], bool> Check);

    [Test]
    public Task SouthwestPlinthEdgeFollowsItsSavedHull() => CheckSavedFit("huntership_lower", new Vector2(39.5f,75.5f),
        new Target("CMUHunterShipPlacedCMUYautjaStructureSarcophagusAncientCoffinBaseSouthOffset15x1", new(39.5f,76.5f),
            "CMUHunterShipWallTurfClosedWallHuntershipHunterBase", new(38.5f,75.5f), CheckPlinth));

    [Test]
    public Task SouthScreensFollowTheirSavedHulls() => CheckSavedFit("huntership", new Vector2(17.5f,65.5f),
        new Target("CMUHunterShipPlacedCMUYautjaHunterShuttleSupplyTerminalSouthOffset0x24", new(18.5f,67.5f),
            "CMUHunterShipWallTurfClosedWallHuntershipHunterBase", new(18.5f,68.5f), (b,a) => CheckScreen(b,a,4f/32)),
        new Target("CMUHunterShipPlacedCMUYautjaStructureYautjaMachinesSmallmonitorSouthOffset0x24", new(17.5f,62.5f),
            "CMUHunterShipWallTurfClosedWallHuntershipInnerhullHunterBase", new(17.5f,63.5f), (b,a) => CheckScreen(b,a,3f/32)));

    [Test]
    public Task AdjacentMonitorLipsFollowTheirSavedHulls() => CheckSavedFit("huntership", new Vector2(27.5f,69.5f),
        new Target("CMUHunterShipPlacedCMUYautjaStructureYautjaMachinesSmallmonitorSouthOffset13x23", new(27.5f,70.5f),
            "CMUHunterShipWallTurfClosedWallHuntershipInnerhullHunterBase", new(27.5f,71.5f), (b,a) => CheckMonitorLip(b,a,true)),
        new Target("CMUHunterShipPlacedCMUYautjaStructureYautjaMachinesSmallmonitorSouthOffset0x23", new(28.5f,70.5f),
            "CMUHunterShipWallTurfClosedWallHuntershipInnerhullHunterBase", new(28.5f,71.5f), (b,a) => CheckMonitorLip(b,a,false)));

    private static void CheckMonitorLip(CMU3DSceneBox[] boxes, bool attached, bool stockWinner)
    {
        CheckScreen(boxes, attached, 3f / 32, 1.96f);
        if (!attached)
            return;
        var x = stockWinner ? boxes.Max(b => b.Center.X + b.HalfSize.X) - 1f / 64
                            : boxes.Min(b => b.Center.X - b.HalfSize.X) + 1f / 64;
        const float z = 1.46f + (15.5f - 5) / 32;
        var lip = boxes.Single(b => MathF.Abs(b.Center.X - x) < b.HalfSize.X &&
                                    MathF.Abs(b.Center.Z - z) < b.HalfSize.Z);
        var wall = boxes.Max(b => b.Center.Y + b.HalfSize.Y);
        Assert.That(wall - (lip.Center.Y - lip.HalfSize.Y),
            Is.EqualTo((stockWinner ? 3f : 2f) / 32).Within(.0001f));
    }

    [Test]
    public Task OffsetMonitorUsesItsWestHull() => CheckSavedFit("huntership", new Vector2(65.5f,45.5f),
        new Target("CMUHunterShipPlacedCMUYautjaStructureYautjaMachinesSmallmonitorSouthOffsetNeg16x23", new(65.5f,46.5f),
            "CMUHunterShipWallTurfClosedWallHuntershipReinforcedHunterBase", new(64.5f,47.5f), (b,a) => CheckScreen(b,a,3f/32,1.96f)));

    [Test]
    public Task MonitorFitsPastTheSavedRedWindow() => CheckSavedFit("huntership", new Vector2(20.5f,66.5f),
        new Target("CMUHunterShipPlacedCMUYautjaStructureYautjaMachinesSmallmonitorSouthOffset7x23", new(20.5f,67.5f),
            "CMUHunterShipObjStructureWindowReinforcedToughenedRwindowEast", new(20.5f,67.5f), (boxes, pane) =>
            {
                CheckScreen(boxes, true, (pane ? 2f : 3f) / 32, 1.96f);
                var x = boxes.Max(b => b.Center.X + b.HalfSize.X) - 3.5f / 32;
                const float z = 1.46f + (15.5f - 5) / 32;
                var front = boxes.Where(b => MathF.Abs(x - b.Center.X) < b.HalfSize.X &&
                                             MathF.Abs(z - b.Center.Z) < b.HalfSize.Z).Min(b => b.Center.Y - b.HalfSize.Y);
                var back = boxes.Max(b => b.Center.Y + b.HalfSize.Y);
                Assert.That(back - front, Is.EqualTo(2.5f / 32 * (pane ? .22f : 1)).Within(.0001f));
            }));

    [TestCase("hunter_shuttle")]
    [TestCase("mcaste_shuttle")]
    public Task ShuttleDesksFollowTheirDeckAndCargoScreenFollowsItsDesk(string shuttle) =>
        CheckSavedFit(shuttle, new Vector2(3.5f,10.5f),
            new Target("CMUYautjaHunterShuttleConsoleBase", new(3.5f,11.5f),
                "CMUYautjaStructureHunterFloorsHunterTile2West", new(3.5f,11.5f),
                (boxes, attached) => CheckVerticalRange(boxes, attached ? .012f : 0, .86f)),
            new Target("CMUYautjaHunterShuttleSupplyTerminal", new(2.5f,11.5f),
                "CMUYautjaHunterShuttleConsoleBase", new(2.5f,11.5f),
                (boxes, attached) => CheckVerticalRange(boxes, attached ? .862f : .012f, (attached ? .862f : .012f) + .24f)));

    [TestCase("hunter_shuttle", "CMUYautjaHunterShuttleConsole")]
    [TestCase("mcaste_shuttle", "CMUYautjaMilitaryCasteShuttleConsole")]
    public Task ShuttleFlightConsoleFollowsCenterTable(string shuttle, string console) =>
        CheckSavedFit(shuttle, new Vector2(3.5f,10.5f),
            new Target(console, new(3.5f,11.5f), "CMUYautjaHunterShuttleConsoleBase", new(3.5f,11.5f),
                (boxes, attached) => CheckVerticalRange(boxes, attached ? .862f : .012f, (attached ? .862f : .012f) + 9f / 32)));

    [TestCase("hunter_shuttle")]
    [TestCase("mcaste_shuttle")]
    public Task ShuttleLockdownFollowsCargoTable(string shuttle) =>
        CheckSavedFit(shuttle, new Vector2(2.5f,10.5f),
            new Target("CMUYautjaHunterShuttleLockdownButton", new(2.3125f,11.40625f),
                "CMUYautjaHunterShuttleConsoleBase", new(2.5f,11.5f),
                (boxes, attached) => CheckVerticalRange(boxes, attached ? .862f : .012f, (attached ? .862f : .012f) + 1.5f / 32)));

    [TestCase("hunter_shuttle")]
    [TestCase("mcaste_shuttle")]
    public Task ShuttleHealthMonitorFollowsRightTable(string shuttle) =>
        CheckSavedFit(shuttle, new Vector2(4.5f,10.5f),
            new Target("CMUYautjaHunterShuttleHealthMonitor", new(4.5f,11.5f),
                "CMUYautjaHunterShuttleConsoleBase", new(4.5f,11.5f),
                (boxes, attached) =>
                {
                    var bottom = attached ? .862f : .012f;
                    CheckVerticalRange(boxes, bottom, bottom + .25f);
                    Assert.That(boxes.Any(b => b.Unshaded && MathF.Abs(b.Center.Z + b.HalfSize.Z - bottom - .25f) < .0001f));
                }));

    [TestCase("huntership", 17.5f, 62.5f, 0, "5x23", "InnerhullHunterBase")]
    [TestCase("huntership", 27.5f, 65.5f, 0, "0x23", "InnerhullHunterBase")]
    [TestCase("huntership_lower", 49.5f, 20.5f, 1, "23x0", "HunterBase")]
    [TestCase("huntership_upper", 40.5f, 71.5f, -1, "Neg24x0", "ReinforcedHunterBase")]
    public Task PodControlsFollowSavedHull(string save, float x, float y, int side, string offset, string hull)
    {
        var position = new Vector2(x, y);
        var delta = side == 0 ? Vector2.UnitY : side * Vector2.UnitX;
        Target Pod(string suffix) => new("CMUHunterShipPlacedRMCPodDoorButtonDoorctrlSouthOffset" + suffix,
            position, "CMUHunterShipWallTurfClosedWallHuntership" + hull, position + delta,
            (boxes, attached) =>
            {
                if (!attached)
                {
                    Assert.That(boxes, Is.Empty);
                    return;
                }
                CheckVerticalRange(boxes, 1.335f, 1.5225f);
                Assert.That(boxes.Length, Is.EqualTo(2));
                Assert.That(boxes.All(b => b.SurfaceIndex != 0));
            });
        return CheckSavedFit(save, position - delta, offset == "5x23" ? [Pod(offset), Pod("Neg4x23")] : [Pod(offset)]);
    }

    private static void CheckVerticalRange(CMU3DSceneBox[] boxes, float bottom, float top)
    {
        Assert.That(boxes, Is.Not.Empty);
        Assert.That(boxes.Min(b => b.Center.Z - b.HalfSize.Z), Is.EqualTo(bottom).Within(.0001f));
        Assert.That(boxes.Max(b => b.Center.Z + b.HalfSize.Z), Is.EqualTo(top).Within(.0001f));
    }

    private static void CheckScreen(CMU3DSceneBox[] boxes, bool attached, float depth, float top = 1.99125f)
    {
        if (!attached)
        {
            Assert.That(boxes, Is.Empty);
            return;
        }
        Assert.That(boxes, Is.Not.Empty);
        Assert.That(boxes.Max(b => b.Center.Y+b.HalfSize.Y)-boxes.Min(b => b.Center.Y-b.HalfSize.Y),
            Is.EqualTo(depth).Within(.0001f));
        Assert.That(boxes.Max(b => b.Center.Z+b.HalfSize.Z), Is.EqualTo(top).Within(.0001f));
    }

    private static void CheckPlinth(CMU3DSceneBox[] boxes, bool attached)
    {
        Assert.That(boxes, Is.Not.Empty);
        var left = boxes.Min(b => b.Center.X - b.HalfSize.X);
        var bottom = boxes.Min(b => b.Center.Y - b.HalfSize.Y);
        Assert.That(boxes.Max(b => b.Center.X + b.HalfSize.X) - left, Is.EqualTo(35f/32).Within(.0001f));
        for (var i = 0; i < 15; i++)
        {
            var y = bottom + (i + .5f) / 32;
            foreach (var column in new[] { 0, 1 })
            {
                var x = left + (column + .5f) / 32;
                var solid = boxes.Any(b => MathF.Abs(x - b.Center.X) < b.HalfSize.X &&
                    MathF.Abs(y - b.Center.Y) < b.HalfSize.Y);
                Assert.That(solid, Is.EqualTo(column == 1 || !attached), $"Column {column}, row {i}");
            }
        }
    }

    private async Task CheckSavedFit(string mapName, Vector2 observerPosition, params Target[] targets)
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid mapRoot = default;
        var walls = new List<EntityUid>();
        var objects = new Dictionary<Target, NetEntity>();
        CMU3DModelLibrary.Lease? library = null;
        try
        {
            await Server.WaitAssertion(() =>
            {
                var loader = Server.System<MapLoaderSystem>();
                if (mapName.EndsWith("_shuttle", StringComparison.Ordinal))
                {
                    mapRoot = Server.System<SharedMapSystem>().CreateMap(out var mapId);
                    Assert.That(loader.TryLoadGrid(mapId, new ResPath($"/Maps/CMU14/Dropships/{mapName}.yml"), out _), Is.True);
                }
                else
                {
                    Assert.That(loader.TryLoadMap(new ResPath($"/Maps/CMU14/Ships/HunterShip/{mapName}.yml"),
                        out var map, out _, DeserializationOptions.Default with { InitializeMaps = true }), Is.True);
                    mapRoot = map!.Value.Owner;
                }
                var entities = SEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                EntityUid grid = default;
                while (entities.MoveNext(out var uid, out var meta, out var transform))
                {
                    if (transform.MapUid != mapRoot)
                        continue;
                    foreach (var target in targets)
                    {
                        if (meta.EntityPrototype?.ID == target.Source && transform.LocalPosition == target.Position)
                        {
                            objects.Add(target, SEntMan.GetNetEntity(uid));
                            grid = transform.ParentUid;
                        }
                        if (meta.EntityPrototype?.ID == target.Hull && transform.LocalPosition == target.HullPosition)
                            walls.Add(uid);
                    }
                }
                Assert.That(objects, Has.Count.EqualTo(targets.Length));
                Assert.That(walls, Has.Count.EqualTo(targets.Length));
                var observer = SSpawnAtPosition("MobHuman", new EntityCoordinates(grid, observerPosition));
                Server.PlayerMan.SetAttachedEntity(session, observer);
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await Client.WaitPost(() => library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld());
            foreach (var attached in new[] { true, false })
            {
                if (!attached)
                    await Server.WaitPost(() =>
                    {
                        foreach (var wall in walls.Distinct())
                            SEntMan.DeleteEntity(wall);
                    });
                await RunTicksSync(12);
                await Pair.RunUntilSynced();
                await Client.WaitAssertion(() =>
                {
                    CMU3DHunterMortuaryTest.FinishViewportRefresh(Client.System<CMU3DLiveSceneSystem>());
                    var view = (CMU3DSceneControl)Client.ResolveDependency<IEyeManager>().MainViewport!;
                    var snapshot = CMU3DLiveSceneTest.Snapshot(view);
                    foreach (var (target, net) in objects)
                    {
                        var uid = CEntMan.GetEntity(net);
                        Assert.That(CEntMan.EntityExists(uid), Is.True);
                        target.Check(snapshot.Where(b => b.Source == uid).ToArray(), attached);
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
            if (mapRoot.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(mapRoot);
        }
    }
}

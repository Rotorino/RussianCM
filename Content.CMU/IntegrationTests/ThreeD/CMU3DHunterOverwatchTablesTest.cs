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
public sealed class CMU3DHunterOverwatchTablesTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [TestCase("huntership")]
    [TestCase("huntership_lower")]
    public async Task SavedControlCasesMeetTheirMountsAndNeighbors(string save)
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid root = default;
        var consoles = new SortedDictionary<float, NetEntity>();
        var lowerSupports = new List<NetEntity>();
        var lower = save == "huntership_lower";
        CMU3DModelLibrary.Lease? library = null;
        try
        {
            await Server.WaitAssertion(() =>
            {
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(
                    new ResPath($"/Maps/CMU14/Ships/HunterShip/{save}.yml"),
                    out var map, out _, DeserializationOptions.Default with { InitializeMaps = true }));
                root = map!.Value.Owner;
                EntityUid grid = default;
                var entities = SEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                while (entities.MoveNext(out var uid, out var meta, out var transform))
                {
                    if (transform.MapUid != root)
                        continue;
                    var id = meta.EntityPrototype?.ID;
                    if (lower)
                    {
                        var pos = transform.LocalPosition;
                        if ((pos == new Vector2(26.5f, 67.5f) && id == "CMUHunterShipWallTurfClosedWallHuntershipHunterBase") ||
                            (pos == new Vector2(25.5f, 66.5f) && id == "CMUHunterShipPlacedCMUYautjaHunterShuttleSupplyTerminalSouthOffset7x25") ||
                            (pos == new Vector2(27.5f, 66.5f) && id == "CMUHunterShipPlacedCMUYautjaHunterShuttleSupplyTerminalSouthOffsetNeg7x25"))
                            lowerSupports.Add(SEntMan.GetNetEntity(uid));
                        if (id != "CMUHunterShipPlacedCMUYautjaStructureYautjaMachinesOverwatchSouthOffset0x27")
                            continue;
                        Assert.That(pos, Is.EqualTo(new Vector2(26.5f, 66.5f)));
                    }
                    else if (id is not
                        ("CMUHunterShipPlacedCMUYautjaStructureYautjaMachinesOverwatchSouthOffset0x13" or
                        "CMUHunterShipPlacedCMUHunterShipBloodingConsoleOverwatchSouthOffsetNeg1x13" or
                        "CMUHunterShipPlacedCMUHunterShipFlightConsoleOverwatchSouthOffset0x13" or
                        "CMUHunterShipPlacedCMUHunterShipHuntsmastersConsoleOverwatchSouthOffsetNeg1x13"))
                        continue;
                    Assert.That(transform.LocalPosition.Y, Is.EqualTo(lower ? 66.5f : 20.5f));
                    consoles.Add(transform.LocalPosition.X, SEntMan.GetNetEntity(uid));
                    grid = transform.ParentUid;
                }
                Assert.That(consoles.Keys, Is.EqualTo(lower ? new[] { 26.5f } : new[] { 41.5f, 42.5f, 47.5f, 48.5f }));
                Assert.That(lowerSupports.Count, Is.EqualTo(lower ? 3 : 0));
                Server.PlayerMan.SetAttachedEntity(session, SSpawnAtPosition("MobHuman",
                    new EntityCoordinates(grid, lower ? new Vector2(26.5f, 65.5f) : new Vector2(45f, 19.5f))));
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await Client.WaitPost(() => library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld());
            await Client.WaitAssertion(() =>
            {
                CMU3DHunterMortuaryTest.FinishViewportRefresh(Client.System<CMU3DLiveSceneSystem>());
                var scene = (CMU3DSceneControl)Client.ResolveDependency<IEyeManager>().MainViewport!;
                var snapshot = CMU3DLiveSceneTest.Snapshot(scene);
                var groups = consoles.Values.Select(net => snapshot.Where(b => b.Source == CEntMan.GetEntity(net)).ToArray()).ToArray();
                foreach (var group in groups)
                {
                    Assert.That(group.Count(b => b.SurfaceIndex != 0), Is.GreaterThan(5));
                    Assert.That(group.Min(b => b.Center.Z - b.HalfSize.Z), Is.EqualTo(lower ? 1.085f : .862f).Within(.00001f));
                }
                var pairs = lower
                    ? lowerSupports.Select(net => (groups[0], snapshot.Where(b => b.Source == CEntMan.GetEntity(net)).ToArray()))
                    : new[] { (groups[0], groups[1]), (groups[2], groups[3]) }.AsEnumerable();
                foreach (var (first, second) in pairs)
                {
                    var touching = false;
                    foreach (var a in first)
                    foreach (var b in second)
                    {
                        var overlap = a.HalfSize + b.HalfSize - Vector3.Abs(a.Center - b.Center);
                        if (overlap.X <= .00001f || overlap.Z <= .00001f)
                            continue;
                        Assert.That(overlap.Y, Is.LessThanOrEqualTo(.00001f));
                        touching |= MathF.Abs(overlap.Y) <= .00001f;
                    }
                    Assert.That(touching, Is.True);
                }
            });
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
                await Pair.DeleteEntityTreeLeafFirst(root);
        }
    }
}

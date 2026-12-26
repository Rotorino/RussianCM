using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Gameplay;
using Content.IntegrationTests.Fixtures;
using Robust.Client.GameObjects;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterCrewTablesTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task SavedMonitorsShareTheirHousingAboveTheTables()
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid root = default;
        var monitors = new List<NetEntity>();
        CMU3DModelLibrary.Lease? library = null;
        try
        {
            await Server.WaitAssertion(() =>
            {
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(new ResPath("/Maps/CMU14/Ships/HunterShip/huntership.yml"),
                    out var map, out _, DeserializationOptions.Default with { InitializeMaps = true }));
                root = map!.Value.Owner;
                var entities = SEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                EntityUid grid = default;
                while (entities.MoveNext(out var uid, out var meta, out var transform))
                {
                    if (transform.MapUid != root || meta.EntityPrototype?.ID is not
                        ("CMUHunterShipPlacedComputerCrewMonitoringCrewNorthOffset28x1" or
                         "CMUHunterShipPlacedComputerCrewMonitoringCrewNorthOffset4x1"))
                        continue;
                    grid = transform.ParentUid;
                    monitors.Add(SEntMan.GetNetEntity(uid));
                }
                Assert.That(monitors, Has.Count.EqualTo(2));
                Server.PlayerMan.SetAttachedEntity(session, SSpawnAtPosition("MobHuman",
                    new EntityCoordinates(grid, new Vector2(45, 11.5f))));
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await Client.WaitPost(() => library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld());
            foreach (var panelVisible in new[] { false, true })
            {
                await Client.WaitAssertion(() =>
                {
                    if (panelVisible)
                    {
                        foreach (var net in monitors)
                        {
                            var uid = CEntMan.GetEntity(net);
                            var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                            Client.System<SpriteSystem>().LayerSetVisible((uid, sprite), 4, true);
                        }
                    }
                    CMU3DHunterMortuaryTest.FinishViewportRefresh(Client.System<CMU3DLiveSceneSystem>());
                    var view = (CMU3DSceneControl)Client.ResolveDependency<IEyeManager>().MainViewport!;
                    var snapshot = CMU3DLiveSceneTest.Snapshot(view);
                    var groups = monitors.Select(net => snapshot.Where(b => b.Source == CEntMan.GetEntity(net)).ToArray()).ToArray();
                    foreach (var boxes in groups)
                    {
                        Assert.That(boxes, Is.Not.Empty);
                        Assert.That(boxes.Min(b => b.Center.Z - b.HalfSize.Z), Is.EqualTo(.862f).Within(.00001f));
                        Assert.That(boxes.Any(b => b.Unshaded), Is.EqualTo(!panelVisible));
                    }
                    var touching = false;
                    foreach (var a in groups[0])
                    foreach (var b in groups[1])
                    {
                        var overlap = a.HalfSize + b.HalfSize - Vector3.Abs(a.Center - b.Center);
                        if (overlap.X <= .00001f || overlap.Y <= .00001f)
                            continue;
                        Assert.That(overlap.Z, Is.LessThanOrEqualTo(.00001f));
                        touching |= MathF.Abs(overlap.Z) <= .00001f;
                    }
                    Assert.That(touching, Is.True);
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
                await Pair.DeleteEntityTreeLeafFirst(root);
        }
    }
}

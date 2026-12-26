using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Gameplay;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.Marines.HyperSleep;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;
using Robust.Shared.Containers;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Prototypes;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterHypersleepTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [TestCase("huntership_lower", 72f, 59f, 6f, 8)]
    [TestCase("huntership_upper", 45f, 55.5f, 57f, 2)]
    public async Task SavedChambersFollowTheirOwnOccupants(string name, float x, float y, float radiusSquared, int expectedCount)
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        var chambers = new Dictionary<EntityUid, (NetEntity Net, string Model)>();
        var occupants = new Dictionary<EntityUid, EntityUid>();
        CMU3DModelLibrary.Lease? library = null;
        EntityUid mapRoot = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(
                    new ResPath($"/Maps/CMU14/Ships/HunterShip/{name}.yml"), out var map, out _,
                    DeserializationOptions.Default with { InitializeMaps = true }));
                mapRoot = map!.Value.Owner;
                var entities = SEntMan.AllEntityQueryEnumerator<HyperSleepChamberComponent, TransformComponent, MetaDataComponent>();
                var center = new Vector2(x, y);
                EntityUid grid = default;
                while (entities.MoveNext(out var uid, out _, out var transform, out var meta))
                {
                    if (transform.MapUid != mapRoot || Vector2.DistanceSquared(transform.LocalPosition, center) > radiusSquared ||
                        meta.EntityPrototype?.ID is not { } id)
                        continue;
                    var facing = id.EndsWith("West", StringComparison.Ordinal) ? "West" : "South";
                    chambers.Add(uid, (SEntMan.GetNetEntity(uid), "CMU3DHunterHypersleep" + facing));
                    grid = transform.ParentUid;
                }
                Assert.That(chambers.Count, Is.EqualTo(expectedCount));
                Server.PlayerMan.SetAttachedEntity(session, SSpawnAtPosition("MobHuman", new EntityCoordinates(grid, center)));
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await Client.WaitPost(() => library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld());
            foreach (var phase in new[] { "empty", "occupied", "released" })
            {
                await Server.WaitAssertion(() =>
                {
                    if (phase == "occupied")
                    {
                        foreach (var uid in chambers.Keys)
                        {
                            var storage = SEntMan.GetComponent<HyperSleepChamberComponent>(uid);
                            var containers = Server.System<SharedContainerSystem>();
                            Assert.That(containers.TryGetContainer(uid, storage.ContainerId, out var bay));
                            var patient = SSpawnAtPosition("MobHuman", SEntMan.GetComponent<TransformComponent>(uid).Coordinates);
                            Assert.That(containers.Insert(patient, bay!));
                            occupants.Add(uid, patient);
                        }
                    }
                    else if (phase == "released")
                    {
                        foreach (var (uid, patient) in occupants)
                            Assert.That(Server.System<SharedContainerSystem>().RemoveEntity(uid, patient));
                    }
                });
                await RunTicksSync(10);
                await Pair.RunUntilSynced();
                await Client.WaitAssertion(() =>
                {
                    CMU3DHunterMortuaryTest.FinishViewportRefresh(Client.System<CMU3DLiveSceneSystem>());
                    var view = (CMU3DSceneControl)Client.ResolveDependency<IEyeManager>().MainViewport!;
                    var boxes = CMU3DLiveSceneTest.Snapshot(view);
                    var prototypes = Client.ResolveDependency<IPrototypeManager>();
                    var expected = phase == "occupied" ? "body_scanner_closed" : "body_scanner_open";
                    foreach (var (net, modelId) in chambers.Values)
                    {
                        var uid = CEntMan.GetEntity(net);
                        var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                        var layer = sprite.AllLayers.Cast<SpriteComponent.Layer>().Single(l => l.Visible && l.State.IsValid);
                        Assert.That(layer.State.Name, Is.EqualTo(expected));
                        var model = prototypes.Index<CMU3DModelPrototype>(modelId);
                        var parts = model.SpriteStates[expected].Frames[layer.AnimationFrame].Parts;
                        Assert.That(parts.Any(p => p.Label == "hood lower lip surface"));
                        Assert.That(boxes.Where(b => b.Source == uid).Select(b => b.SurfaceIndex),
                            Is.EquivalentTo(parts.Select(p => p.Surface is { } surface ?
                                prototypes.Index(surface).AtlasIndex : (ushort)0)), modelId + " " + phase);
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

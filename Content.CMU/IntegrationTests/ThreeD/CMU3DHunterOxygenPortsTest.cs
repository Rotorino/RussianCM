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
using Robust.Shared.Maths;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterOxygenPortsTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [TestCase("huntership", 20.5f, 52.5f)]
    [TestCase("huntership_lower", 33.5f, 60.5f)]
    public async Task SavedCoveredPortAndCanisters(string save, float x, float y)
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid root = default;
        CMU3DModelLibrary.Lease? library = null;
        var cylinders = new Dictionary<NetEntity, bool>();
        var coolers = new List<NetEntity>();
        NetEntity port = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(new ResPath($"/Maps/CMU14/Ships/HunterShip/{save}.yml"),
                    out var map,out _,DeserializationOptions.Default with { InitializeMaps = true }));
                root = map!.Value.Owner;
                EntityUid grid = default;
                var entities = SEntMan.AllEntityQueryEnumerator<MetaDataComponent,TransformComponent>();
                while (entities.MoveNext(out var uid,out var meta,out var transform))
                {
                    if (transform.MapUid!=root || meta.EntityPrototype?.ID is not {} id)
                        continue;
                    if (id.StartsWith("CMUHunterShipPlacedGasThermoMachineFreezerFreezer0", StringComparison.Ordinal))
                        coolers.Add(SEntMan.GetNetEntity(uid));
                    else if (id == "CMUHunterShipPlacedGasPortMapConnectorNorth")
                    {
                        Assert.That(transform.LocalPosition, Is.EqualTo(new Vector2(x, y)));
                        Assert.That(transform.Anchored);
                        grid = transform.ParentUid;
                        port = SEntMan.GetNetEntity(uid);
                    }
                    else if (id == "CMUHunterShipPlacedOxygenCanisterBlueSouthOffsetNeg1x8")
                    {
                        Assert.That(transform.LocalPosition, Is.EqualTo(new Vector2(x, y)));
                        cylinders.Add(SEntMan.GetNetEntity(uid), true);
                    }
                    else if (save == "huntership_lower" && id == "CMUHunterShipPlacedOxygenCanisterBlueSouth")
                        cylinders.Add(SEntMan.GetNetEntity(uid), false);
                }
                Assert.That(grid.IsValid());
                Assert.That(cylinders.Count, Is.EqualTo(save == "huntership" ? 1 : 2));
                Server.PlayerMan.SetAttachedEntity(session,SSpawnAtPosition("MobHuman",new EntityCoordinates(grid,new Vector2(x,y+1))));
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
                var viewport = (CMU3DSceneControl)Client.ResolveDependency<IEyeManager>().MainViewport!;
                var boxes = CMU3DLiveSceneTest.Snapshot(viewport);
                Assert.That(coolers.Count, Is.EqualTo(save == "huntership" ? 2 : 1));
                foreach (var net in coolers)
                {
                    var cooler = CEntMan.GetComponent<SpriteComponent>(CEntMan.GetEntity(net));
                    var states = cooler.AllLayers.Cast<SpriteComponent.Layer>().Where(l => l.Visible)
                        .Select(l => l.State.Name).ToArray();
                    TestContext.Out.WriteLine($"Cooling unit {net} displays {string.Join(", ", states)}");
                    Assert.That(states, Does.Contain("freezer_0"));
                    foreach (var layer in cooler.AllLayers.Cast<SpriteComponent.Layer>().Where(l => l.Visible))
                        Assert.That(layer.Color, Is.EqualTo(Color.White), layer.State.Name);
                    var casing = boxes.Where(b => b.Source == CEntMan.GetEntity(net)).ToArray();
                    Assert.That(casing.Any(b => b.SurfaceIndex != 0));
                    Assert.That(casing.Min(b => b.Center.Z - b.HalfSize.Z), Is.EqualTo(0).Within(.00001f));
                    Assert.That(casing.Max(b => b.Center.Z + b.HalfSize.Z), Is.EqualTo(.827f).Within(.00001f));
                }
                var connector = CEntMan.GetEntity(port);
                var sprite = CEntMan.GetComponent<SpriteComponent>(connector);
                var layers = sprite.AllLayers.Cast<SpriteComponent.Layer>().Where(l => l.Visible).ToArray();
                var statesAtPort = save == "huntership" ? new[] { "map_connector" } : new[] { "pipeUnaryConnectors", "map_connector" };
                Assert.That(layers.Select(l => l.State.Name), Is.EqualTo(statesAtPort));
                Assert.That(layers.Last().Color, Is.EqualTo(Color.FromHex("#6b675e")));
                var socket = boxes.Where(b => b.Source == connector).ToArray();
                Assert.That(socket.Any(b => b.SurfaceIndex != 0));
                Assert.That(socket.Min(b => b.Center.Z - b.HalfSize.Z), Is.EqualTo(0).Within(.00001f));
                Assert.That(socket.Max(b => b.Center.Z + b.HalfSize.Z), Is.EqualTo(1f/64).Within(.00001f));
                foreach (var (net, fitted) in cylinders)
                {
                    var uid = CEntMan.GetEntity(net);
                    var stock = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(stock.AllLayers.Cast<SpriteComponent.Layer>().Single(l => l.Visible).State.Name,
                        Is.EqualTo("blue"));
                    var body = boxes.Where(b => b.Source == uid).ToArray();
                    Assert.That(body.Any(b => b.SurfaceIndex != 0));
                    Assert.That(body.Min(b => b.Center.Z - b.HalfSize.Z), Is.EqualTo(fitted ? 1f/64 : 0f).Within(.00001f));
                    Assert.That(body.Max(b => b.Center.Z + b.HalfSize.Z), Is.EqualTo(.9375f).Within(.00001f));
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

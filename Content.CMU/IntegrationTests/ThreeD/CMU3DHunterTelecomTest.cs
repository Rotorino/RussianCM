using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Gameplay;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Wires;
using Robust.Client.GameObjects;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;
using Robust.Shared.Containers;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterTelecomTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task SavedReceiverBusAndServerLayers()
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid mapUid = default;
        EntityUid server = default;
        var machines = new Dictionary<string, NetEntity>();
        CMU3DModelLibrary.Lease? library = null;
        try
        {
            await Server.WaitAssertion(() =>
            {
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(
                    new ResPath("/Maps/CMU14/Ships/HunterShip/huntership_lower.yml"), out var map, out _,
                    DeserializationOptions.Default with { InitializeMaps = true }));
                mapUid = map!.Value.Owner;
                var entities = SEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                while (entities.MoveNext(out var uid, out var meta, out var transform))
                {
                    if (transform.MapUid != mapUid)
                        continue;
                    var state = meta.EntityPrototype?.ID switch
                    {
                        "CMUHunterShipPlacedBaseMachinePoweredBroadcastReceiverSouth" => "broadcast_receiver",
                        "CMUHunterShipPlacedBaseMachinePoweredBusSouth" => "bus",
                        "CMUHunterShipPlacedBaseMachinePoweredCommServerSouth" => "comm_server",
                        _ => null
                    };
                    if (state == null)
                        continue;
                    machines.Add(state, SEntMan.GetNetEntity(uid));
                    if (state == "comm_server")
                        server = uid;
                }
                Assert.That(machines, Has.Count.EqualTo(3));
                var containers = Server.System<SharedContainerSystem>();
                Assert.That(containers.TryGetContainer(server, "key_slots", out var keys));
                Assert.That(keys!.ContainedEntities.Select(k => SEntMan.GetComponent<MetaDataComponent>(k).EntityPrototype!.ID),
                    Is.EquivalentTo(new[] { "CMUYautjaEncryptionKey", "CMUYautjaOverseerEncryptionKey",
                        "CMUYautjaBadBloodEncryptionKey", "CMUYautjaStrandedEncryptionKey" }));
                var grid = SEntMan.GetComponent<TransformComponent>(server).ParentUid;
                var observer = SSpawnAtPosition("MobHuman", new EntityCoordinates(grid, new Vector2(73.5f, 66.5f)));
                Server.PlayerMan.SetAttachedEntity(session, observer);
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await Client.WaitPost(() => library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld());
            foreach (var open in new[] { false, true, false })
            {
                await Server.WaitAssertion(() =>
                {
                    var panel = SEntMan.GetComponent<WiresPanelComponent>(server);
                    if (panel.Open != open)
                        Assert.That(Server.System<SharedWiresSystem>().TogglePanel(server, panel, open));
                });
                await RunTicksSync(10);
                await Pair.RunUntilSynced();
                await Client.WaitAssertion(() =>
                {
                    CMU3DHunterMortuaryTest.FinishViewportRefresh(Client.System<CMU3DLiveSceneSystem>());
                    var viewport = (CMU3DSceneControl)Client.ResolveDependency<IEyeManager>().MainViewport!;
                    var boxes = CMU3DLiveSceneTest.Snapshot(viewport);
                    foreach (var (state, net) in machines)
                    {
                        var sprite = CEntMan.GetComponent<SpriteComponent>(CEntMan.GetEntity(net));
                        var visible = sprite.AllLayers.Cast<SpriteComponent.Layer>()
                            .Where(l => l.Visible).Select(l => l.State.Name).ToArray();
                        var expected = state == "comm_server" && open
                            ? new[] { state + "_off", state, "comm_server_o" }
                            : new[] { state + "_off", state };
                        Assert.That(visible, Is.EqualTo(expected), state);
                        var parts = boxes.Where(b => b.Source == CEntMan.GetEntity(net)).ToArray();
                        var painted = parts.Where(b => b.SurfaceIndex != 0).ToArray();
                        Assert.That(painted, Is.Not.Empty, state);
                        Assert.That(painted.All(b => b.Unshaded == (state == "comm_server" && !open)), Is.True, state);
                        Assert.That(parts.Min(b => b.Center.Z - b.HalfSize.Z), Is.EqualTo(0).Within(.00001f));
                        Assert.That(parts.Max(b => b.Center.Z + b.HalfSize.Z),
                            Is.EqualTo(state == "bus" ? 1.216f : 1.178f).Within(.00001f));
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
            if (mapUid.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(mapUid);
        }
    }
}

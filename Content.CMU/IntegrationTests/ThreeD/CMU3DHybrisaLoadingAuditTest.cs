#nullable enable
using System.Linq;
using System.Numerics;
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
public sealed class CMU3DHybrisaLoadingAuditTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task LoaderRestsOnTheHybrisaPrisonCatwalk()
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid root = default;
        NetEntity truck = default;
        NetEntity floor = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(new ResPath("/Maps/CMU14/Planets/HybrisaProspera/HybrisaProsperaMultiZ0.yml"),
                    out var map, out _, DeserializationOptions.Default with { InitializeMaps = true }));
                root = map!.Value.Owner;
                var entities = SEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                EntityUid grid = default;
                var found = 0;
                var contact = new Vector2(-195.5f, -85.5f);
                while (entities.MoveNext(out var uid, out var meta, out var transform))
                {
                    if (transform.MapUid != root || Vector2.Distance(transform.LocalPosition, contact) > .25f)
                        continue;
                    if (meta.EntityPrototype?.ID == "RMCPropVehicleLoaderTruckBlackFilledF")
                        truck = SEntMan.GetNetEntity(uid);
                    else if (meta.EntityPrototype?.ID == "CMCatwalkPrison")
                        floor = SEntMan.GetNetEntity(uid);
                    else
                        continue;
                    grid = transform.ParentUid;
                    found++;
                }
                Assert.That(found, Is.EqualTo(2));
                Server.PlayerMan.SetAttachedEntity(session, SSpawnAtPosition("MobHuman",
                    new EntityCoordinates(grid, contact + new Vector2(1, -2))));
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await Client.WaitAssertion(() =>
            {
                CMU3DHunterMortuaryTest.FinishViewportRefresh(Client.System<CMU3DLiveSceneSystem>());
                var view = (CMU3DSceneControl) Client.ResolveDependency<IEyeManager>().MainViewport!;
                var snapshot = CMU3DLiveSceneTest.Snapshot(view);
                var truckUid = CEntMan.GetEntity(truck);
                var floorUid = CEntMan.GetEntity(floor);
                var parts = snapshot.Where(b => b.Source == truckUid).ToArray();
                var grating = snapshot.Where(b => b.Source == floorUid).ToArray();
                Assert.That(parts, Is.Not.Empty, "The loader must appear in the player viewport.");
                Assert.That(grating, Is.Not.Empty);
                var tread = parts.Min(b => b.Center.Z - b.HalfSize.Z);
                var top = grating.Max(b => b.Center.Z + b.HalfSize.Z);
                Assert.That(tread - top, Is.InRange(-.0001f, .005f), "The tires must rest on the grating without sinking or floating.");
            });
        }
        finally
        {
            await Client.WaitPost(() =>
            {
                Client.System<CMU3DLiveSceneSystem>().Close();
            });
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, previous));
            if (root.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(root);
        }
    }
}

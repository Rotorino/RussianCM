using System.Linq;
using System.Numerics;
using System.Reflection;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Gameplay;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Damage.Systems;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPortNereidTelevisionTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task TelevisionsClearTheRibbedWallAndTable()
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        var mapRoot = EntityUid.Invalid;
        var observer = EntityUid.Invalid;
        var pivots = new[] { new Vector2(42.5f, 115.5f), new Vector2(57.5f, 119.5f) };
        var televisions = new EntityUid[pivots.Length];
        CMU3DModelLibrary.Lease? lease = null;
        try
        {
            await Server.WaitAssertion(() =>
            {
                var path = new ResPath("/Maps/CMU14/Planets/PortNereid/portneroidmultiz0.yml");
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(path, out var map, out _,
                    DeserializationOptions.Default with { InitializeMaps = true }), Is.True);
                mapRoot = map!.Value.Owner;
                var entities = SEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                while (entities.MoveNext(out var uid, out var meta, out var xform))
                {
                    if (xform.MapUid != mapRoot || meta.EntityPrototype?.ID != "RMCTelevisionWallMount")
                        continue;
                    var index = Array.IndexOf(pivots, xform.LocalPosition);
                    if (index >= 0)
                        televisions[index] = uid;
                }
                Assert.That(televisions.All(uid => uid.IsValid()), Is.True);
                var grid = SEntMan.GetComponent<TransformComponent>(televisions[0]).ParentUid;
                observer = SSpawnAtPosition("MobHuman", new EntityCoordinates(grid, pivots[0] - 2 * Vector2.UnitY));
                Server.System<SharedGodmodeSystem>().EnableGodmode(observer);
                Server.PlayerMan.SetAttachedEntity(session, observer);
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() =>
            {
                lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                if (!Client.System<CMU3DLiveSceneSystem>().IsOpen)
                    Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d");
            });
            for (var i = 0; i < televisions.Length; i++)
            {
                var tv = televisions[i];
                var view = pivots[i] - 2 * Vector2.UnitY;
                if (i > 0)
                {
                    await Server.WaitPost(() =>
                    {
                        var grid = SEntMan.GetComponent<TransformComponent>(tv).ParentUid;
                        Server.System<SharedTransformSystem>().SetCoordinates(observer, new EntityCoordinates(grid, view));
                    });
                }
                await RunTicksSync(30);
                await Pair.RunUntilSynced();
                await Client.WaitAssertion(() =>
                {
                    var scene = Client.System<CMU3DLiveSceneSystem>();
                    CMU3DHunterMortuaryTest.FinishViewportRefresh(scene);
                    var viewport = Client.ResolveDependency<IEyeManager>().MainViewport;
                    Assert.That(viewport, Is.TypeOf<CMU3DSceneControl>());
                    var target = ToClientUid(tv);
                    var boxes = CMU3DLiveSceneTest.Snapshot((CMU3DSceneControl) viewport!)
                        .Where(box => box.Source == target).ToArray();
                    Assert.That(boxes, Has.Length.EqualTo(14));
                    var origin = (Vector2) typeof(CMU3DLiveSceneSystem)
                        .GetField("_sceneOrigin", BindingFlags.Instance | BindingFlags.NonPublic)!.GetValue(scene)!;
                    var pivot = Client.System<SharedTransformSystem>().GetWorldPosition(target) - origin;
                    var bracket = boxes.Single(b => b.Center.Z - b.HalfSize.Z < 1.5f);
                    Assert.That(bracket.Center.Z - bracket.HalfSize.Z, Is.EqualTo(1.34f).Within(.0001f));
                    Assert.That(pivot.Y - bracket.Center.Y - bracket.HalfSize.Y, Is.EqualTo(.544f).Within(.0001f));
                    var housing = boxes.Single(b => MathF.Abs(b.HalfSize.X - .38f) < .0001f);
                    Assert.That(pivot.Y - housing.Center.Y - housing.HalfSize.Y, Is.EqualTo(.582f).Within(.0001f));
                    // The highest printed point on the neighboring can is 1.52365 tiles.
                    Assert.That(housing.Center.Z - housing.HalfSize.Z, Is.EqualTo(1.53f).Within(.0001f));
                });
            }
        }
        finally
        {
            await Client.WaitPost(() =>
            {
                Client.System<CMU3DLiveSceneSystem>().Close();
                lease?.Dispose();
            });
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, previous));
            if (mapRoot.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(mapRoot);
        }
    }
}

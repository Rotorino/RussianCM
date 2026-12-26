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
using Robust.Shared.Physics.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPortNereidCapTest : GameTest
{
    private enum CapPose { Settled, Saved, WallRemoved }

    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task CapClearsTheWallWhileRestingOnTheChairBack()
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        var mapRoot = EntityUid.Invalid;
        var wall = EntityUid.Invalid;
        var cap = EntityUid.Invalid;
        var savedPosition = new Vector2(30.374062f, 96.84903f);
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
                    if (xform.MapUid != mapRoot)
                        continue;
                    if (meta.EntityPrototype?.ID == "RMCHeadCapWestonYamadaDark" &&
                        Vector2.Distance(xform.LocalPosition, savedPosition) < .0001f)
                        cap = uid;
                    if (meta.EntityPrototype?.ID == "RMCWallHybrisaReinforced" && xform.LocalPosition == new Vector2(30.5f, 97.5f))
                        wall = uid;
                }
                Assert.That(cap.IsValid() && wall.IsValid(), Is.True);
                var grid = SEntMan.GetComponent<TransformComponent>(cap).ParentUid;
                var observer = SSpawnAtPosition("MobHuman", new EntityCoordinates(grid, new Vector2(30.5f, 95.5f)));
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
            var wallPresent = Array.Empty<CMU3DSceneBox>();
            foreach (var pose in new[] { CapPose.Settled, CapPose.Saved, CapPose.WallRemoved })
            {
                if (pose == CapPose.Saved)
                {
                    // Hold the recorded transform for the wall-removal comparison. During play
                    // the loose cap is free to move away from the wall as the map initializes.
                    await Server.WaitPost(() =>
                    {
                        Server.System<SharedPhysicsSystem>().SetBodyType(cap, BodyType.Static);
                        var xform = SEntMan.GetComponent<TransformComponent>(cap);
                        var transforms = Server.System<SharedTransformSystem>();
                        transforms.SetLocalPosition(xform, savedPosition);
                        transforms.SetLocalRotation(xform, Angle.Zero);
                    });
                }
                else if (pose == CapPose.WallRemoved)
                    await Server.WaitPost(() => SEntMan.DeleteEntity(wall));
                await RunTicksSync(15);
                await Pair.RunUntilSynced();
                await Client.WaitAssertion(() =>
                {
                    var scene = Client.System<CMU3DLiveSceneSystem>();
                    CMU3DHunterMortuaryTest.FinishViewportRefresh(scene);
                    var viewport = Client.ResolveDependency<IEyeManager>().MainViewport;
                    Assert.That(viewport, Is.TypeOf<CMU3DSceneControl>());
                    var target = ToClientUid(cap);
                    var boxes = CMU3DLiveSceneTest.Snapshot((CMU3DSceneControl) viewport!)
                        .Where(box => box.Source == target).ToArray();
                    Assert.That(boxes, Has.Length.EqualTo(53));
                    Assert.That(boxes.Min(b => b.Center.Z - b.HalfSize.Z), Is.EqualTo(1.022f).Within(.0001f));
                    var origin = (Vector2) typeof(CMU3DLiveSceneSystem)
                        .GetField("_sceneOrigin", BindingFlags.Instance | BindingFlags.NonPublic)!.GetValue(scene)!;
                    var transforms = Client.System<SharedTransformSystem>();
                    var xform = CEntMan.GetComponent<TransformComponent>(target);
                    if (pose == CapPose.Settled)
                        Assert.That(xform.LocalPosition.Y, Is.LessThan(savedPosition.Y - .05f));
                    else
                        Assert.That(Vector2.Distance(xform.LocalPosition, savedPosition), Is.LessThan(.0001f));

                    var pivot = transforms.GetWorldPosition(target) - origin;
                    var yaw = transforms.GetWorldRotation(target);
                    var bill = pivot + yaw.RotateVec(new Vector2(-.140625f, -.203125f));
                    if (pose == CapPose.Saved)
                        bill.Y -= .01503f;
                    var expected = new Vector3(bill, 1.0385f);
                    Assert.That(boxes.Min(b => Vector3.Distance(b.Center, expected)), Is.LessThan(.0001f),
                        $"Cap bill center at {pose}");
                    if (pose == CapPose.Settled)
                        return;
                    if (pose == CapPose.Saved)
                    {
                        wallPresent = boxes;
                        return;
                    }
                    for (var i = 0; i < boxes.Length; i++)
                    {
                        var delta = boxes[i].Center - wallPresent[i].Center;
                        Assert.That(Vector3.Distance(delta, new Vector3(0, .01503f, 0)), Is.LessThan(.0001f));
                    }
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

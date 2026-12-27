using System.Linq;
using System.Reflection;
using System.Numerics;
using Content.Client.Gameplay;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Shared.CMU14.ThreeD;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Storage.EntitySystems;
using Robust.Client.GameObjects;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterMortuaryTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task SavedCasesFollowServerOpenAndClose()
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        CMU3DModelLibrary.Lease? library = null;
        EntityUid mapRoot = default;
        var cases = new List<(EntityUid Uid, NetEntity Net, Direction Facing)>();
        var displays = new List<NetEntity>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                var loader = Server.System<MapLoaderSystem>();
                Assert.That(loader.TryLoadMap(new ResPath("/Maps/CMU14/Ships/HunterShip/huntership.yml"), out var map, out _,
                    DeserializationOptions.Default with { InitializeMaps = true }), Is.True);
                mapRoot = map!.Value.Owner;
                var entities = SEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                while (entities.MoveNext(out var uid, out var meta, out var transform))
                {
                    if (transform.MapUid != mapRoot)
                        continue;
                    if (meta.EntityPrototype?.ID is "CMUHunterShipPlacedCMUYautjaDuellingKnifeDuellingKnifeSouthOffsetNeg1x3"
                        or "CMUHunterShipPlacedObjItemWeaponYautjaKnifePredknifeSouthOffset0x11"
                        or "CMUHunterShipPlacedCMUYautjaHunterSpearSpearhunterSouthOffset0x8")
                        displays.Add(SEntMan.GetNetEntity(uid));
                    var facing = meta.EntityPrototype?.ID switch
                    {
                        "CMUHunterShipPlacedCMUYautjaStructureSarcophagusSarcophagus1NorthOffset0x3" => Direction.North,
                        "CMUHunterShipPlacedCMUYautjaStructureSarcophagusSarcophagus1SouthOffset0x4" => Direction.South,
                        _ => Direction.Invalid,
                    };
                    if (facing != Direction.Invalid)
                        cases.Add((uid, SEntMan.GetNetEntity(uid), facing));
                }
                Assert.That(cases, Has.Count.EqualTo(8));
                Assert.That(displays, Has.Count.EqualTo(3));
                var coords = SEntMan.GetComponent<TransformComponent>(cases[0].Uid).Coordinates;
                var observer = SSpawnAtPosition("MobHuman", new EntityCoordinates(coords.EntityId, new Vector2(26.5f,45.5f)));
                Server.PlayerMan.SetAttachedEntity(session, observer);
            });

            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await Client.WaitPost(() => library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld());
            foreach (var opened in new bool?[] { null, true, false })
            {
                if (opened is { } open)
                    await Server.WaitPost(() =>
                    {
                        var storage = Server.System<SharedEntityStorageSystem>();
                        foreach (var entry in cases)
                        {
                            if (open)
                                storage.OpenStorage(entry.Uid);
                            else
                                storage.CloseStorage(entry.Uid);
                        }
                    });
                await RunTicksSync(12);
                await Pair.RunUntilSynced();
                await Client.WaitAssertion(() =>
                {
                    var scene = Client.System<CMU3DLiveSceneSystem>();
                    FinishViewportRefresh(scene);
                    var viewport = Client.ResolveDependency<IEyeManager>().MainViewport;
                    Assert.That(viewport, Is.TypeOf<CMU3DSceneControl>());
                    var snapshot = CMU3DLiveSceneTest.Snapshot((CMU3DSceneControl) viewport!);
                    foreach (var display in displays)
                    {
                        var uid = CEntMan.GetEntity(display);
                        var solids = snapshot.Where(box => box.Source == uid).ToArray();
                        Assert.That(solids, Is.Not.Empty);
                        Assert.That(solids.Min(box => box.Center.Z - box.HalfSize.Z), Is.EqualTo(.70f).Within(.0001f),
                            $"Display {display} lost contact as the cases changed state");
                    }
                    foreach (var entry in cases)
                    {
                        var uid = CEntMan.GetEntity(entry.Net);
                        var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                        Assert.That(scene.TryMortuaryLayers(uid, sprite, entry.Facing, out var layer), Is.True);
                        var expected = opened == true ? "sarcophagus0" : "sarcophagus1";
                        Assert.That(layer.State, Is.EqualTo(expected));
                        var model = CProtoMan.Index<CMU3DModelPrototype>(entry.Facing == Direction.North
                            ? "CMU3DHunterMortuaryCaseNorth" : "CMU3DHunterMortuaryCaseSouth");
                        Assert.That(scene.TryMortuaryParts(uid, sprite, model, out var parts, out var key), Is.True);
                        Assert.That(key, Is.EqualTo($"{expected}:0"));
                        Assert.That(parts, Is.SameAs(model.SpriteStates[expected].Frames[0].Parts));
                        var rendered = snapshot.Where(box => box.Source == uid).ToArray();
                        Assert.That(rendered.Length, Is.EqualTo(parts.Count), $"Missing case or tray geometry for {entry.Net}, {expected}");
                        var extent = rendered.Max(box => box.Center.Y + box.HalfSize.Y) -
                                     rendered.Min(box => box.Center.Y - box.HalfSize.Y);
                        Assert.That(extent, Is.EqualTo(parts.Max(p => p.Max.Y) - parts.Min(p => p.Min.Y)).Within(.0001f));
                    }
                });
            }
            await Server.WaitPost(() =>
            {
                foreach (var entry in cases)
                    SEntMan.DeleteEntity(entry.Uid);
            });
            await RunTicksSync(12);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                FinishViewportRefresh(scene);
                var viewport = (CMU3DSceneControl) Client.ResolveDependency<IEyeManager>().MainViewport!;
                var snapshot = CMU3DLiveSceneTest.Snapshot(viewport);
                foreach (var display in displays)
                {
                    var uid = CEntMan.GetEntity(display);
                    var solids = snapshot.Where(box => box.Source == uid).ToArray();
                    Assert.That(solids, Is.Not.Empty);
                    Assert.That(solids.Min(box => box.Center.Z - box.HalfSize.Z), Is.LessThan(.255f),
                        $"Display {display} retained a deleted case as its support");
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
            if (mapRoot.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(mapRoot);
        }
    }

    internal static void FinishViewportRefresh(CMU3DLiveSceneSystem scene)
    {
        // A gather may already contain pre-interaction geometry. Finish it and
        // one complete gather begun after the replicated layer change.
        var steps = typeof(CMU3DLiveSceneSystem).GetField("_refreshSteps", BindingFlags.Instance | BindingFlags.NonPublic)!;
        var completed = 0;
        for (var frame = 0; frame < 1200 && completed < 2; frame++)
        {
            scene.FrameUpdate(.11f);
            if (steps.GetValue(scene) == null)
                completed++;
        }
        Assert.That(completed, Is.EqualTo(2), "The viewport did not complete its post-interaction refresh");
    }

}

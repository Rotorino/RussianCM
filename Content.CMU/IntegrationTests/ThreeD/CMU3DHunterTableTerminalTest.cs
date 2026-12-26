using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Gameplay;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterTableTerminalTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task SavedSupplyTerminalsFollowTheirTables()
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid mapRoot = default;
        CMU3DModelLibrary.Lease? library = null;
        var terminals = new List<(NetEntity Uid, string Model)>();
        var tables = new List<EntityUid>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                var loader = Server.System<MapLoaderSystem>();
                Assert.That(loader.TryLoadMap(new ResPath("/Maps/CMU14/Ships/HunterShip/huntership_lower.yml"),
                    out var map, out _, DeserializationOptions.Default with { InitializeMaps = true }), Is.True);
                mapRoot = map!.Value.Owner;
                var entities = SEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                EntityUid grid = default;
                while (entities.MoveNext(out var uid, out var meta, out var transform))
                {
                    if (transform.MapUid != mapRoot || transform.LocalPosition.Y != 62.5f ||
                        transform.LocalPosition.X is not (17.5f or 18.5f))
                        continue;
                    var model = meta.EntityPrototype?.ID switch
                    {
                        "CMUHunterShipPlacedCMUYautjaHunterShuttleSupplyTerminalEastOffset11x5" => "CMU3DHunterTableTerminalEast",
                        "CMUHunterShipPlacedCMUYautjaHunterShuttleSupplyTerminalWestOffsetNeg11x4" => "CMU3DHunterTableTerminalWest",
                        "CMUHunterShipPlacedCMUYautjaStructureYautjaMachinesOverwatchSouthOffset16x9" => "CMU3DHunterReactorDesk",
                        _ => null,
                    };
                    if (model != null)
                    {
                        grid = transform.ParentUid;
                        terminals.Add((SEntMan.GetNetEntity(uid), model));
                    }
                    if (meta.EntityPrototype?.ID is "CMUHunterShipPlacedTableReinforcedPrison1tileendtableWest" or
                        "CMUHunterShipPlacedTableReinforcedPrison1tileendtableEast")
                        tables.Add(uid);
                }
                Assert.That(terminals, Has.Count.EqualTo(3));
                Assert.That(tables, Has.Count.EqualTo(2));
                var observer = SSpawnAtPosition("MobHuman", new EntityCoordinates(grid, new Vector2(18.5f, 61.5f)));
                Server.PlayerMan.SetAttachedEntity(session, observer);
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await Client.WaitPost(() => library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld());
            foreach (var supported in new[] { true, false })
            {
                if (!supported)
                    await Server.WaitPost(() =>
                    {
                        foreach (var table in tables)
                            SEntMan.DeleteEntity(table);
                    });
                await RunTicksSync(12);
                await Pair.RunUntilSynced();
                await Client.WaitAssertion(() =>
                {
                    var scene = Client.System<CMU3DLiveSceneSystem>();
                    CMU3DHunterMortuaryTest.FinishViewportRefresh(scene);
                    var view = (CMU3DSceneControl) Client.ResolveDependency<IEyeManager>().MainViewport!;
                    var snapshot = CMU3DLiveSceneTest.Snapshot(view);
                    foreach (var (net, modelId) in terminals)
                    {
                        var uid = CEntMan.GetEntity(net);
                        var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                        var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                        Assert.That(scene.TrySpriteParts(sprite, model,
                            out var parts, out _), Is.True);
                        var boxes = snapshot.Where(b => b.Source == uid).ToArray();
                        Assert.That(boxes.Length, Is.EqualTo(parts.Count), modelId);
                        Assert.That(boxes.Min(b => b.Center.Z - b.HalfSize.Z), Is.EqualTo(supported ? .862f : 0f).Within(.0001f), modelId);
                        if (modelId != "CMU3DHunterReactorDesk")
                            continue;
                        var clip = model.SpriteStates["overwatch"];
                        Assert.That(clip.Frames.Count, Is.EqualTo(10));
                        for (var i = 0; i < clip.Frames.Count; i++)
                        {
                            Client.System<SpriteSystem>().LayerSetAnimationTime((uid, sprite), 0, clip.Delays.Take(i).Sum() + .001f);
                            Assert.That(scene.TrySpriteParts(sprite, model, out var frame, out var key), Is.True);
                            Assert.That(key, Is.EqualTo($"overwatch:{i}"));
                            Assert.That(frame, Is.SameAs(clip.Frames[i].Parts));
                        }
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

using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Gameplay;
using Content.Client.Power.SMES;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Power.Components;
using Content.Shared.Power.EntitySystems;
using Robust.Client.GameObjects;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterPowerBaysTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [TestCase("huntership",60f,72f,2,4)]
    [TestCase("huntership_lower",18f,64.5f,8,8)]
    public async Task SavedBatteryDisplaysAndFloorConnections(string save,float x,float y,int expectedUnits,int expectedCables)
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid root = default;
        CMU3DModelLibrary.Lease? library = null;
        var units = new List<(EntityUid Uid,NetEntity Net,Vector2 Position)>();
        var cables = new List<NetEntity>();
        var arrows = new List<NetEntity>();
        var windows = new Dictionary<Vector2,NetEntity>();
        var sidePanes = new List<NetEntity>();
        var cylinders = new List<NetEntity>();
        var generatorParts = new List<(NetEntity Net, string State, float Bottom, float Top)>();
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
                    if (id.StartsWith("CMUHunterShipPlacedCMSMESBasicSmesSouth",StringComparison.Ordinal))
                    {
                        units.Add((uid,SEntMan.GetNetEntity(uid),transform.LocalPosition));
                        grid = transform.ParentUid;
                        Assert.That(SEntMan.GetComponent<BatteryComponent>(uid).MaxCharge,Is.EqualTo(8000000));
                    }
                    else if (id == "CMUHunterShipPlacedOxygenCanisterBlueSouth" &&
                             Vector2.Distance(transform.LocalPosition, new Vector2(x, y)) < 3)
                        cylinders.Add(SEntMan.GetNetEntity(uid));
                    else if (id == "CMUHunterShipPlacedObjStructurePropPowerTransformerTransformerSouthOffset16x16")
                        generatorParts.Add((SEntMan.GetNetEntity(uid), "transformer", 1.351f, 2.005f));
                    else if (id is "CMUHunterShipPlacedObjStructureShowcaseTerminalNorthOffset6xNeg21" or
                             "CMUHunterShipPlacedObjStructureShowcaseTerminalNorthOffsetNeg7xNeg21")
                        generatorParts.Add((SEntMan.GetNetEntity(uid), "terminal", 1.832f, 1.965f));
                    else if (id is "CMUHunterShipPlacedObjStructureShowcaseTerminalNorthOffset6xNeg3" or
                             "CMUHunterShipPlacedObjStructureShowcaseTerminalNorthOffsetNeg7xNeg3")
                        generatorParts.Add((SEntMan.GetNetEntity(uid), "terminal", 1.514f, 1.832f));
                    else if (id.StartsWith("CMUHunterShipPlacedCableTerminalTerm",StringComparison.Ordinal))
                        cables.Add(SEntMan.GetNetEntity(uid));
                    else if (save == "huntership" && id is
                             ("CMUHunterShipPlacedObjEffectHunterRuneStripesArrowStripesArrowNorthOffset3xNeg4" or
                              "CMUHunterShipPlacedObjEffectHunterRuneStripesArrowStripesArrowNorthOffsetNeg2xNeg4"))
                        arrows.Add(SEntMan.GetNetEntity(uid));
                    else if (id=="CMUHunterShipObjStructureWindowReinforcedToughenedRwindowSouth" &&
                             Vector2.Distance(transform.LocalPosition,new Vector2(x,y))<6)
                        windows[transform.LocalPosition]=SEntMan.GetNetEntity(uid);
                    else if (save == "huntership" && transform.LocalPosition.Y == 72.5f &&
                             transform.LocalPosition.X is 59.5f or 60.5f &&
                             id is "CMUHunterShipObjStructureWindowReinforcedToughenedRwindowWest" or
                                 "CMUHunterShipObjStructureWindowReinforcedToughenedRwindowEast")
                        sidePanes.Add(SEntMan.GetNetEntity(uid));
                }
                Assert.That(units.Count,Is.EqualTo(expectedUnits));
                Assert.That(cables.Count,Is.EqualTo(expectedCables));
                Assert.That(generatorParts.Count(p => p.State == "transformer"), Is.EqualTo(save == "huntership" ? 1 : 4));
                Assert.That(generatorParts.Count(p => p.State == "terminal"), Is.EqualTo(save == "huntership" ? 4 : 8));
                Assert.That(arrows.Count,Is.EqualTo(save == "huntership" ? 2 : 0));
                Assert.That(sidePanes.Count, Is.EqualTo(save == "huntership" ? 2 : 0));
                Assert.That(cylinders.Count, Is.EqualTo(save == "huntership" ? 2 : 0));
                Server.PlayerMan.SetAttachedEntity(session,SSpawnAtPosition("MobHuman",new EntityCoordinates(grid,new Vector2(x,y))));
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await Client.WaitPost(() => library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld());
            foreach (var changeCharge in new[] { false,true })
            {
                if (changeCharge)
                {
                    await Server.WaitPost(() =>
                    {
                        var system = Server.System<SharedBatterySystem>();
                        foreach (var unit in units)
                            system.SetCharge((unit.Uid,SEntMan.GetComponent<BatteryComponent>(unit.Uid)),0);
                    });
                    await RunTicksSync(12);
                    await Pair.RunUntilSynced();
                }
                await Client.WaitAssertion(() =>
                {
                    CMU3DHunterMortuaryTest.FinishViewportRefresh(Client.System<CMU3DLiveSceneSystem>());
                    var viewport = (CMU3DSceneControl)Client.ResolveDependency<IEyeManager>().MainViewport!;
                    var boxes = CMU3DLiveSceneTest.Snapshot(viewport);
                    foreach (var cylinder in cylinders)
                    {
                        var uid = CEntMan.GetEntity(cylinder);
                        var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                        Assert.That(sprite.AllLayers.Cast<SpriteComponent.Layer>().Single(l => l.Visible).State.Name,
                            Is.EqualTo("blue"));
                        var body = boxes.Where(b => b.Source == uid).ToArray();
                        Assert.That(body.Any(b => b.SurfaceIndex != 0));
                        Assert.That(body.Min(b => b.Center.Z - b.HalfSize.Z), Is.EqualTo(0).Within(.00001f));
                        Assert.That(body.Max(b => b.Center.Z + b.HalfSize.Z), Is.EqualTo(.9375f).Within(.00001f));
                    }
                    var panes = save == "huntership"
                        ? sidePanes.Concat(new[] { windows[new Vector2(59.5f, 72.5f)], windows[new Vector2(60.5f, 72.5f)] })
                        : units.Select(unit => windows[unit.Position]);
                    foreach (var pane in panes)
                    {
                        var pieces = boxes.Where(b => b.Source == CEntMan.GetEntity(pane)).ToArray();
                        Assert.That(pieces.Any(b => b.SurfaceIndex != 0), Is.True, pane.ToString());
                        Assert.That(pieces.Min(b => b.Center.Z - b.HalfSize.Z), Is.EqualTo(0).Within(.00001f));
                        Assert.That(pieces.Max(b => b.Center.Z + b.HalfSize.Z),
                            Is.EqualTo(save == "huntership" ? .5625f : .5805f).Within(.00001f));
                    }
                    foreach (var part in generatorParts)
                    {
                        var uid = CEntMan.GetEntity(part.Net);
                        var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                        var layer = sprite.AllLayers.Cast<SpriteComponent.Layer>().Single(l => l.Visible);
                        Assert.That(layer.State.Name, Is.EqualTo(part.State));
                        var mesh = boxes.Where(b => b.Source == uid).ToArray();
                        Assert.That(mesh.Any(b => b.SurfaceIndex != 0), Is.True, part.Net.ToString());
                        Assert.That(mesh.Min(b => b.Center.Z - b.HalfSize.Z), Is.EqualTo(part.Bottom).Within(.00001f));
                        Assert.That(mesh.Max(b => b.Center.Z + b.HalfSize.Z), Is.EqualTo(part.Top).Within(.00001f));
                    }
                    foreach (var arrow in arrows)
                    {
                        var stripes = boxes.Where(b => b.Source == CEntMan.GetEntity(arrow) && b.Unshaded).ToArray();
                        Assert.That(stripes.Count(b => MathF.Abs(b.Center.Z + b.HalfSize.Z - .046f) < .00001f),
                            Is.EqualTo(5));
                        Assert.That(stripes.Any(b => b.Center.Z + b.HalfSize.Z < .003f));
                    }
                    foreach (var net in cables)
                    {
                        var uid = CEntMan.GetEntity(net);
                        var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                        Assert.That(sprite.Visible);
                        Assert.That(sprite.AllLayers.Cast<SpriteComponent.Layer>().Single(l => l.Visible).State.Name,Is.EqualTo("term"));
                        var pieces=boxes.Where(b => b.Source==uid).ToArray();
                        Assert.That(pieces.Any(p => p.SurfaceIndex!=0));
                        Assert.That(pieces.Max(p => p.Center.Z+p.HalfSize.Z),Is.EqualTo(.052f).Within(.00001f));
                    }
                    foreach (var unit in units)
                    {
                        var uid=CEntMan.GetEntity(unit.Net);
                        var sprite=CEntMan.GetComponent<SpriteComponent>(uid);
                        Assert.That(CEntMan.GetComponent<SmesComponent>(uid).StaticOverlayStates);
                        Assert.That(sprite.AllLayers.Cast<SpriteComponent.Layer>().Where(l => l.Visible).Select(l => l.State.Name),
                            Is.EqualTo(new[] { "smes" }));
                        var parts=boxes.Where(b => b.Source==uid).ToArray();
                        Assert.That(parts.Any(p => p.SurfaceIndex!=0));
                        Assert.That(parts.Min(p => p.Center.Z-p.HalfSize.Z),Is.EqualTo(0).Within(.00001f));
                        Assert.That(parts.Max(p => p.Center.Z+p.HalfSize.Z),
                            Is.EqualTo(save == "huntership" ? 1.55f : .98675f).Within(.00001f));
                        if (save == "huntership_lower" && !changeCharge)
                        {
                            var pane=CEntMan.GetComponent<SpriteComponent>(CEntMan.GetEntity(windows[unit.Position]));
                            var front=pane.AllLayers.Cast<SpriteComponent.Layer>().Single(l => l.Visible);
                            Assert.That(front.State.Name, Is.EqualTo("rwindow"), $"Window at {unit.Position}");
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
            if (root.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(root);
        }
    }
}

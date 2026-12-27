using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Gameplay;
using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.Medical.Treatment.Surgery;
using Content.Shared.CMU14.Medical.Treatment.Surgery;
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
public sealed class CMU3DHunterMedicalPairsTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [TestCase("huntership")]
    [TestCase("huntership_lower")]
    public async Task SavedPodsAndControlsFollowPatientAndOperatingLayers(string name)
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        var targets = new Dictionary<NetEntity, string>();
        var linkedPods = new Dictionary<NetEntity, NetEntity>();
        var pods = new List<EntityUid>();
        var patients = new Dictionary<EntityUid, EntityUid>();
        EntityUid mapRoot = default;
        CMU3DModelLibrary.Lease? library = null;
        try
        {
            await Server.WaitAssertion(() =>
            {
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(
                    new ResPath($"/Maps/CMU14/Ships/HunterShip/{name}.yml"), out var map, out _,
                    DeserializationOptions.Default with { InitializeMaps = true }));
                mapRoot = map!.Value.Owner;
                EntityUid grid = default;
                var entities = SEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                const string prefix = "CMUHunterShipPlacedCMU";
                while (entities.MoveNext(out var uid, out var meta, out var xform))
                {
                    if (xform.MapUid != mapRoot || meta.EntityPrototype?.ID is not { } id ||
                        !id.StartsWith(prefix, StringComparison.Ordinal))
                        continue;
                    if (SEntMan.HasComponent<CMUAutodocPodComponent>(uid) || SEntMan.HasComponent<CMUBodyScannerPodComponent>(uid))
                        pods.Add(uid);
                    else if (!SEntMan.HasComponent<CMUAutodocConsoleComponent>(uid) && !SEntMan.HasComponent<CMUBodyScannerConsoleComponent>(uid))
                        continue;
                    targets.Add(SEntMan.GetNetEntity(uid), "CMU3DHunterMedical" + id[prefix.Length..]);
                    grid = xform.ParentUid;
                }
                Assert.That(targets.Count, Is.EqualTo(name == "huntership" ? 6 : 2));
                var position = name == "huntership" ? new Vector2(19.5f,52.5f) : new Vector2(33.5f,63.5f);
                var observer = SSpawnAtPosition("MobHuman", new EntityCoordinates(grid, position));
                Server.PlayerMan.SetAttachedEntity(session, observer);
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Server.WaitAssertion(() =>
            {
                var bay = Server.System<CMUMedicalPatientBaySystem>();
                foreach (var net in targets.Keys)
                {
                    var uid = SEntMan.GetEntity(net);
                    EntityUid pod;
                    if (SEntMan.TryGetComponent(uid, out CMUAutodocConsoleComponent? autodoc))
                        Assert.That(bay.TryFindNearestPod<CMUAutodocPodComponent>(uid, autodoc.LinkRange, out pod, out _));
                    else if (SEntMan.TryGetComponent(uid, out CMUBodyScannerConsoleComponent? scanner))
                        Assert.That(bay.TryFindNearestPod<CMUBodyScannerPodComponent>(uid, scanner.LinkRange, out pod, out _));
                    else
                        continue;
                    var offset = SEntMan.GetComponent<TransformComponent>(pod).LocalPosition -
                                 SEntMan.GetComponent<TransformComponent>(uid).LocalPosition;
                    Assert.That(offset, Is.EqualTo(name == "huntership" ? -Vector2.UnitX : Vector2.UnitX));
                    linkedPods.Add(net, SEntMan.GetNetEntity(pod));
                }
                Assert.That(linkedPods.Count, Is.EqualTo(pods.Count));
            });
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await Client.WaitPost(() => library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld());

            foreach (var phase in new[] { "empty", "occupied", "operate", "released" })
            {
                await Server.WaitAssertion(() =>
                {
                    if (phase == "occupied")
                    {
                        foreach (var pod in pods)
                        {
                            var slot = SEntMan.TryGetComponent(pod, out CMUAutodocPodComponent? auto)
                                ? auto.BodyContainer : SEntMan.GetComponent<CMUBodyScannerPodComponent>(pod).BodyContainer;
                            var patient = SSpawnAtPosition("MobHuman", SEntMan.GetComponent<TransformComponent>(pod).Coordinates);
                            Assert.That(Server.System<SharedContainerSystem>().Insert(patient, slot));
                            patients.Add(pod, patient);
                        }
                    }
                    if (phase is "operate" or "released")
                    {
                        foreach (var pod in pods.Where(p => SEntMan.HasComponent<CMUAutodocPodComponent>(p)))
                            Server.System<SharedAppearanceSystem>().SetData(pod, CMUAutodocVisuals.Operating, phase == "operate");
                    }
                    if (phase == "released")
                    {
                        foreach (var (pod, patient) in patients)
                            Assert.That(Server.System<SharedContainerSystem>().RemoveEntity(pod, patient));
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
                    var placed = new Dictionary<NetEntity, CMU3DSceneBox[]>();
                    foreach (var (net, id) in targets)
                    {
                        var uid = CEntMan.GetEntity(net);
                        var model = prototypes.Index<CMU3DModelPrototype>(id);
                        var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                        var layer = sprite.AllLayers.Cast<SpriteComponent.Layer>().Single(l => l.Visible && l.State.IsValid);
                        var expected = model.ReferenceState;
                        if (phase is "occupied" or "operate" && !id.Contains("Console", StringComparison.Ordinal))
                        {
                            expected = model.ReferenceState switch
                            {
                                "sleeper_open" => phase == "operate" ? "sleeper_closed" : "sleeper",
                                "autodoc_open" => phase == "operate" ? "autodoc_operate" : "autodoc_closed",
                                _ => "body_scanner_closed",
                            };
                        }
                        Assert.That(layer.State.Name, Is.EqualTo(expected), $"{id} {phase}");
                        var parts = model.SpriteStates[expected!].Frames[layer.AnimationFrame].Parts;
                        var solids = boxes.Where(b => b.Source == uid).ToArray();
                        placed.Add(net, solids);
                        Assert.That(parts.Any(p => p.Label == "lower casing"));
                        Assert.That(solids.Select(b => b.SurfaceIndex), Is.EquivalentTo(parts.Select(p =>
                            p.Surface is { } surface ? prototypes.Index(surface).AtlasIndex : (ushort)0)), $"{id} {phase}");
                        Assert.That(solids.Min(b => b.Center.Z-b.HalfSize.Z), Is.EqualTo(0).Within(.0001f));
                    }
                    foreach (var (console, pod) in linkedPods)
                        CheckJoint(placed[console], placed[pod], phase);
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

    private static void CheckJoint(CMU3DSceneBox[] controls, CMU3DSceneBox[] pods, string phase)
    {
        const float tolerance = .00001f;
        Assert.That(controls.Concat(pods).All(b => MathF.Abs(MathF.Sin(b.Yaw)) < tolerance));
        var touches = false;
        foreach (var control in controls)
        foreach (var pod in pods)
        {
            var overlap = control.HalfSize + pod.HalfSize - Vector3.Abs(control.Center - pod.Center);
            if (overlap.X < -tolerance || overlap.Y < -tolerance || overlap.Z < -tolerance)
                continue;
            var axes = (overlap.X > tolerance ? 1 : 0) + (overlap.Y > tolerance ? 1 : 0) +
                       (overlap.Z > tolerance ? 1 : 0);
            Assert.That(axes, Is.LessThan(3), $"Pod and control intersected while {phase}");
            touches |= axes == 2;
        }
        Assert.That(touches, $"No coupling face touched the linked pod while {phase}");
    }
}

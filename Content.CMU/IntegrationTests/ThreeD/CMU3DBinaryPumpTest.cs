using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Atmos;
using Content.Shared.Atmos.Piping;
using Content.Shared.Atmos.Visuals;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.SubFloor;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DBinaryPumpTest : GameTest
{
    [TestCase("CMUGasValve", "pumpManualValveOn")]
    [TestCase("GasValve", "pumpManualValveOn")]
    [TestCase("GasPressurePump", "pumpPressureOn")]
    [TestCase("CMUGasPressurePump", "pumpPressureOn")]
    [TestCase("CMUGasVolumePump", "pumpVolumeBlocked")]
    [TestCase("CMUGasPassiveGate", "pumpPassiveGate")]
    public async Task ControlSurvivesFloorCoverAndFollowsVisualizer(string prototype, string expected)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var yaw = MathF.PI / 2;
            var model = catalog.WithDirection(catalog.Resolve(prototype), yaw)!.Value.Model;
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                CEntMan.System<SharedTransformSystem>().SetLocalRotation(uid, new Angle(yaw));
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                appearance.SetData(uid, SubFloorVisuals.Covered, false);
                appearance.SetData(uid, PipeColorVisuals.Color, Color.Blue);
                appearance.SetData(uid, PipeVisuals.VisualState, 12);
                if (expected == "pumpPressureOn")
                    appearance.SetData(uid, PumpVisuals.Enabled, true);
                if (expected == "pumpManualValveOn")
                    appearance.SetData(uid, FilterVisuals.Enabled, true);
                if (expected == "pumpVolumeBlocked")
                    appearance.SetData(uid, GasVolumePumpVisuals.State, GasVolumePumpState.Blocked);
                appearance.OnChangeData(uid, sprite);
                Assert.That(scene.TryGasPipe(catalog, uid, sprite, model, yaw, out var exposed, out var key), Is.True);
                Assert.That(key, Does.StartWith(expected + ":").And.Contain("CMU3DMapGasSleeve0East"));
                appearance.SetData(uid, SubFloorVisuals.Covered, true);
                appearance.OnChangeData(uid, sprite);
                Assert.That(scene.TryGasPipe(catalog, uid, sprite, model, yaw, out var covered, out key), Is.True);
                Assert.That(covered.Count, Is.LessThan(exposed.Count));
                Assert.That(key, Does.StartWith(expected + ":"));
                appearance.SetData(uid, PumpVisuals.Enabled, false);
                appearance.SetData(uid, FilterVisuals.Enabled, false);
                appearance.SetData(uid, GasVolumePumpVisuals.State, GasVolumePumpState.Off);
                appearance.OnChangeData(uid, sprite);
                Assert.That(scene.TryGasPipe(catalog, uid, sprite, model, yaw, out _, out key), Is.True);
                Assert.That(key, Does.StartWith(model.ReferenceState + ":"));
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [TestCase("GasPressurePump", "AtmosDeviceFanDirectional", 1, "icon")]
    [TestCase("GasPressurePump", "AtmosDeviceFanDirectional", -1, "icon")]
    [TestCase("GasValve", "CableApcExtension", 0, "lvcable_12")]
    [TestCase("GasValve", "CableApcExtension", 1, "lvcable_3")]
    public async Task JeepCrossingClearsExposedPipe(string prototype, string peer, int turn, string state)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var maps = CEntMan.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                var tiles = Client.ResolveDependency<ITileDefinitionManager>();
                maps.SetTile(grid, Vector2i.Zero, new Tile(tiles["Plating"].TileId));
                var cell = new EntityCoordinates(grid, new System.Numerics.Vector2(.5f));
                var uid = CEntMan.SpawnAttachedTo(prototype, cell);
                var neighbor = CEntMan.SpawnAttachedTo(peer, cell);
                var transform = CEntMan.System<SharedTransformSystem>();
                transform.SetLocalRotation(uid, new Angle(turn * MathF.PI / 2));
                var yaw = peer == "CableApcExtension" ? 0f : -MathF.PI / 2;
                transform.SetLocalRotation(neighbor, new Angle(yaw));
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                appearance.SetData(uid, SubFloorVisuals.Covered, false);
                appearance.SetData(uid, PipeVisuals.VisualState, turn == 0 ? 3 : 12);
                appearance.SetData(uid, FilterVisuals.Enabled, true);
                appearance.OnChangeData(uid, sprite);
                scene.RankGasPipes(catalog, [uid, neighbor]);
                var model = catalog.Resolve(peer)!.Value.Model;
                var parts = model.SpriteStates[state].Frames[0].Parts;
                var key = state + ":0";
                var raised = scene.FitBinaryCrossing(neighbor, yaw, model.ID, parts, ref key);
                Assert.That(key, Does.Contain(":over:"));
                if (peer == "CableApcExtension")
                {
                    Assert.That(raised.Count(p => p.Shape == CMU3DPartShape.CylinderZ), Is.EqualTo(2));
                    Assert.That(raised.Min(p => p.Min.Z), Is.EqualTo(.006f).Within(.00001f));
                }
                else
                    Assert.That(raised.Min(p => p.Min.Z), Is.GreaterThan(.156f));

                appearance.SetData(uid, SubFloorVisuals.Covered, true);
                appearance.OnChangeData(uid, sprite);
                scene.RankGasPipes(catalog, [uid, neighbor]);
                key = state + ":0";
                Assert.That(scene.FitBinaryCrossing(neighbor, yaw, model.ID, parts, ref key), Is.SameAs(parts));
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

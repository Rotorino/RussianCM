using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Atmos.Piping;
using Content.Shared.Atmos.Piping.Unary.Visuals;
using Content.Shared.Atmos.Visuals;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.SubFloor;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DUnaryVentTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected=true, Dirty=true };

    [TestCase("GasPassiveVent")]
    [TestCase("CMUPassiveVent")]
    [TestCase("GasVentPump")]
    public async Task UnaryVentFollowsStockCoverAndPaint(string owner)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                appearance.SetData(uid, PipeColorVisuals.Color, Color.Blue);
                foreach (var turn in new[] { 0, 1, 2, 3 })
                {
                    var yaw = turn * MathF.PI / 2;
                    var model = catalog.WithDirection(catalog.Resolve(owner), yaw)!.Value.Model;
                    foreach (var covered in new[] { false, true, false })
                    foreach (var state in Enum.GetValues<VentPumpState>())
                    {
                        var pose = owner == "GasVentPump" ? "vent_" + state.ToString().ToLowerInvariant() : "vent_passive";
                        appearance.SetData(uid, SubFloorVisuals.Covered, covered);
                        if (owner == "GasVentPump")
                            appearance.SetData(uid, VentPumpVisuals.State, state);
                        appearance.OnChangeData(uid, sprite);
                        Assert.That(scene.TryAirScrubber(catalog, uid, sprite, model, yaw, out var parts, out var key), Is.True);
                        Assert.That(key, Does.StartWith(pose + ":"));
                        var pipe = parts.Where(p => p.Label.StartsWith("Pipe ", StringComparison.Ordinal)).ToArray();
                        Assert.That(pipe.Length > 0, Is.EqualTo(!covered));
                        Assert.That(pipe.All(p => p.Color.R == 0 && p.Color.G == 0), Is.True);
                        if (!covered)
                            Assert.That(key, Does.Contain($"UnaryDir{model.ReferenceDirection}"));
                    }
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [Test]
    public async Task OutletShowsPowerAndSubfloorIndependently()
    {
        const string owner = "CMUOutletInjector";
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                appearance.SetData(uid, PipeColorVisuals.Color, Color.Blue);
                foreach (var turn in new[] { 0, 1, 2, 3 })
                {
                    var yaw = turn * MathF.PI / 2;
                    var model = catalog.WithDirection(catalog.Resolve(owner), yaw)!.Value.Model;
                    foreach (var covered in new[] { false, true, false })
                    foreach (var enabled in new[] { true, false, true })
                    {
                        var pose = enabled ? "injector" : "injector-off";
                        appearance.SetData(uid, SubFloorVisuals.Covered, covered);
                        appearance.SetData(uid, OutletInjectorVisuals.Enabled, enabled);
                        appearance.OnChangeData(uid, sprite);
                        Assert.That(scene.TryAirScrubber(catalog, uid, sprite, model, yaw, out var parts, out var key), Is.True);
                        Assert.That(key, Does.StartWith(pose + ":"));
                        var lamp = parts.Single(p => p.Unshaded);
                        Assert.That(lamp.Label, Is.EqualTo("Status strip"));
                        Assert.That(lamp.Color, Is.EqualTo(Color.FromHex(enabled ? "#5EFE5E" : "#980000")));
                        var pipe = parts.Where(p => p.Label.StartsWith("Connector ", StringComparison.Ordinal)).ToArray();
                        Assert.That(pipe.Length > 0, Is.EqualTo(!covered));
                        Assert.That(pipe.All(p => p.Color.R == 0 && p.Color.G == 0), Is.True);
                        if (!covered)
                            Assert.That(key, Does.Contain($"OutletDir{model.ReferenceDirection}"));
                    }
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

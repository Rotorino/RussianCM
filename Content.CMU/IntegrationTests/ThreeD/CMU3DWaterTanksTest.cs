using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Chemistry;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DWaterTanksTest : GameTest
{
    [TestCase("GenericTank", "watertank-2-", 5)]
    [TestCase("WaterCooler", "watercooler-2-", 4)]
    [TestCase("WaterTankHighCapacity", "highwatertank-2-", 7)]
    public async Task VesselFollowsLiquidAndGlassLayers(string prototype, string prefix, int levels)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var highCapacity = prototype == "WaterTankHighCapacity";
                var model = CProtoMan.Index<CMU3DModelPrototype>(highCapacity
                    ? "CMU3DShipWaterCart"
                    : "CMU3DMapWaterTank" + prototype);
                var appearance = Client.System<AppearanceSystem>();
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                for (var level = levels; level >= 0; level--)
                {
                    var fraction = level == levels ? 1f : level / (float) levels;
                    appearance.SetData(uid, SolutionContainerVisuals.FillFraction, fraction);
                    appearance.SetData(uid, SolutionContainerVisuals.Color, Color.Red);
                    appearance.OnChangeData(uid, sprite);
                    var matched = highCapacity
                        ? scene.TryHunterTank(uid, sprite, model, out var parts, out var key)
                        : scene.TrySolutionGlassParts(uid, sprite, model, 0, out parts, out key, out _);
                    Assert.That(matched, Is.True, $"{prototype} at {level}");
                    var label = highCapacity ? "fill" : "Water level";
                    Assert.That(parts.Any(p => p.Label == label), Is.EqualTo(level > 0));
                    if (level > 0)
                        Assert.That(key, Does.Contain(prefix + level));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

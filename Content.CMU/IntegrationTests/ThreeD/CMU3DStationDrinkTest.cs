using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Chemistry;
using Content.Shared.Nutrition.Components;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DStationDrinkTest : GameTest
{
    [TestCase("DrinkWaterBottleFull", 5)]
    [TestCase("DrinkAbsintheBottleFull", 5)]
    [TestCase("DrinkRumBottleFull", 5)]
    [TestCase("DrinkTequilaBottleFull", 5)]
    [TestCase("DrinkGlassCoupeShaped", 5)]
    [TestCase("DrinkJar", 9)]
    [TestCase("DrinkTeacup", 4)]
    public async Task VesselFollowsLiquidAndGlassLayers(string prototype, int levels)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapStationDrink" + prototype);
                var appearance = Client.System<AppearanceSystem>();
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var opened in new[] { false, true })
                for (var level = levels; level >= 0; level--)
                {
                    var fraction = level == levels ? 1f : level / (float) levels;
                    var closure = prototype.EndsWith("BottleFull", StringComparison.Ordinal);
                    if (closure)
                        appearance.SetData(uid, OpenableVisuals.Opened, opened);
                    appearance.SetData(uid, SolutionContainerVisuals.SolutionName, "drink");
                    appearance.SetData(uid, SolutionContainerVisuals.FillFraction, fraction);
                    appearance.SetData(uid, SolutionContainerVisuals.Color, Color.Red);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(scene.TrySolutionGlassParts(uid, sprite, model, 0, out var parts, out var key, out _), Is.True);
                    Assert.That(parts.Any(p => p.Label == "Fill"), Is.EqualTo(level > 0));
                    if (closure)
                        Assert.That(key, Does.Contain(opened ? "icon_open" : "icon_empty"));
                    if (level > 0)
                        Assert.That(key, Does.Contain("fill-" + level));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

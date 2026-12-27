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
public sealed class CMU3DMedicalBottleTest : GameTest
{
    [Test]
    public async Task MedicalBottleSeparatesCapFromFill()
    {
        const string prototype = "RMCBottleMindbreaker";
        const int levels = 5;
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapMedicalBottleMindbreaker");
                var appearance = Client.System<AppearanceSystem>();
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var opened in new[] { false, true })
                for (var level = levels; level >= 0; level--)
                {
                    var fraction = level == levels ? 1f : level / (float) levels;
                    appearance.SetData(uid, OpenableVisuals.Opened, opened);
                    appearance.SetData(uid, SolutionContainerVisuals.SolutionName, "drink");
                    appearance.SetData(uid, SolutionContainerVisuals.FillFraction, fraction);
                    appearance.SetData(uid, SolutionContainerVisuals.Color, Color.Red);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(scene.TrySolutionGlassParts(uid, sprite, model, 0, out var parts, out var key, out _), Is.True);
                    Assert.That(parts.Any(p => p.Label.StartsWith("Fill ", StringComparison.Ordinal)), Is.EqualTo(level > 0));
                    Assert.That(parts.Any(p => p.Label.StartsWith("Overlay ", StringComparison.Ordinal)), Is.EqualTo(!opened));
                    if (level > 0)
                        Assert.That(key, Does.Contain("bottle-1-" + level));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

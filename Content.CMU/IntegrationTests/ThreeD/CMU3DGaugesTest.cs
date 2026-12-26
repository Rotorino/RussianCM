using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Chemistry;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DGaugesTest : GameTest
{
    [TestCase("CMMiniTank", 5)]
    [TestCase("RMCES11MobileFuelCanister", 5)]
    public async Task VesselFollowsLiquidAndGlassLayers(string prototype, int levels)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapGauge" + prototype);
                var appearance = Client.System<AppearanceSystem>();
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                for (var level = levels; level >= 0; level--)
                {
                    var fraction = level == levels ? 1f : level / (float) levels;
                    appearance.SetData(uid, SolutionContainerVisuals.FillFraction, fraction);
                    appearance.SetData(uid, SolutionContainerVisuals.Color, Color.Red);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(scene.TrySolutionGlassParts(uid, sprite, model, 0, out var parts, out var key, out _), Is.True);
                    Assert.That(parts.Any(p => p.Label == "Liquid gauge"), Is.EqualTo(level > 0));
                    if (level > 0)
                        Assert.That(key, Does.Contain("minitank" + level));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

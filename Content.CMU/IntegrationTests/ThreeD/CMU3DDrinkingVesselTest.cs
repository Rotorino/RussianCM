using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Chemistry;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DDrinkingVesselTest : GameTest
{
    [TestCase("DrinkMugBlack", 3)]
    [TestCase("DrinkShotGlass", 2)]
    [TestCase("RMCPaperCup", 3)]
    [TestCase("RMCWestonYamadaCup", 3)]
    [TestCase("RMCThreeSunEmpireCup", 3)]
    [TestCase("RMCColonyLiberationFrontCup", 3)]
    [TestCase("RMCSocialistPPCup", 3)]
    [TestCase("RMCUnitedNationsCup", 3)]
    [TestCase("RMCBucket", 3)]
    public async Task VesselFollowsLiquidAndGlassLayers(string prototype, int levels)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>(prototype switch
                {
                    "RMCPaperCup" => "CMU3DMapPaperCup",
                    "RMCBucket" => "CMU3DHandRMCBucketCloud",
                    "RMCWestonYamadaCup" => "CMU3DMapCoffeeMugWeyacup",
                    "RMCThreeSunEmpireCup" => "CMU3DMapCoffeeMugTsecup",
                    "RMCColonyLiberationFrontCup" => "CMU3DMapCoffeeMugClfcup",
                    "RMCSocialistPPCup" => "CMU3DMapCoffeeMugSppcup",
                    "RMCUnitedNationsCup" => "CMU3DMapCoffeeMugUncup",
                    _ => "CMU3DMap"+prototype,
                });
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
                    Assert.That(parts.Any(p => p.Label == "Overlay source finish"), Is.EqualTo(prototype == "DrinkShotGlass"));
                    Assert.That(parts.Any(p => (p.Label == "Fill source finish" || p.Label == "Fill finish") && p.Color == Color.Red), Is.EqualTo(level > 0));
                    if (level > 0)
                    {
                        var prefix = prototype switch { "RMCPaperCup" or "RMCWestonYamadaCup" or "RMCThreeSunEmpireCup" or "RMCColonyLiberationFrontCup" or "RMCSocialistPPCup" or "RMCUnitedNationsCup" => "icon-", "RMCBucket" => "bucket-", _ => "fill-" };
                        Assert.That(key, Does.Contain($"{prefix}{level}:True"));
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

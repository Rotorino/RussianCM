using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DUniformMachineTest : GameTest
{
    [TestCase("AU14CLFEquipmentVendor", false)]
    [TestCase("ColMarTechCrewSyntheticColony", true)]
    [TestCase("RMCAutomatedPersonalUniformCloset", true)]
    [TestCase("WeYaExperimentalToolsVendor", true)]
    [TestCase("ColMarTechCrewSyntheticGear", true)]
    [TestCase("AU14CLFphysicianvendor", true)]
    [TestCase("ColMarTechWardrobeCorp", false)]
    [TestCase("ColMarTechSLGear", true)]
    [TestCase("ColMarTechCargoUniform", true)]
    public async Task CabinetFollowsVisibleLayers(string prototype, bool switched)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var match = catalog.Resolve(prototype)!.Value;
                Assert.That(match.Exact, Is.True);
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var sprites = Client.System<SpriteSystem>();
                if (switched)
                {
                    foreach (var powered in new[] { true, false, true })
                    {
                        sprites.LayerSetVisible((uid, sprite), 1, powered);
                        Assert.That(scene.TryCaseOverlay(uid, sprite, match.Model, 1, "off", null,
                            out var poweredParts, out _), Is.True);
                        Assert.That(poweredParts, Is.SameAs(match.Model.SpriteStates[powered ? "base" : "off"].Frames[0].Parts));
                    }
                    sprites.LayerSetColor((uid, sprite), 1, Color.Red);
                    Assert.That(scene.TryCaseOverlay(uid, sprite, match.Model, 1, "off", null,
                        out _, out _), Is.False);
                    return;
                }

                Assert.That(scene.TrySpriteParts(sprite, match.Model, out var parts, out _), Is.True);
                Assert.That(parts, Is.SameAs(match.Model.SpriteStates["base"].Frames[0].Parts));
                Client.System<SpriteSystem>().LayerSetColor((uid, sprite), 0, Color.Red);
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

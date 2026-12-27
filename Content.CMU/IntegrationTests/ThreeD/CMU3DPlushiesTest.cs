using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPlushiesTest : GameTest
{
    [TestCase("CMPlushieTherapy", "therapy")]
    [TestCase("CMPlushieRunnerBeret", "runner_beret")]
    [TestCase("CMPlushieBase", "debug")]
    [TestCase("PlushieRouny", "icon")]
    [TestCase("PlushieLizard", "icon")]
    [TestCase("PlushieLizardMirrored", "icon")]
    [TestCase("PlushieLizardJobCargotechnician", "icon")]
    [TestCase("PlushieXeno", "icon")]
    [TestCase("PlushieArachind", "icon")]
    [TestCase("PlushieRainbowCarp", "rainbowcarpplush")]
    [TestCase("PlushieAtmosian", "icon")]
    [TestCase("PlushieMoth", "icon")]
    [TestCase("RMCPlushieMoth", "icon")]
    public async Task DroppedToyUsesSourceLayer(string prototype, string expected)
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
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out var key), Is.True);
                Assert.That(key, Is.EqualTo(expected + ":0"));
                sprites.LayerSetColor((uid, sprite), 0, Color.Red);
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

}

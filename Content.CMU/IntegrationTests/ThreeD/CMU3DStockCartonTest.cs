using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DStockCartonTest : GameTest
{
    [TestCase("CMUExoticCubeBox", "monkeycubebox")]
    [TestCase("RMCBoxBeaker", "beaker")]
    [TestCase("RMCBoxCardboard", "box")]
    [TestCase("RMCBoxDonkpockets", "donk_kit")]
    [TestCase("RMCBoxIngredients", "box")]
    [TestCase("RMCBoxMousetraps", "box")]
    [TestCase("RMCBoxPaperCups", "box")]
    [TestCase("RMCBoxRegulationTapesFull", "box")]
    public async Task CartonMatchesStockLayer(string prototype, string state)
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
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out var parts, out _), Is.True);
                Assert.That(parts, Is.SameAs(match.Model.SpriteStates[state].Frames[0].Parts));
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

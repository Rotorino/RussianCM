using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPreparedMealTest : GameTest
{
    [TestCase("CMMarinePreparedMealChicken", "chicken")]
    [TestCase("CMMarinePreparedMealCornbread", "cornbread")]
    [TestCase("CMMarinePreparedMealPasta", "pasta")]
    [TestCase("CMMarinePreparedMealPizza", "pizza")]
    [TestCase("CMMarinePreparedMealPork", "pork")]
    [TestCase("CMMarinePreparedMealTofu", "tofu")]
    [TestCase("RMCMarinePreparedMealFruitcake", "fruit_cake")]
    [TestCase("RMCMarinePreparedMealGingerbread", "gingerbread")]
    [TestCase("RMCMarinePreparedMealRCMFish", "rmc_fish")]
    [TestCase("RMCMarinePreparedMealRCMKatsu", "rmc_katsu")]
    [TestCase("RMCMarinePreparedMealRCMMeat", "rmc_meat")]
    [TestCase("RMCMarinePreparedMealRCMSausage", "rmc_sausage")]
    [TestCase("RMCMarinePreparedMealRCMTikka", "rmc_tikka")]
    [TestCase("RMCTrayEmpty", "mretray_empty")]
    public async Task TrayMatchesStockLayer(string prototype, string state)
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

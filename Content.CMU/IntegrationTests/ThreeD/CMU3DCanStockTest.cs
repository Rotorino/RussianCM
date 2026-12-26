using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Nutrition.Components;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DCanStockTest : GameTest
{
    [TestCase("CMDrinkCanAle", "icon")]
    [TestCase("CMDrinkCanBobdaBlueDiet", "icon")]
    [TestCase("CMDrinkCanBobdaCherryDiet", "icon")]
    [TestCase("CMDrinkCanBobdaClassicDiet", "icon")]
    [TestCase("CMDrinkCanBobdaCranberry", "icon")]
    [TestCase("CMDrinkCanBobdaDiet", "icon")]
    [TestCase("CMDrinkCanBobdaGrape", "icon")]
    [TestCase("CMDrinkCanBobdaLime", "icon")]
    [TestCase("CMDrinkCanBobdaPeach", "icon")]
    [TestCase("CMDrinkCanBobdaPineapple", "icon")]
    [TestCase("CMDrinkCanBobdaVanilla", "icon")]
    [TestCase("CMDrinkCanBoda", "icon")]
    [TestCase("CMDrinkCanBodaPlyus", "icon")]
    [TestCase("CMDrinkCanFruitBeer", "icon")]
    [TestCase("CMDrinkCanGrape", "icon")]
    [TestCase("CMDrinkCanIcedTea", "icon")]
    [TestCase("CMDrinkCanLemonLime", "icon")]
    [TestCase("CMDrinkCanSoda", "icon")]
    [TestCase("CMDrinkCanSpaceUp", "icon")]
    [TestCase("CMDrinkCanStarkist", "icon")]
    [TestCase("CMDrinkCanThirteenLoko", "icon")]
    [TestCase("CMDrinkCanTonic", "icon")]
    public async Task OpeningPreservesTheStockCanLabel(string prototype, string basis)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var match = catalog.Resolve(prototype)!.Value;
                Assert.That(match.Exact, Is.True);
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var opened in new[] { false, true, false })
                {
                    appearance.SetData(uid, OpenableVisuals.Opened, opened);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out var parts, out var key), Is.True);
                    Assert.That(key, Is.EqualTo(basis + ":0"));
                    Assert.That(parts, Is.SameAs(match.Model.SpriteStates[basis].Frames[0].Parts));
                }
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

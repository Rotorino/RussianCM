using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Stacks;
using Content.Shared.Storage.Components;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DStationFoodTest : GameTest
{
    [Test]
    public async Task CartonTracksOpenAndCountLayers()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            const string prototype = "EggBoxBroken";
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var match = catalog.Resolve(prototype)!.Value;
                Assert.That(match.Exact, Is.True);
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var appearance = Client.System<AppearanceSystem>();
                var sprites = Client.System<SpriteSystem>();

                foreach (var open in new[] { false, true })
                for (var count = 0; count <= 12; count++)
                {
                    appearance.SetData(uid, SharedBagOpenVisuals.BagState, open ? SharedBagState.Open : SharedBagState.Closed);
                    appearance.SetData(uid, StackVisuals.Hide, !open);
                    appearance.SetData(uid, StackVisuals.MaxCount, 12);
                    appearance.SetData(uid, StackVisuals.Actual, count);
                    appearance.OnChangeData(uid, sprite);
                    var state = !open ? "box-closed" : count == 0 ? "box-open" : $"box{count}";
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(match.Model.SpriteStates[state].Frames[0].Parts));
                }

                sprites.LayerSetVisible((uid, sprite), 4, false);
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [TestCase("FoodSoupStew")]
    [TestCase("FoodSoupTomato")]
    [TestCase("FoodSoupMiso")]
    [TestCase("FoodSaladCaesar")]
    [TestCase("FoodMeatBearCutletCooked")]
    public async Task CompositeRequiresBothStockLayers(string prototype)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapStationFood" + prototype);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                Assert.That(parts, Is.SameAs(model.SpriteStates[model.ReferenceState!].Frames[0].Parts));
                Client.System<SpriteSystem>().LayerSetVisible((uid, sprite), 1, false);
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

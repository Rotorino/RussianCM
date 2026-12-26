using Content.Shared.Stacks;
using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterMaterialTest : GameTest
{
    [Test]
    public async Task MaterialDisplaysFollowStockStackStates()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var appearance = Client.System<AppearanceSystem>();
            var sprites = Client.System<SpriteSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(m => m.ID.StartsWith("CMU3DMapHunterMaterial", StringComparison.Ordinal)).ToArray();
            Assert.That(models, Has.Length.EqualTo(28));
            foreach (var model in models)
            {
                var owner = model.ReferencePrototype!;
                var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(catalog.Resolve(owner)!.Value.Model, Is.SameAs(model));
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, owner);
                    Assert.That(parts, Is.SameAs(model.SpriteStates[model.ReferenceState!].Frames.Single().Parts));
                    Assert.That(Vector2.Distance(model.GroundOffset, sprite.Offset), Is.LessThan(.00009f));
                    if (CEntMan.HasComponent<StackComponent>(uid))
                    {
                        appearance.SetData(uid, StackVisuals.MaxCount, 50);
                        foreach (var count in new[] { 1, 12, 13, 24, 25, 37, 38, 50 })
                        {
                            appearance.SetData(uid, StackVisuals.Actual, count);
                            appearance.OnChangeData(uid, sprite);
                            var state = owner == "CMUSheetRunedSandstone"
                                ? count < 13 ? "runed" : count < 25 ? "runed_2" : count < 38 ? "runed_3" : "runed_4"
                                : model.ReferenceState!;
                            Assert.That(scene.TrySpriteParts(sprite, model, out parts, out _), Is.True, owner);
                            Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames.Single().Parts));
                        }
                    }
                    sprites.LayerSetColor((uid, sprite), 0, Color.Red);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }
}

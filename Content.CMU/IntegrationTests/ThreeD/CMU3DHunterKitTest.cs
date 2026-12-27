using Content.Shared.Stacks;
using Content.Shared.Chemistry;
using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterKitTest : GameTest
{
    [Test]
    public async Task EquipmentFollowsStockLayersAndCrystalFill()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var appearance = Client.System<AppearanceSystem>();
            var sprites = Client.System<SpriteSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(m => m.ID.StartsWith("CMU3DMapHunterKit", StringComparison.Ordinal)).ToArray();
            Assert.That(models, Has.Length.EqualTo(32));
            foreach (var model in models)
            {
                var owner = model.ReferencePrototype!;
                var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(catalog.Resolve(owner)!.Value.Model, Is.SameAs(model));
                    if (model.ReferenceState == "crystal")
                    {
                        foreach (var fraction in new[] { 0f, .5f, 1f, .99f, 1f, 0f })
                        {
                            appearance.SetData(uid, SolutionContainerVisuals.FillFraction, fraction);
                            appearance.OnChangeData(uid, sprite);
                            var expected = fraction == 1f ? "thwei_1" : "crystal";
                            Assert.That(scene.TrySpriteParts(sprite, model, out var frame, out var key), Is.True, owner);
                            Assert.That(key, Does.StartWith(expected + ":"));
                            Assert.That(model.SpriteStates[expected].Frames.Any(f => ReferenceEquals(f.Parts, frame)), Is.True);
                        }
                    }
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, owner);
                    Assert.That(parts, Is.SameAs(model.SpriteStates[model.ReferenceState!].Frames.Single().Parts));
                    Assert.That(Vector2.Distance(model.GroundOffset, sprite.Offset), Is.LessThan(.00009f));
                    if (CEntMan.HasComponent<StackComponent>(uid))
                    {
                        appearance.SetData(uid, StackVisuals.MaxCount, 10);
                        foreach (var count in new[] { 1, 4, 7, 10 })
                        {
                            appearance.SetData(uid, StackVisuals.Actual, count);
                            appearance.OnChangeData(uid, sprite);
                            var state = model.ReferenceState!;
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

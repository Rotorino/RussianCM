using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPrintBoxesTest : GameTest
{
    [Test]
    public async Task CartonsRequireTheirOriginalPrintedLabels()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var sprites = Client.System<SpriteSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(m => m.ID.StartsWith("CMU3DMapPrintBox", StringComparison.Ordinal)).ToArray();
            Assert.That(models, Has.Length.EqualTo(8));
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
                    sprites.LayerSetVisible((uid, sprite), 1, false);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
                    sprites.LayerSetVisible((uid, sprite), 1, true);
                    sprites.LayerSetColor((uid, sprite), 1, Color.Red);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
                    sprites.LayerSetColor((uid, sprite), 1, Color.White);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.True);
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

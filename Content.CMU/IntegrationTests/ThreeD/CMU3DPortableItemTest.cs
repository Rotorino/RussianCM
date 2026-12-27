using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPortableItemTest : GameTest
{
    [Test]
    public async Task GroundSpritesMatchPortableModels()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray();
            var catalog = new CMU3DSceneCatalog(models, _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var portable = models.Where(m => m.ID.StartsWith("CMU3DPortableItem", StringComparison.Ordinal)).ToArray();
            Assert.That(portable, Has.Length.EqualTo(227));
            Assert.That(portable.SelectMany(m => m.SourcePrototypes).Distinct().Count(), Is.EqualTo(241));
            foreach (var model in portable)
            foreach (var owner in model.SourcePrototypes)
            {
                var match = catalog.Resolve(owner)!.Value;
                Assert.That(match.Exact, Is.True, owner);
                Assert.That(match.Model.ID, Is.EqualTo(model.ID), owner);
                var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var state = sprite.AllLayers.Single(layer => layer.Visible).RsiState.Name!;
                    Assert.That(state, Is.EqualTo(model.ReferenceState), owner);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, owner);
                    Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames.Single().Parts));
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }
}

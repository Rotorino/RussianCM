using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Storage.Components;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DEverydayTest : GameTest
{
    [Test]
    public async Task DroppedPropsFollowTheirPrototypeLayers()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var appearance = Client.System<AppearanceSystem>();
            var sprites = Client.System<SpriteSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(m => m.ID.StartsWith("CMU3DMapEveryday", StringComparison.Ordinal)).ToArray();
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
                    Assert.That(model.SpriteStates[model.ReferenceState!].Frames.Any(f => ReferenceEquals(f.Parts, parts)),
                        Is.True, owner);
                    Assert.That(sprite.Offset, Is.EqualTo(Vector2.Zero), owner);
                    if (owner is "RMCAshtrayBronze" or "RMCAshtrayGlass")
                    {
                        foreach (var level in new[] { 1, 2, 0 })
                        {
                            appearance.SetData(uid, StorageFillVisuals.FillLevel, level);
                            appearance.OnChangeData(uid, sprite);
                            Assert.That(scene.TrySpriteParts(sprite, model, out var filled, out _), Is.True, owner);
                            Assert.That(filled, Is.SameAs(model.SpriteStates[$"icon-{level}"].Frames.Single().Parts));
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

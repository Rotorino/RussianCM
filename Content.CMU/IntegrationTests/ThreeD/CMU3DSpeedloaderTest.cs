using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Weapons.Ranged.Components;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DSpeedloaderTest : GameTest
{
    [Test]
    public async Task GroundSpeedloadersFollowEachStockOverlay()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            foreach (var id in new[] { "RMCSpeedLoader357Hollowpoint", "RMCSpeedLoaderM44" })
            {
                var match = catalog.Resolve(id)!.Value;
                Assert.That(match.Exact, Is.True, id);
                var model = match.Model;
                Assert.That(model.ReferencePrototype, Is.EqualTo(id), id);
                Assert.That(model.SpriteStates.Count, Is.EqualTo(6), id);
                var uid = CEntMan.Spawn(id, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var keys = new HashSet<string>();
                    for (var step = 5; step >= 1; step--)
                    {
                        var state = $"base-{step}";
                        sprites.LayerSetRsiState((uid, sprite), GunVisualLayers.Mag, state);
                        sprites.LayerSetVisible((uid, sprite), GunVisualLayers.Mag, true);
                        Assert.That(scene.TrySpriteParts(sprite, model, out var loaded, out var key), Is.True, state);
                        Assert.That(loaded, Is.EqualTo(model.SpriteStates[state].Frames[0].Parts), state);
                        Assert.That(keys.Add(key), Is.True, state);
                        sprites.LayerSetVisible((uid, sprite), GunVisualLayers.Mag, false);
                        Assert.That(scene.TrySpriteParts(sprite, model, out var empty, out var hidden), Is.True, id);
                        Assert.That(empty, Is.EqualTo(model.SpriteStates["base"].Frames[0].Parts));
                        Assert.That(hidden, Is.Not.EqualTo(key));
                    }

                    sprites.LayerSetRsiState((uid, sprite), GunVisualLayers.Mag, "base");
                    sprites.LayerSetVisible((uid, sprite), GunVisualLayers.Mag, true);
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

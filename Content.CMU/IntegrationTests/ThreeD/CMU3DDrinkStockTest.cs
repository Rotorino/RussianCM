using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Stacks;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DDrinkStockTest : GameTest
{
    [Test]
    public async Task PackTracksVisiblePrefix()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            const string prototype = "RMCBeerPack";
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var match = catalog.Resolve(prototype)!.Value;
                Assert.That(match.Exact, Is.True);
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var appearance = Client.System<AppearanceSystem>();
                var sprites = Client.System<SpriteSystem>();

                foreach (var count in new[] { 6, 5, 4, 3, 2, 1, 0, 6 })
                {
                    appearance.SetData(uid, StackVisuals.Actual, count);
                    appearance.OnChangeData(uid, sprite);
                    var resolved = scene.TrySpriteParts(sprite, match.Model, out var parts, out _);
                    Assert.That(resolved, Is.EqualTo(count > 0));
                    if (resolved)
                        Assert.That(parts, Is.SameAs(match.Model.SpriteStates[$"6-pack-{count}"].Frames[0].Parts));
                }

                sprites.LayerSetVisible((uid, sprite), 2, false);
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

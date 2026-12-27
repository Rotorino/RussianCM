using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DCandleTest : GameTest
{
    [TestCase("CandleInfinite", "fire-big")]
    [TestCase("CandleBlackInfinite", "fire-big")]
    [TestCase("CandleBlueInfinite", "fire-big")]
    [TestCase("CandleBlueSmallInfinite", "fire-small")]
    [TestCase("RMCCandle", "candle1")]
    [TestCase("RMCCandle4", "candle4")]
    public async Task CandleFollowsLiveLayer(string prototype, string state)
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
                var sprites = Client.System<SpriteSystem>();
                var animated = state.StartsWith("fire-", StringComparison.Ordinal);
                Assert.That(sprites.TryGetLayer((uid, sprite), animated ? 1 : 0, out var layer, false), Is.True);
                Assert.That(parts, Is.SameAs(match.Model.SpriteStates[state].Frames[layer!.AnimationFrame].Parts));
                if (animated)
                {
                    sprites.LayerSetVisible((uid, sprite), 1, false);
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False);
                    sprites.LayerSetVisible((uid, sprite), 1, true);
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

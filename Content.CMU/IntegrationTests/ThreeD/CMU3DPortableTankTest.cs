using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPortableTankTest : GameTest
{
    [TestCase("RMCDoubleEmergencyOxygenTank")]
    [TestCase("RMCGasTankOxygenFilled")]
    [TestCase("RMCGasTankPhoronFilled")]
    public async Task IntegrityOverlayTakesBackTheSprite(string prototype)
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
                var sprites = Client.System<SpriteSystem>();
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out var key), Is.True);
                Assert.That(key, Is.EqualTo("icon:0"));
                sprites.LayerSetVisible((uid, sprite), 1, true);
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False);
                sprites.LayerSetVisible((uid, sprite), 1, false);
                sprites.LayerSetVisible((uid, sprite), 2, true);
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False);
                sprites.LayerSetVisible((uid, sprite), 2, false);
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.True);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

}

using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DTacticalLanternTest : GameTest
{
    [Test]
    public async Task TacticalLanternTracksItsLightLayer()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            const string id = "CMUFlashlightLanternTactical";
            var match = catalog.Resolve(id)!.Value;
            Assert.That(match.Exact, Is.True);
            var model = match.Model;
            Assert.That(model.ID, Is.EqualTo("CMU3DMapTacticalLantern"));
            var uid = CEntMan.Spawn(id, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                Assert.That(sprites.LayerMapTryGet((uid, sprite), "light", out var light, false), Is.True);
                Assert.That(light, Is.EqualTo(1));
                sprites.LayerSetVisible((uid, sprite), light, false);
                Assert.That(scene.TrySpriteParts(sprite, model, out var unlit, out var offKey), Is.True);
                Assert.That(unlit, Is.EqualTo(model.SpriteStates["lantern"].Frames[0].Parts));
                sprites.LayerSetVisible((uid, sprite), light, true);
                Assert.That(scene.TrySpriteParts(sprite, model, out var lit, out var onKey), Is.True);
                Assert.That(lit, Is.EqualTo(model.SpriteStates["lantern-on"].Frames[0].Parts));
                Assert.That(onKey, Is.Not.EqualTo(offKey));
                sprites.LayerSetRsiState((uid, sprite), light, "lantern");
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

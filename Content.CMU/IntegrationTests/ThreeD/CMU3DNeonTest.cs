using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DNeonTest : GameTest
{
    [Test]
    public async Task NeonRequiresVisibleAnimatedFaceAndHiddenPowerLayer()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var sprites = Client.System<SpriteSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            foreach (var owner in new[] { "RMCOverheadSignNeonMisc", "RMCOverheadSignNeonWeYaMartOffset" })
            {
                var model = catalog.Resolve(owner)!.Value.Model;
                Assert.That(model.ID, Is.EqualTo("CMU3DMapNeon" + owner["RMCOverheadSignNeon".Length..]));
                var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var frame = sprite.LayerData[0].AnimationFrame;
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, owner);
                    Assert.That(parts, Is.SameAs(model.SpriteStates[model.ReferenceState!].Frames[frame].Parts));
                    sprites.LayerSetVisible((uid, sprite), 1, true);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
                    sprites.LayerSetVisible((uid, sprite), 1, false);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.True);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }
}

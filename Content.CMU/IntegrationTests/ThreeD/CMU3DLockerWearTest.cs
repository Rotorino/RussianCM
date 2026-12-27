using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DLockerWearTest : GameTest
{
    [TestCase("RMCArmorTMCCAlt")]
    [TestCase("CMArmorM3VLBallistics")]
    public async Task DroppedGarmentFollowsLampLayers(string prototype)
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
                foreach (var enabled in new[] { true, false, true })
                {
                    Assert.That(sprites.LayerMapTryGet((uid, sprite), "light", out var index, false), Is.True);
                    sprites.LayerSetVisible((uid, sprite), index, enabled);
                    Assert.That(scene.TryGarmentParts(uid, sprite, match.Model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(match.Model.SpriteStates[enabled ? "lamp-on" : "icon"].Frames[0].Parts));
                }
                sprites.LayerSetColor((uid, sprite), 0, Color.Red);
                Assert.That(scene.TryGarmentParts(uid, sprite, match.Model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

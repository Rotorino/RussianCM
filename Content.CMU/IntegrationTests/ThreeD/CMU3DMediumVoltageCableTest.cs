using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DMediumVoltageCableTest : GameTest
{
    [Test]
    public async Task CableRequiresMatchingVisibleJacketAndStripe()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn("CableMV", MapCoordinates.Nullspace);
            try
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var sprites = Client.System<SpriteSystem>();
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapMVCable");
                sprites.SetVisible((uid, sprite), true);
                for (var mask = 0; mask < 16; mask++)
                {
                    sprites.LayerSetRsiState((uid, sprite), 0, $"mvcable_{mask}");
                    sprites.LayerSetRsiState((uid, sprite), 1, $"mvstripes_{mask}");
                    Assert.That(scene.TryMediumVoltageCable(uid, sprite, model, out _, out var key), Is.True);
                    Assert.That(key, Is.EqualTo($"mvcable_{mask}:0"));
                }
                sprites.LayerSetRsiState((uid, sprite), 1, "mvstripes_0");
                Assert.That(scene.TryMediumVoltageCable(uid, sprite, model, out _, out _), Is.False);
                sprites.LayerSetRsiState((uid, sprite), 0, "mvcable_0");
                sprites.LayerSetColor((uid, sprite), 0, Color.White);
                Assert.That(scene.TryMediumVoltageCable(uid, sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DNanoMedTest : GameTest
{
    [TestCase("RMCNanoMed", "CMU3DMapNanoMed")]
    [TestCase("ColMarTechEquipment", "CMU3DMapColMarTechEquipment")]
    [TestCase("ColMarTechGuns", "CMU3DMapColMarTechGuns")]
    [TestCase("ColMarTechFood", "CMU3DMapColMarTechFood")]
    public async Task DispenserFollowsActualDisplayFrame(string prototype, string modelId)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var sprites = Client.System<SpriteSystem>();
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                foreach (var (state, pose) in model.SpriteStates)
                {
                    if (state == "off")
                        continue;
                    sprites.LayerSetRsiState((uid, sprite), 1, state);
                    for (var frame = 0; frame < pose.Frames.Count; frame++)
                    {
                        sprites.LayerSetAnimationTime((uid, sprite), 1, frame * .1f + .01f);
                        Assert.That(scene.TryCaseOverlay(uid, sprite, model, 1, "off", null, out _, out var key), Is.True);
                        Assert.That(key, Is.EqualTo($"{state}:{frame}"));
                    }
                }
                sprites.LayerSetVisible((uid, sprite), 1, false);
                Assert.That(scene.TryCaseOverlay(uid, sprite, model, 1, "off", null, out _, out var hiddenKey), Is.True);
                Assert.That(hiddenKey, Is.EqualTo("off:0"));
                sprites.LayerSetVisible((uid, sprite), 1, true);
                sprites.LayerSetRsiState((uid, sprite), 1, "panel");
                Assert.That(scene.TryCaseOverlay(uid, sprite, model, 1, "off", null, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Power;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Radio;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DIntercomTest : GameTest
{
    [TestCase("CMIntercomColony")]
    [TestCase("AUColonyIntercom")]
    public async Task DisplayAndRadioIndicatorsRemainIndependent(string prototype)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DWallIntercom");
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var power in new[] { false, true })
                foreach (var transmitting in new[] { false, true })
                foreach (var receiving in new[] { false, true })
                {
                    sprites.LayerSetVisible((uid,sprite), PowerDeviceVisualLayers.Powered,power);
                    sprites.LayerSetVisible((uid,sprite), RadioDeviceVisualLayers.Broadcasting,transmitting);
                    sprites.LayerSetVisible((uid,sprite), RadioDeviceVisualLayers.Speaker,receiving);
                    var state = power ? "intercom" : "intercom-p";
                    var elapsed = .01f;
                    var pose = model.SpriteStates[state];
                    for (var frame=0; frame<pose.Frames.Count; frame++)
                    {
                        if (power)
                            sprites.LayerSetAnimationTime((uid,sprite), PowerDeviceVisualLayers.Powered, elapsed);
                        Assert.That(scene.TryIntercomParts(uid,sprite,model,out var parts,out var key),Is.True);
                        Assert.That(key,Is.EqualTo($"{state}:{frame}"+(transmitting ? ":broadcasting" : "")+
                            (receiving ? ":speaker" : "")));
                        Assert.That(parts.Count,Is.EqualTo(pose.Frames[frame].Parts.Count+(transmitting?1:0)+(receiving?1:0)));
                        elapsed += pose.Delays[frame];
                    }
                }
                sprites.LayerSetColor((uid,sprite),RadioDeviceVisualLayers.Speaker,Color.Red);
                Assert.That(scene.TryIntercomParts(uid,sprite,model,out _,out _),Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

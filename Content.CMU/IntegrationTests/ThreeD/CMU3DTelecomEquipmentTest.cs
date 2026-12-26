using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Power;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DTelecomEquipmentTest : GameTest
{
    [Test]
    public async Task LivePowerLayerSelectsTheAuthoredComposition()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            foreach (var name in new[] { "OSServerBox", "Broadcaster", "Hub", "Relay", "SensorComputer3" })
            {
                var item = CEntMan.Spawn("RMCTelecom" + name, MapCoordinates.Nullspace);
                try
                {
                    var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapTelecom" + name);
                    var sprite = CEntMan.GetComponent<SpriteComponent>(item);
                    var overlay = CMU3DLiveSceneSystem.TelecomOverlay(model.ID)!;
                    foreach (var active in new[] { false, true })
                    {
                        sprites.LayerSetVisible((item, sprite), PowerDeviceVisualLayers.Powered, active);
                        Assert.That(scene.TryTelecomParts(item, sprite, model, overlay, out var parts, out var key), Is.True);
                        var state = active ? overlay : model.ReferenceState!;
                        Assert.That(key, Does.StartWith(state + ":"));
                        Assert.That(parts.Count, Is.GreaterThan(0));
                    }
                    sprites.LayerSetColor((item, sprite), PowerDeviceVisualLayers.Powered, Color.Red);
                    Assert.That(scene.TryTelecomParts(item, sprite, model, overlay, out _, out _), Is.False);
                }
                finally
                {
                    CEntMan.DeleteEntity(item);
                }
            }
        });
    }
}

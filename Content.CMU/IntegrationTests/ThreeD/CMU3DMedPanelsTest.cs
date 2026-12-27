using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DMedPanelsTest : GameTest
{
    [Test]
    public async Task MedicalControlsFollowVisiblePowerLayer()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var sprites = Client.System<SpriteSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            foreach (var owner in new[] { "RMCChemDispenserGroundWeYu" })
            {
                var model = catalog.Resolve(owner)!.Value.Model;
                var screen = CMU3DLiveSceneSystem.TelecomOverlay(model.ID)!;
                var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    foreach (var powered in new[] { true, false, true })
                    {
                        appearance.SetData(uid, Content.Shared.Power.PowerDeviceVisuals.Powered, powered);
                        appearance.OnChangeData(uid, sprite);
                        Assert.That(scene.TryTelecomParts(uid, sprite, model, screen, out var parts, out _), Is.True);
                        var state = powered ? screen : model.ReferenceState!;
                        Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames[0].Parts));
                    }
                    sprites.LayerSetColor((uid, sprite), 1, Color.Red);
                    Assert.That(scene.TryTelecomParts(uid, sprite, model, screen, out _, out _), Is.False);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }
}

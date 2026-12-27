using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.Synth;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DSynthStationTest : GameTest
{
    [Test]
    public async Task StationFollowsStatusAndCharge()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn("RMCSyntheticMaintenanceStation", MapCoordinates.Nullspace);
            try
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var appearance = Client.System<AppearanceSystem>();
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapSynthStation");
                foreach (var (status, body) in new[]
                         {
                             (RMCSyntheticMaintenanceStationStatus.Empty, "borgcharger0"),
                             (RMCSyntheticMaintenanceStationStatus.Occupied, "borgcharger1"),
                             (RMCSyntheticMaintenanceStationStatus.Off, "borgcharger2")
                         })
                foreach (var (charge, lamp) in new[]
                         {
                             (RMCSyntheticMaintenanceStationCharge.Empty, "statn_c0"),
                             (RMCSyntheticMaintenanceStationCharge.Low, "statn_c20"),
                             (RMCSyntheticMaintenanceStationCharge.Medium, "statn_c60"),
                             (RMCSyntheticMaintenanceStationCharge.High, "statn_c80"),
                             (RMCSyntheticMaintenanceStationCharge.Full, "statn_c100")
                         })
                {
                    appearance.SetData(uid, RMCSyntheticMaintenanceStationVisuals.Status, status);
                    appearance.SetData(uid, RMCSyntheticMaintenanceStationVisuals.Charge, charge);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(scene.TrySynthStationParts(uid, sprite, model, out var parts, out var key), Is.True);
                    Assert.That(key, Is.EqualTo($"{body}:0/{lamp}:0"));
                    Assert.That(parts[^1], Is.SameAs(model.SpriteStates[lamp].Frames[0].Parts[^1]));
                }
                Client.System<SpriteSystem>().LayerSetColor((uid, sprite), 1, Color.Red);
                Assert.That(scene.TrySynthStationParts(uid, sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

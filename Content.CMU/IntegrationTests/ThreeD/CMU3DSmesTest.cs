using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Power.SMES;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Power;
using Content.Shared.SMES;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DSmesTest : GameTest
{
    [Test]
    public async Task EmptySmesFollowsChargeAndFlow()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn("CMSMESEmpty", MapCoordinates.Nullspace);
            try
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapEmptySMES");
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var appearance = Client.System<AppearanceSystem>();
                for (var level = 0; level <= 5; level++)
                foreach (var flow in new[] { ChargeState.Still, ChargeState.Charging, ChargeState.Discharging })
                {
                    appearance.SetData(uid, SmesVisuals.LastChargeLevel, level);
                    appearance.SetData(uid, SmesVisuals.LastChargeState, flow);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(scene.TrySmesParts(uid, sprite, model, out var parts, out var key), Is.True);
                    var input = flow == ChargeState.Charging ? "smes-oc1" : "smes-oc0";
                    var output = flow == ChargeState.Discharging ? "smes-op2" : "smes-op1";
                    Assert.That(key, Is.EqualTo("smes:"+(level==0 ? "" : $"smes-og{level}+")+input+"+"+output));
                    Assert.That(parts.Count(p => p.Unshaded), Is.EqualTo(1+(level>0 ? 1 : 0)+(flow==ChargeState.Discharging ? 0 : 1)));
                }
                Client.System<SpriteSystem>().LayerSetColor((uid, sprite), SmesVisualLayers.Input, Color.Red);
                Assert.That(scene.TrySmesParts(uid, sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

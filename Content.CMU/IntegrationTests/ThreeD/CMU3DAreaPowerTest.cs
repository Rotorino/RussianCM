using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.Power;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DAreaPowerTest : GameTest
{
    [Test]
    public async Task LivePowerControllerSelectsChargeAndServiceFaces()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn("CMApcNoPower", MapCoordinates.Nullspace);
            try
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var sprites = Client.System<SpriteSystem>();
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                sprites.SetOffset((uid, sprite), new Vector2(-.5f, -1.5f));
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapAreaPowerNorth");
                foreach (var state in new[] { "display-charging", "display-full", "display-lack" })
                {
                    sprites.LayerSetRsiState((uid, sprite), RMCApcSpriteLayers.ChargeState, state);
                    Assert.That(scene.TryAreaPowerParts(uid, sprite, model, MathF.PI, out _, out var key, out var offset), Is.True);
                    Assert.That(key, Does.StartWith(state + ":"));
                    Assert.That(Vector2.Distance(offset,new Vector2(.5f,1.5f)), Is.LessThan(1e-5f));
                }
                foreach (var layer in Enum.GetValues<RMCApcSpriteLayers>())
                    sprites.LayerSetVisible((uid, sprite), layer, false);
                foreach (var state in new[] { "apcewires", "apc1", "apc2" })
                {
                    sprites.LayerSetRsiState((uid, sprite), "base", state);
                    Assert.That(scene.TryAreaPowerParts(uid, sprite, model, MathF.PI, out _, out var key, out _), Is.True);
                    Assert.That(key, Is.EqualTo(state + ":0"));
                }
                sprites.LayerSetVisible((uid, sprite), RMCApcSpriteLayers.Lighting, true);
                Assert.That(scene.TryAreaPowerParts(uid, sprite, model, MathF.PI, out _, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

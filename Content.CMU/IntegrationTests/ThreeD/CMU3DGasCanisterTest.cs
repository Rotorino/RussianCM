using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Atmos.Piping.Binary.Components;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Construction.EntitySystems;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DGasCanisterTest : GameTest
{
    [TestCase(false)]
    [TestCase(true)]
    public async Task CanisterFollowsPressureAndTankLayers(bool reserveTankFirst)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn("CMUCanisterEmpty", MapCoordinates.Nullspace);
            try
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapGasCanisterGrey");
                var pulse = CProtoMan.Index(model.InsertedTankIndicator!.Value).SpriteStates["can-o0"];
                Assert.That(pulse.Frames, Has.Count.EqualTo(6));
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var sprites = Client.System<SpriteSystem>();
                var appearance = Client.System<AppearanceSystem>();
                var scene = Client.System<CMU3DLiveSceneSystem>();
                foreach (var layer in new[] { "pressureLight", "tankInserted" })
                    if (sprites.LayerMapTryGet((uid, sprite), layer, out var existing, false))
                        sprites.RemoveLayer((uid, sprite), existing);
                sprites.LayerMapReserve((uid, sprite), reserveTankFirst ? "tankInserted" : "pressureLight");
                appearance.SetData(uid, AnchorVisuals.Anchored, true);
                appearance.SetData(uid, GasCanisterVisuals.TankInserted, true);
                foreach (var level in new[] { 3, 2, 1, 0 })
                {
                    appearance.SetData(uid, GasCanisterVisuals.PressureState, level);
                    appearance.OnChangeData(uid, sprite);
                    for (var i = 0; i < (level == 0 ? 6 : 1); i++)
                    {
                        sprites.LayerSetAnimationTime((uid, sprite), "pressureLight", i * .1f + .001f);
                        Assert.That(scene.TryCanisterParts(uid, sprite, model, out var parts, out var key), Is.True);
                        Assert.That(key, Does.StartWith($"can-o{level}:{i}:port:tank"));
                        Assert.That(parts.Any(p => p.Label == "can-connector"), Is.True);
                        Assert.That(parts.Any(p => p.Label == "can-open"), Is.True);
                        Assert.That(parts.Any(p => p.Label == "Pressure indicator" && p.Unshaded), Is.True);
                        Assert.That(parts.Any(p => p.Label == "Pressure indicator over installed tank"),
                            Is.EqualTo(reserveTankFirst && level == 0));
                        if (reserveTankFirst && level == 0)
                        {
                            var patch = parts.Single(p => p.Label == "Pressure indicator over installed tank");
                            Assert.That(patch, Is.SameAs(pulse.Frames[i].Parts.Single()));
                            Assert.That(patch.Max.X-patch.Min.X, Is.EqualTo(1f/32).Within(.000001f));
                            Assert.That(patch.Max.Z-patch.Min.Z, Is.EqualTo(2f/26).Within(.000001f));
                        }
                    }
                }
                appearance.SetData(uid, AnchorVisuals.Anchored, false);
                appearance.SetData(uid, GasCanisterVisuals.TankInserted, false);
                appearance.OnChangeData(uid, sprite);
                Assert.That(scene.TryCanisterParts(uid, sprite, model, out var detached, out _), Is.True);
                Assert.That(detached.Any(p => p.Label is "can-open" or "can-connector"), Is.False);
                sprites.LayerSetColor((uid, sprite), "pressureLight", Color.Red);
                Assert.That(scene.TryCanisterParts(uid, sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

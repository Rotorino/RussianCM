using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Atmos.Piping.Binary.Components;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Lock;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPressureVesselTest : GameTest
{
    [TestCase("OxygenCanister")]
    [TestCase("AirCanister")]
    [TestCase("NitrousOxideCanister")]
    [TestCase("AmmoniaCanister")]
    [TestCase("TritiumCanister")]
    [TestCase("FrezonCanister")]
    [TestCase("CarbonDioxideCanister")]
    [TestCase("NitrogenCanister")]
    [TestCase("PlasmaCanister")]
    [TestCase("WaterVaporCanister")]
    public async Task LockAndPressureStayIndependent(string prototype)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var model = catalog.Resolve(prototype)!.Value.Model;
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var sprites = Client.System<SpriteSystem>();
                var appearance = Client.System<AppearanceSystem>();
                var scene = Client.System<CMU3DLiveSceneSystem>();
                foreach (var locked in new[] { false, true })
                foreach (var level in new[] { 3, 2, 1, 0 })
                {
                    appearance.SetData(uid, LockVisuals.Locked, locked);
                    appearance.SetData(uid, GasCanisterVisuals.PressureState, level);
                    appearance.OnChangeData(uid, sprite);
                    for (var i = 0; i < (level == 0 ? 2 : 1); i++)
                    {
                        sprites.LayerSetAnimationTime((uid, sprite), "pressureLight", i * .2f + .001f);
                        Assert.That(scene.TryCanisterParts(uid, sprite, model, out var parts, out var key), Is.True);
                        var lamp = locked ? "locked" : "unlocked";
                        Assert.That(key, Is.EqualTo($"can-o{level}:{i}:{lamp}"));
                        Assert.That(parts.Count(p => p.Label == lamp), Is.EqualTo(1));
                        Assert.That(parts.Count(p => p.Label == $"can-o{level}"), Is.EqualTo(i == 0 ? 1 : 0));
                    }
                }
                appearance.SetData(uid, GasCanisterVisuals.TankInserted, true);
                appearance.OnChangeData(uid, sprite);
                Assert.That(scene.TryCanisterParts(uid, sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

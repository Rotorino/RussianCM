using System.Numerics;
using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Toggleable;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DLighterTest : GameTest
{
    [TestCase("RMCLighter", "lighter_c")]
    [TestCase("RMCLighter", "lighter_r")]
    [TestCase("RMCLighter", "lighter_g")]
    [TestCase("RMCLighter", "lighter_y")]
    [TestCase("RMCLighter", "lighter_u")]
    [TestCase("RMCZippo", "closed")]
    [TestCase("RMCZippoGold", "closed")]
    public async Task DroppedLighterKeepsSelectedShellAndFollowsFlame(string prototype, string state)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var sprites = Client.System<SpriteSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var model = catalog.Resolve(prototype)!.Value.Model;
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                if (prototype == "RMCLighter")
                {
                    sprites.LayerSetRsiState((uid, sprite), 0, state);
                    sprites.LayerSetRsiState((uid, sprite), 1, state + "_on");
                    sprites.LayerSetRsiState((uid, sprite), 2, state + "_on");
                }
                foreach (var enabled in new[] { false, true, false })
                {
                    appearance.SetData(uid, ToggleableVisuals.Enabled, enabled);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out var key), Is.True);
                    var shell = enabled && prototype != "RMCLighter" ? "open" : state;
                    Assert.That(key, Does.StartWith(shell + ":0"));
                    Assert.That(parts.Any(p => p.Label == "Flame"), Is.EqualTo(enabled));
                    Assert.That(parts.Where(p => p.Label != "Flame"), Is.EqualTo(model.SpriteStates[shell].Frames[0].Parts));
                }
                sprites.LayerSetVisible((uid, sprite), 2, true);
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [Test]
    public async Task SolarisCopiesShareTheirPivotButKeepSeparateHeights()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var model = catalog.Resolve("RMCZippo")!.Value.Model;
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var maps = CEntMan.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var pivot = new Vector2(80.5f, -120.5f);
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.BeginSheetContacts();
                for (var i = 0; i < 2; i++)
                {
                    var uid = CEntMan.Spawn("RMCZippo", new MapCoordinates(pivot, mapId));
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                    scene.CollectSheetContact(uid, sprite, model, pivot, 0, parts);
                    offsets[uid] = new Vector3(0, 0, .862f);
                }
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets.Count, Is.EqualTo(2));
                Assert.That(offsets.Values.Min(p => p.Z), Is.EqualTo(.862f).Within(.00001f));
                Assert.That(offsets.Values.Max(p => p.Z), Is.EqualTo(1.3015f).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

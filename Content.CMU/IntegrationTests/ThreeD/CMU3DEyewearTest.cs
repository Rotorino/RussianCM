using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Toggleable;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DEyewearTest : GameTest
{
    [TestCase("RMCGlassesReagentHUDGlasses")]
    [TestCase("RMCWeldingGogglesSuperior")]
    public async Task DroppedEyewearFollowsToggleLayer(string prototype)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var match = catalog.Resolve(prototype)!.Value;
                Assert.That(match.Exact, Is.True);
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var appearance = Client.System<AppearanceSystem>();
                var sprites = Client.System<SpriteSystem>();
                foreach (var enabled in new[] { true, false, true })
                {
                    appearance.SetData(uid, ToggleableVisuals.Enabled, enabled);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(sprites.LayerMapTryGet((uid, sprite), ToggleableVisuals.Layer, out var index, false), Is.True);
                    Assert.That(index, Is.GreaterThan(0));
                    Assert.That(scene.TryWeldingParts(uid, sprite, match.Model, out var parts, out _), Is.True);
                    var frames = match.Model.SpriteStates[enabled ? "icon-on" : "icon"].Frames;
                    Assert.That(frames.Count, Is.EqualTo(enabled && prototype == "RMCGlassesReagentHUDGlasses" ? 4 : 1));
                    Assert.That(frames.Any(f => ReferenceEquals(parts, f.Parts)), Is.True);
                }
                sprites.LayerSetColor((uid, sprite), 0, Color.Red);
                Assert.That(scene.TryWeldingParts(uid, sprite, match.Model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [Test]
    public async Task DroppedGlassesRequireStockFrame()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(m => m.ID.StartsWith("CMU3DMapEyewear", StringComparison.Ordinal)).ToArray();
            Assert.That(models, Has.Length.EqualTo(15));
            foreach (var model in models)
            foreach (var owner in model.SourcePrototypes.Where(o =>
                         o is not ("RMCGlassesReagentHUDGlasses" or "RMCWeldingGogglesSuperior")))
            {
                var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(catalog.Resolve(owner)!.Value.Model, Is.SameAs(model));
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, owner);
                    Assert.That(model.SpriteStates[model.ReferenceState!].Frames.Any(f => ReferenceEquals(f.Parts, parts)),
                        Is.True, owner);
                    Assert.That(sprite.Offset, Is.EqualTo(Vector2.Zero), owner);
                    Client.System<SpriteSystem>().LayerSetColor((uid, sprite), 0, Color.Red);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }
}

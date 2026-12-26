using Content.Shared.Light.Components;
using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DDropsTest : GameTest
{
    [Test]
    public async Task DroppedLightsFollowCurrentGlowFrameAndSpentOverlay()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var appearance = Client.System<AppearanceSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(m => m.ID is "CMU3DMapDropCMFlare" or "CMU3DMapDropRuMCFlareWhite" or "CMU3DMapDropRMCFlareCAS").ToArray();
            Assert.That(models, Has.Length.EqualTo(3));
            foreach (var model in models)
            foreach (var owner in model.SourcePrototypes)
            {
                var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(catalog.Resolve(owner)!.Value.Model, Is.SameAs(model));
                    foreach (var phase in new[] { ExpendableLightState.BrandNew, ExpendableLightState.Lit,
                                 ExpendableLightState.PhaseOne, ExpendableLightState.PhaseFive,
                                 ExpendableLightState.Fading, ExpendableLightState.Dead })
                    {
                        appearance.SetData(uid, ExpendableLightVisuals.State, phase);
                        appearance.OnChangeData(uid, sprite);
                        var state = phase switch
                        {
                            ExpendableLightState.BrandNew => "flare",
                            ExpendableLightState.Dead => "flare_spent",
                            _ => "flare_flame",
                        };
                        var frame = state == "flare_flame" ? sprite.LayerData[1].AnimationFrame : 0;
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out var key), Is.True, owner);
                        Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames[frame].Parts));
                        Assert.That(key, Is.EqualTo($"{state}:{frame}"));
                    }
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

using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Toggleable;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DFloodlampTest : GameTest
{
    [TestCase("Floodlight", "floodlight")]
    [TestCase("FloodlightBroken", "floodlight-broken")]
    public async Task WorkLightFollowsHandheldToggle(string prototype, string basis)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var match = catalog.Resolve(prototype)!.Value;
                Assert.That(match.Exact, Is.True);
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var enabled in new[] { false, true, false })
                {
                    if (prototype == "Floodlight")
                    {
                        appearance.SetData(uid, ToggleableVisuals.Enabled, enabled);
                        appearance.OnChangeData(uid, sprite);
                    }
                    var state = enabled && prototype == "Floodlight" ? basis + "-on" : basis;
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out var parts, out _), Is.True);
                    Assert.That(Client.System<SpriteSystem>().TryGetLayer((uid, sprite), 0, out var layer, false), Is.True);
                    Assert.That(parts, Is.SameAs(match.Model.SpriteStates[state].Frames[layer!.AnimationFrame].Parts));
                }
                Client.System<SpriteSystem>().LayerSetColor((uid, sprite), 0, Color.Red);
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

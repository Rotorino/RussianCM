using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Storage.Visualizers;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Storage;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPizzaCartonTest : GameTest
{
    [TestCase("RMCBoxPizza", "CMU3DMapRMCBoxPizza")]
    [TestCase("RMCBoxPizzaMargherita", "CMU3DMapRMCBoxPizza")]
    [TestCase("RMCBoxPizzaGalaxyMushroom", "CMU3DMapRMCBoxPizzaGalaxy")]
    public async Task CartonFollowsTheStockDoorLayer(string prototype, string modelId)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var appearance = Client.System<AppearanceSystem>();
                var scene = Client.System<CMU3DLiveSceneSystem>();
                foreach (var open in new[] { false, true, false })
                {
                    appearance.SetData(uid, StorageVisuals.Open, open);
                    appearance.OnChangeData(uid, sprite);
                    var state = open ? "pizzabox_open" : "pizzabox1";
                    Assert.That(scene.TrySpriteParts(sprite,model,out var parts,out var key),Is.True);
                    Assert.That(key,Is.EqualTo(state+":0"));
                    Assert.That(parts,Is.SameAs(model.SpriteStates[state].Frames[0].Parts));
                }
                Client.System<SpriteSystem>().LayerSetColor((uid,sprite),StorageVisualLayers.Base,Color.Red);
                Assert.That(scene.TrySpriteParts(sprite,model,out _,out _),Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

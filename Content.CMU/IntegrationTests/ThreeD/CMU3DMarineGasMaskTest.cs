using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.Item;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DMarineGasMaskTest : GameTest
{
    [Test]
    public async Task GasMaskFollowsTheCamouflageLayer()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var uid = CEntMan.Spawn("CMMaskGas", MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var model = catalog.Resolve("CMMaskGas")!.Value.Model;
                foreach (var (camo, color) in CEntMan.GetComponent<ItemCamouflageComponent>(uid).Colors!)
                {
                    appearance.SetData(uid, ItemCamouflageVisuals.Camo, camo);
                    appearance.OnChangeData(uid, sprite);
                    var pose = CProtoMan.Index<CMU3DModelPrototype>(model.ID + color.ToHexNoAlpha()[1..]);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(pose.SpriteStates["base"].Frames[0].Parts));
                }
                Client.System<SpriteSystem>().LayerSetColor((uid, sprite), 1, Color.Red);
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

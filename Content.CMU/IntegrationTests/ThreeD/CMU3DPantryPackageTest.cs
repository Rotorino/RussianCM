using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Nutrition.Components;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPantryPackageTest : GameTest
{
    [TestCase("ReagentContainerMayo", "mayo")]
    [TestCase("ReagentContainerOliveoil", "oliveoil")]
    [TestCase("ReagentContainerRice", "rice-big")]
    [TestCase("ReagentContainerCornmeal", "cornmeal-big")]
    public async Task PackageFollowsOpenableLayer(string prototype, string basis)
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
                foreach (var opened in new[] { false, true, false })
                {
                    appearance.SetData(uid, OpenableVisuals.Opened, opened);
                    appearance.OnChangeData(uid, sprite);
                    var state = opened ? basis + "_open" : basis;
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(match.Model.SpriteStates[state].Frames[0].Parts));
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

using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Chemistry;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Nutrition.Components;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DOpenVialTest : GameTest
{
    [Test]
    public async Task OpenVialYieldsToLiquidAndLidLayers()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var model = catalog.Resolve("RMCVial")!.Value.Model;
            Assert.That(model.ID, Is.EqualTo("CMU3DMapOpenVial"));
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var uid = CEntMan.Spawn("RMCVial", MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var opened in new[] { true, false, true })
                foreach (var fraction in new[] { 0f, .5f, 1f, 0f })
                {
                    appearance.SetData(uid, SolutionContainerVisuals.FillFraction, fraction);
                    appearance.SetData(uid, SolutionContainerVisuals.Color, Color.Red);
                    appearance.SetData(uid, OpenableVisuals.Opened, opened);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _),
                        Is.EqualTo(opened && fraction == 0f), $"Open {opened}, fill {fraction}");
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

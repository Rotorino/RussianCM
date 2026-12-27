using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Chemistry;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DWashbasinTest : GameTest
{
    [TestCase("Sink")]
    [TestCase("SinkEmpty")]
    [TestCase("SinkStemlessWater")]
    public async Task DrainLayerFollowsBowlContents(string prototype)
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
                var liquid = catalog.WashbasinFill()!;
                // A prefilled sink can still have the supply tank selected at spawn.
                appearance.SetData(uid, SolutionContainerVisuals.SolutionName, "drainBuffer");
                foreach (var fraction in new[] { 0f, 1f, 0f })
                {
                    appearance.SetData(uid, SolutionContainerVisuals.Color, Color.Blue);
                    appearance.SetData(uid, SolutionContainerVisuals.FillFraction, fraction);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(scene.TryWashbasin(catalog, uid, sprite, match.Model, out var parts, out _), Is.True);
                    if (fraction == 0f)
                        Assert.That(parts, Is.SameAs(match.Model.Parts));
                    else
                    {
                        Assert.That(parts.Count, Is.EqualTo(match.Model.Parts.Count + liquid.Parts.Count));
                        Assert.That(parts[^1].Color, Is.EqualTo(liquid.Parts[^1].Color * Color.Blue));
                    }
                }
                Client.System<SpriteSystem>().LayerSetColor((uid, sprite), 0, Color.Red);
                Assert.That(scene.TryWashbasin(catalog, uid, sprite, match.Model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

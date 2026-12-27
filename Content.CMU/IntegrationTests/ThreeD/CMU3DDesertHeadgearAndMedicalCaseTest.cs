using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DDesertHeadgearAndMedicalCaseTest : GameTest
{
    [TestCase("AU14DesertBoonieHat", "icon")]
    [TestCase("AU14DesertFlapCap", "icon")]
    [TestCase("AU14DesertPatrolCap", "icon")]
    [TestCase("RMCSecureCaseMedicalSmall", "base")]
    public async Task DroppedFixtureFollowsStockLayer(string prototype, string state)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var model = catalog.WithDirection(catalog.Resolve(prototype), 0)!.Value.Model;
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var scene = Client.System<CMU3DLiveSceneSystem>();
                Assert.That(model.ReferencePrototype, Is.EqualTo(prototype));
                Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out var key), Is.True);
                Assert.That(key, Is.EqualTo($"{state}:0"));
                Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames[0].Parts));
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

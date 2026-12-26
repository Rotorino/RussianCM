using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Client.Storage.Visualizers;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DSealedCasesTest : GameTest
{
    [TestCase("RMCCrateBlackmarketConfiscatedEquipment")]
    [TestCase("RMCCrateBlackmarketConfiscatedWeaponry")]
    [TestCase("RMCCrateBlackmarketFireArmsHidden")]
    public async Task IntactCaseRequiresOriginalLayers(string prototype)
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
                var sprites = Client.System<SpriteSystem>();
                if (match.Model.ID == "CMU3DMapSealedCaseDense")
                {
                    Assert.That(scene.TryWoodenCabinet(uid, sprite, match.Model, out _, out _), Is.True);
                    sprites.LayerSetVisible((uid, sprite), StorageVisualLayers.Door, false);
                    Assert.That(scene.TryWoodenCabinet(uid, sprite, match.Model, out _, out _), Is.False);
                    return;
                }
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.True);
                sprites.LayerSetColor((uid, sprite), 0, Color.Red);
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

}

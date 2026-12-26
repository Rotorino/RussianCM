using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Storage.Components;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DOfficePaperTest : GameTest
{
    [TestCase("BoxFolderGreen")]
    [TestCase("BoxFolderBlueThreePapers")]
    public async Task FolderFollowsDocumentLayer(string prototype)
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
                const string overlay = "folder-overlay-paper";
                appearance.SetData(uid, StorageMapVisuals.InitLayers, new ShowLayerData(new[] { overlay }));
                foreach (var filled in new[] { false, true, false })
                {
                    var data = filled ? new ShowLayerData(new[] { overlay }) : new ShowLayerData();
                    appearance.SetData(uid, StorageMapVisuals.LayerChanged, data);
                    appearance.OnChangeData(uid, sprite);
                    var state = filled ? overlay : "folder-colormap";
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(match.Model.SpriteStates[state].Frames[0].Parts));
                }

                Client.System<SpriteSystem>().LayerSetVisible((uid, sprite), 1, false);
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

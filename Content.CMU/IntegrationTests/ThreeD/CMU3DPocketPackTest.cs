using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Stacks;
using Content.Shared.Storage;
using Content.Shared.Storage.Components;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPocketPackTest : GameTest
{
    [TestCase("RMCCigarettePackLuckySloths", 14, "closed", "cig14")]
    [TestCase("RMCTarbackCase", 2, "closed", "cig2")]
    [TestCase("CMBrownMatchBook", 3, "mpacket", "mpacket3")]
    [TestCase("RMCMatchboxFull", 3, "matchbox", "matchbox-3")]
    [TestCase("RMCTarbackTube", 1, "tarbacktube", "tarbacktube_empty")]
    [TestCase("RMCTarbackTube", 0, "tarbacktube_empty", "tarbacktube_empty")]
    public async Task PocketStorageFollowsVisibleContents(string prototype, int count, string closed, string opened)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var sprites = Client.System<SpriteSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var model = catalog.Resolve(prototype)!.Value.Model;
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var open in new[] { false, true, false })
                {
                    appearance.SetData(uid, SharedBagOpenVisuals.BagState, open ? SharedBagState.Open : SharedBagState.Closed);
                    appearance.SetData(uid, StorageVisuals.Open, open);
                    appearance.SetData(uid, StorageVisuals.StorageUsed, count);
                    appearance.SetData(uid, StackVisuals.Hide, !open);
                    appearance.SetData(uid, StackVisuals.Actual, count);
                    appearance.SetData(uid, StorageFillVisuals.FillLevel, count);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out var key), Is.True);
                    Assert.That(parts, Is.Not.Empty);
                    Assert.That(key, Is.EqualTo((open ? opened : closed) + ":0"));
                    if (open && opened == "cig14")
                    {
                        sprites.LayerSetVisible((uid, sprite), 2, false);
                        Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
                        sprites.LayerSetVisible((uid, sprite), 2, true);
                    }
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

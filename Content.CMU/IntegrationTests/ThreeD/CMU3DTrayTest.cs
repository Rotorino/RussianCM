using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Storage;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DTrayTest : GameTest
{
    [Test]
    public async Task TrayTracksUsedSpaceAndLid()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn("RMCSurgicalTrayEmpty", MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var appearance = Client.System<AppearanceSystem>();
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapEmptySurgicalTray");
                foreach (var (used, opened, state) in new[]
                         {
                             (0, false, "base"), (1, false, "empty"), (1, true, "cover"), (0, true, "base")
                         })
                {
                    appearance.SetData(uid, StorageVisuals.StorageUsed, used);
                    appearance.SetData(uid, StorageVisuals.Open, opened);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(scene.TryTrayParts(uid, sprite, model, out _, out var key), Is.True);
                    Assert.That(key, Is.EqualTo($"surgical_tray_{state}:0"));
                }
                var sprites = Client.System<SpriteSystem>();
                sprites.LayerSetVisible((uid, sprite), 1, true);
                sprites.LayerSetVisible((uid, sprite), 2, true);
                Assert.That(scene.TryTrayParts(uid, sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

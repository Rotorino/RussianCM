using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Storage;
using Content.Shared.Tools.Components;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DWallFireLockerTest : GameTest
{
    [Test]
    public async Task WallLockerFollowsDoorAndWeldAppearance()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray(), _ => null);
            var match = catalog.Resolve("ClosetWallFire")!.Value;
            Assert.That(match.Exact, Is.True);
            var model = match.Model;
            Assert.That(model.ID, Is.EqualTo("CMU3DMapWallFireLocker"));
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var uid = CEntMan.Spawn("ClosetWallFire", MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var state in new[] {"fire_door", "fire_open", "fire_door", "welded", "fire_door"})
                {
                    appearance.SetData(uid, StorageVisuals.Open, state == "fire_open");
                    appearance.SetData(uid, WeldableVisuals.IsWelded, state == "welded");
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, state);
                    Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames.Single().Parts));
                }

                appearance.SetData(uid, StorageVisuals.Open, true);
                appearance.SetData(uid, WeldableVisuals.IsWelded, true);
                appearance.OnChangeData(uid, sprite);
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

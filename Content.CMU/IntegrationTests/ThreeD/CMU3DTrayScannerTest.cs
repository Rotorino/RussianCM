using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.SubFloor;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DTrayScannerTest : GameTest
{
    [TestCase("trayScanner", 2)]
    [TestCase("CMTRayScanner", 4)]
    public async Task DroppedScannerFollowsDisplay(string prototype, int activeFrames)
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
                var sprites = Client.System<SpriteSystem>();
                foreach (var enabled in new[] { true, false, true })
                {
                    appearance.SetData(uid, TrayScannerVisual.Visual, enabled ? TrayScannerVisual.On : TrayScannerVisual.Off);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(sprites.LayerMapTryGet((uid, sprite), "base", out var index, false), Is.True);
                    Assert.That(index, Is.EqualTo(0));
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out var parts, out _), Is.True);
                    var frames = match.Model.SpriteStates[enabled ? "tray-on" : "tray-off"].Frames;
                    Assert.That(frames.Count, Is.EqualTo(enabled ? activeFrames : 1));
                    Assert.That(frames.Any(f => ReferenceEquals(parts, f.Parts)), Is.True);
                }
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

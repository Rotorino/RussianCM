using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHandScannerTest : GameTest
{
    [TestCase("CMHealthAnalyzer", "CMU3DMapHF2HandScanner", "health", 1)]
    [TestCase("RMCIntelRetrieveHealthAnalyzer", "CMU3DMapHF2HandScanner", "health", 1)]
    [TestCase("ForensicScanner", "CMU3DMapForensicHandScanner", "icon", 3)]
    public async Task DroppedScannerFollowsItsWorldDisplay(string prototype, string modelId, string state, int frames)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var match = catalog.Resolve(prototype)!.Value;
                Assert.That(match.Exact, Is.True);
                Assert.That(match.Model.ID, Is.EqualTo(modelId));
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var pose = match.Model.SpriteStates[state];
                Assert.That(pose.Frames.Count, Is.EqualTo(frames));
                var time = 0f;
                for (var frame = 0; frame < frames; frame++)
                {
                    if (frames > 1)
                        sprites.LayerSetAnimationTime((uid, sprite), 0, time + .001f);
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(pose.Frames[frame].Parts));
                    time += pose.Delays[frame];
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

using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DMobileCraneTest : GameTest
{
    [Test]
    public async Task MobileCraneMatchesFourStockViews()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray();
            var catalog = new CMU3DSceneCatalog(models, _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var owners = models.Where(m => m.ID.StartsWith("CMU3DMapMobileCrane", StringComparison.Ordinal)).SelectMany(m => m.SourcePrototypes).ToArray();
            Assert.That(owners, Is.EqualTo(new[] { "AU14PropVehicleDamagedCrane" }));
            foreach (var source in owners)
            {
                var uid = CEntMan.Spawn(source, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var layer = sprite.AllLayers.Single(l => l.Visible);
                    foreach (var turn in new[] { 0, 1, 2, 3 })
                    {
                        var yaw = turn * MathF.PI / 2;
                        var match = catalog.WithDirection(catalog.Resolve(source), yaw);
                        Assert.That(match?.Exact, Is.True, source);
                        var pose = match!.Value.Model;
                        Assert.That(pose.SourceSpriteOffset, Is.EqualTo(sprite.Offset), source);
                        Assert.That(pose.ReferenceState, Is.EqualTo(layer.RsiState.Name), source);
                        Assert.That(scene.TrySpriteParts(sprite, pose, out var parts, out _), Is.True, source);
                        Assert.That(parts, Is.SameAs(pose.SpriteStates[pose.ReferenceState!].Frames.Single().Parts));
                        var direction = pose.SourceDirections == 4 ? new[] { 0, 2, 1, 3 }[turn] : 0;
                        Assert.That(pose.ReferenceDirection ?? 0, Is.EqualTo(direction), source);
                    }
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }
}

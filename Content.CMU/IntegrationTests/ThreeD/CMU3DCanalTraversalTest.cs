using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DCanalTraversalTest : GameTest
{
    [Test]
    public async Task OverheadTraysAndDescendingLaddersUseTheirSourceFrames()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            foreach (var (id, expected, halfWidth) in new[]
            {
                ("CMUDeployableZLevelLadderThroughDown", "CMU3DArchCMUDeployableZLevelLadderThroughDown", 7),
                ("RMCOverheadLatticeHorizontal5D", "CMU3DOverheadLatticeHorizontal5D", 0),
                ("RMCOverheadLatticeHorizontal6D", "CMU3DOverheadLatticeHorizontal6D", 0),
                ("RMCOverheadLatticeVertical1B", "CMU3DOverheadLatticeVertical1B", 0),
                ("RMCOverheadLatticeVertical1C", "CMU3DOverheadLatticeVertical1C", 0),
                ("RMCOverheadLatticeVertical2B", "CMU3DOverheadLatticeVertical2B", 0),
                ("RMCOverheadLatticeVertical2C", "CMU3DOverheadLatticeVertical2C", 0),
                ("RMCOverheadLatticeVertical3B", "CMU3DOverheadLatticeVertical3B", 0),
                ("RMCOverheadLatticeVertical3C", "CMU3DOverheadLatticeVertical3C", 0),
                ("RUMCPitLadderDown", "CMU3DMapPitLadderDown", 9),
            })
            {
                var match = catalog.Resolve(id)!.Value;
                Assert.That(match.Exact, Is.True, id);
                var model = match.Model;
                Assert.That(model.ID, Is.EqualTo(expected), id);
                var uid = CEntMan.Spawn(id, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, id);
                    Assert.That(parts, Is.EqualTo(model.SpriteStates[model.ReferenceState!].Frames[0].Parts), id);
                    if (halfWidth == 0)
                    {
                        Assert.That(model.FloorOpening, Is.Null, id);
                        continue;
                    }

                    Assert.That(model.FloorOpening, Is.Not.Null, id);
                    Assert.That(model.FloorOpening!.Min, Is.EqualTo(new Vector2(-halfWidth, -14) / 32), id);
                    Assert.That(model.FloorOpening.Max, Is.EqualTo(new Vector2(halfWidth, -1) / 32), id);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }
}

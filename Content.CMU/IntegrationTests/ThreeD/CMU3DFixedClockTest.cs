using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DFixedClockTest : GameTest
{
    [Test]
    public async Task OriginalWallClockFacesMatchTheCatalog()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray();
            var catalog = new CMU3DSceneCatalog(models, _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var clocks = models.Where(m => m.ID is "CMU3DMapRMCWoodClock" or "CMU3DMapRMCGoldClock").ToArray();
            Assert.That(clocks, Has.Length.EqualTo(2));
            Assert.That(clocks.SelectMany(m => m.SourcePrototypes).Distinct().Count(), Is.EqualTo(2));
            foreach (var model in clocks)
            foreach (var owner in model.SourcePrototypes)
            {
                var match = catalog.Resolve(owner)!.Value;
                Assert.That(match.Exact, Is.True, owner);
                Assert.That(match.Model.ID, Is.EqualTo(model.ID), owner);
                var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var state = sprite.AllLayers.Single(layer => layer.Visible).RsiState.Name!;
                    Assert.That(state, Is.EqualTo(model.ReferenceState), owner);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, owner);
                    Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames.Single().Parts));
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }
}

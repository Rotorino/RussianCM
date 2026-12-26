using Content.Shared.Foldable;
using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DFieldBedTest : GameTest
{
    [Test]
    public async Task BedsFollowVisibleFoldLayers()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var appearance = Client.System<AppearanceSystem>();
            var sprites = Client.System<SpriteSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(m => CMU3DLiveSceneSystem.IsFieldBed(m.ID)).ToArray();

            Assert.That(models, Has.Length.EqualTo(20));
            foreach (var owner in models.Select(m => m.ReferencePrototype!).Distinct())
            {
                var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var match = catalog.Resolve(owner);
                    foreach (var folded in new[] { true, false, true })
                    {
                        appearance.SetData(uid, FoldableSystem.FoldedVisuals.State, folded);
                        appearance.OnChangeData(uid, sprite);
                        var pose = catalog.WithFoldState(match, folded)!.Value.Model;
                        Assert.That(pose.Folded, Is.EqualTo(folded), owner);
                        Assert.That(scene.MatchesFieldBed(sprite, pose), Is.True, owner);
                    }
                    if (owner is "CMPortableSurgicalBedSpawnFolded" or "RMCMedevacStretcherFolded")
                    {
                        appearance.SetData(uid, FoldableSystem.FoldedVisuals.State, false);
                        appearance.SetData(uid, Content.Shared.Buckle.Components.StrapVisuals.State, true);
                        appearance.OnChangeData(uid, sprite);
                        var open = catalog.WithFoldState(match, false)!.Value.Model;
                        Assert.That(scene.MatchesFieldBed(sprite, open), Is.False, owner);
                        appearance.SetData(uid, Content.Shared.Buckle.Components.StrapVisuals.State, false);
                        appearance.SetData(uid, FoldableSystem.FoldedVisuals.State, true);
                        appearance.OnChangeData(uid, sprite);
                        Assert.That(scene.MatchesFieldBed(sprite, catalog.WithFoldState(match, true)!.Value.Model),
                            Is.True, owner);
                    }
                    sprites.SetColor((uid, sprite), Color.Red);
                    Assert.That(scene.MatchesFieldBed(sprite, catalog.WithFoldState(match, true)!.Value.Model),
                        Is.False, owner);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }
}

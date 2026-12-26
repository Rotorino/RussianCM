using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Foldable;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DFoldedIVTest : GameTest
{
    [Test]
    public async Task EmptyStandsStackUntilUnfolded()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var maps = Client.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                const string proto = "AU14IVFoldableFolded";
                var match = catalog.Resolve(proto)!.Value;
                Assert.That(match.Exact, Is.True);
                var point = new Vector2(.5f,.5f);
                var offsets = new Dictionary<EntityUid,Vector3>();
                scene.BeginSheetContacts();
                for (var i = 0; i < 2; i++)
                {
                    var uid = CEntMan.SpawnAttachedTo(proto, new EntityCoordinates(grid.Owner,point));
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var fold = CEntMan.GetComponent<FoldableComponent>(uid);
                    Assert.That(fold.IsFolded, Is.True);
                    var model = catalog.WithFoldState(match,fold.IsFolded)!.Value.Model;
                    Client.System<AppearanceSystem>().OnChangeData(uid,sprite);
                    Assert.That(scene.MatchesPackedStand(sprite,model), Is.True);
                    var sprites = Client.System<SpriteSystem>();
                    sprites.LayerSetVisible((uid,sprite),2,true);
                    sprites.LayerSetRsiState((uid,sprite),2,"reagent10");
                    Assert.That(scene.MatchesPackedStand(sprite,model), Is.False);
                    sprites.LayerSetRsiState((uid,sprite),2,"reagent0");
                    Assert.That(scene.MatchesPackedStand(sprite,model), Is.True);
                    scene.CollectSheetContact(uid,sprite,model,point,0,model.Parts);
                    offsets.Add(uid,new(0,0,.862f));
                }
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets.Values, Has.Some.Matches<Vector3>(v => System.Math.Abs(v.Z-.977f)<.00001f));
                Assert.That(catalog.WithFoldState(match,false), Is.Null);
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

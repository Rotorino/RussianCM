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
public sealed class CMU3DCorporateCapTest : GameTest
{
    [TestCase(false, "icon")]
    [TestCase(true, "icon_flipped")]
    public async Task HollowCapsNestAtTheirSavedPivot(bool folded, string state)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            const string proto = "RMCHeadCapWestonYamadaDark";
            var maps = Client.System<SharedMapSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.BeginSheetContacts();
                for (var i = 0; i < 2; i++)
                {
                    var position = new Vector2(.5f, .5f);
                    var uid = CEntMan.SpawnAttachedTo(proto, new EntityCoordinates(grid.Owner, position));
                    var fold = CEntMan.GetComponent<FoldableComponent>(uid);
                    if (folded)
                        Client.System<FoldableSystem>().SetFolded(uid, fold, true);
                    var model = catalog.WithFoldState(catalog.Resolve(proto), fold.IsFolded)!.Value.Model;
                    Assert.That(model.ReferenceState, Is.EqualTo(state));
                    scene.CollectSheetContact(uid, CEntMan.GetComponent<SpriteComponent>(uid), model, position, 0, model.Parts);
                    offsets[uid] = Vector3.Zero;
                }
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets.Values, Does.Contain(Vector3.Zero));
                Assert.That(offsets.Values, Has.Some.Matches<Vector3>(p =>
                    p.X == 0 && p.Y == 0 && System.Math.Abs(p.Z - .081f) < .00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

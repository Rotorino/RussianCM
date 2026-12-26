using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DTornScarfTest : GameTest
{
    [Test]
    public async Task FoldedScarvesUseSeparateSupports()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var maps = Client.System<SharedMapSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.BeginSheetContacts();
                EntityUid Place(string proto, Vector2 position, float yaw = 0)
                {
                    var uid = CEntMan.SpawnAttachedTo(proto, new EntityCoordinates(grid.Owner, position));
                    var model = catalog.Resolve(proto)!.Value.Model;
                    scene.CollectSheetContact(uid, CEntMan.GetComponent<SpriteComponent>(uid), model, position, yaw, model.Parts);
                    offsets[uid] = Vector3.Zero;
                    return uid;
                }

                var rack = new Vector2(2.5f, 2.5f);
                Place("CMRack", rack);
                var first = Place("RMCMaskTornScarfDesert", rack);
                var second = Place("RMCMaskTornScarfDesert", rack);
                offsets[first] = offsets[second] = new Vector3(0, 0, .95f);
                Place("CMTableWoodenPoor", new(5.5f, 2.5f));
                Place("CandleInfinite", new(5.5f, 2.5f));
                Place("CMWallWood", new(6.5f, 2.5f));
                var table = Place("RMCMaskTornScarfDesert", new(5.87766f, 2.6275f));
                offsets[table] = new Vector3(0, 0, .862f);
                scene.PlaceSheetPiles(offsets);
                Assert.That(Vector3.Distance(offsets[first], new(0, .07075f, .95f)), Is.LessThan(.0001f));
                Assert.That(Vector3.Distance(offsets[second], new(0, .07075f, .999f)), Is.LessThan(.0001f));
                Assert.That(Vector3.Distance(offsets[table], new(-.16091f, .2665f, .867f)), Is.LessThan(.0001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DBananaPeelTest : GameTest
{
    [Test]
    public async Task PeelRestsBetweenBagAndDuck()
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

                var duck = Place("CMBeltInflatable", new(5.5f, 2.5f));
                Place("RMCPropTrashFull", new(5.504122f, 2.70627f));
                var peel = Place("TrashBananaPeel", new(5.649956f, 2.685425f));
                Place("RMCBookcase", new(8.5f, 2.5f));
                var shelf = Place("TrashBananaPeel", new(8.546574f, 2.29933f));
                scene.PlaceSheetPiles(offsets);
                Assert.That(Vector3.Distance(offsets[duck], new(.004122f, .20627f, .734f)), Is.LessThan(.0001f));
                Assert.That(Vector3.Distance(offsets[peel], new(-.145834f, .020845f, .692f)), Is.LessThan(.0001f));
                Assert.That(Vector3.Distance(offsets[shelf], new(0, .07567f, 1.462f)), Is.LessThan(.0001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

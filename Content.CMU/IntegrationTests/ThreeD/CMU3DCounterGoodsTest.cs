using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DCounterGoodsTest : GameTest
{
    [Test]
    public async Task CornerBottlesStayOnTheDeck()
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

                var upright = Place("BrokenBottle", new(85.89778f, 101.45187f));
                var rotated = Place("BrokenBottle", new(85.677635f, 101.066605f), -System.MathF.PI / 2);
                Place("CMWallWood", new(85.5f, 100.5f));
                Place("CMWallWood", new(86.5f, 101.5f));
                Place("CMWallWood", new(86.5f, 100.5f));
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[upright], Is.EqualTo(new Vector3(-1, 1, 0) / 32));
                Assert.That(offsets[rotated], Is.EqualTo(new Vector3(-5, 2, 0) / 32));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

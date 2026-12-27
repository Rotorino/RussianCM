using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DInflatableDuckTest : GameTest
{
    [Test]
    public async Task DuckFollowsSurfaceAndNearbyEdges()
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
                // Kutjevo stores the duck, water and platform on the same tiled grid.
                var tile = new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                for (var x = 2; x <= 9; x++)
                    maps.SetTile(grid, new Vector2i(x, 2), tile);
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.BeginSheetContacts();
                EntityUid Place(string proto, Vector2 position, float yaw = 0)
                {
                    var uid = CEntMan.SpawnAttachedTo(proto, new EntityCoordinates(grid.Owner, position));
                    Assert.That(CEntMan.GetComponent<TransformComponent>(uid).ParentUid, Is.EqualTo(grid.Owner), proto);
                    var model = catalog.Resolve(proto)!.Value.Model;
                    scene.CollectSheetContact(uid, CEntMan.GetComponent<SpriteComponent>(uid), model, position, yaw, model.Parts);
                    offsets[uid] = Vector3.Zero;
                    return uid;
                }

                var wet = Place("CMBeltInflatable", new(2.5f, 2.5f));
                Place("RMCEntityDesertWaterDeep", new(2.5f, 2.5f));
                Place("RMCPlatformKutjevo", new(2.5f, 2.5f));
                var dry = Place("CMBeltInflatable", new(5.5f, 2.5f));
                Place("RMCPropTrashFull", new(5.504122f, 2.70627f));
                var rack = Place("CMBeltInflatable", new(8.525532f, 2.65973f));
                offsets[rack] = new Vector3(0, 0, .95f);
                Place("RMCWallHybrisaReinforced", new(9.5f, 2.5f));
                scene.PlaceSheetPiles(offsets);
                Assert.That(Vector3.Distance(offsets[wet], new(0, .0645f, .012f)), Is.LessThan(.0001f));
                Assert.That(Vector3.Distance(offsets[dry], new(.004122f, .20627f, .692f)), Is.LessThan(.0001f));
                Assert.That(Vector3.Distance(offsets[rack], new(-.035282f, 0, .95f)), Is.LessThan(.0001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

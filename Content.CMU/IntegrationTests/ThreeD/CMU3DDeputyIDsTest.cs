using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DDeputyIDsTest : GameTest
{
    [Test]
    public async Task BadgeClearsTheWallAndSupportsItsNeighbor()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var maps = Client.System<SharedMapSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                maps.SetTile(grid, Vector2i.Zero, new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.BeginSheetContacts();

                var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
                maps.SetTile(grid, new Vector2i(0, 1), new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
                const string officer = "RMCIDCardCMBRiotOfficer";
                var desk = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                var north = new EntityCoordinates(grid.Owner, new Vector2(.5f, 1.5f));
                EntityUid Add(string prototype, EntityCoordinates coords)
                {
                    var uid = CEntMan.SpawnAttachedTo(prototype, coords);
                    var model = catalog.Resolve(prototype)!.Value.Model;
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var parts = model.Parts;
                    if (prototype == officer)
                    {
                        Assert.That(scene.TrySpriteParts(sprite, model, out var pose, out _), Is.True);
                        scene.CollectSheetContact(uid, sprite, model, coords.Position, 0, pose);
                        offsets[uid] = new Vector3(0, 0, .862f);
                    }
                    else
                        scene.CollectSheetContact(uid, sprite, model, coords.Position, 0, parts);
                    return uid;
                }

                Add("CMTableReinforcedBlack", desk);
                Add("RMCWallPrisonReinforced", north);
                var upper = Add(officer, new EntityCoordinates(grid.Owner, new Vector2(.42f, .861145f)));
                var lower = Add(officer, new EntityCoordinates(grid.Owner, new Vector2(.45f, .61f)));
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[upper].Y, Is.EqualTo(-.249145f).Within(.00001f));
                Assert.That(offsets[upper].Z, Is.EqualTo(.862f).Within(.00001f));
                Assert.That(offsets[lower].Z, Is.EqualTo(.888f).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

}

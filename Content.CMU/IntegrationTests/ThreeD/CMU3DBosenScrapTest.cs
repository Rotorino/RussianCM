using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DBosenScrapTest : GameTest
{
    [Test]
    public async Task CoincidentPlatesSettleWhenOneIsRemoved()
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
                const string owner = "CMUBosenmoriExactf09fa2fa3b1465b2";
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                var model = catalog.Resolve(owner)!.Value.Model;
                Assert.That(model.ID, Is.EqualTo("CMU3DMapBosenScrap"));
                var plates = Enumerable.Range(0, 6)
                    .Select(_ => CEntMan.SpawnAttachedTo(owner, pivot)).OrderBy(uid => uid).ToList();

                void CheckPile()
                {
                    offsets.Clear();
                    scene.BeginSheetContacts();
                    foreach (var uid in plates.AsEnumerable().Reverse())
                    {
                        var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                        Assert.That(sprite.Offset, Is.EqualTo(Vector2.Zero));
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                        scene.CollectSheetContact(uid, sprite, model, pivot.Position, 0, parts);
                        offsets[uid] = new Vector3(0, 0, .632f);
                    }
                    scene.PlaceSheetPiles(offsets);
                    for (var i = 0; i < plates.Count; i++)
                    {
                        var actual = offsets[plates[i]];
                        Assert.That(actual.X, Is.Zero);
                        Assert.That(actual.Y, Is.Zero);
                        Assert.That(actual.Z, Is.EqualTo(.632f + .034f * i).Within(.00001f));
                    }
                }

                CheckPile();
                CEntMan.DeleteEntity(plates[2]);
                plates.RemoveAt(2);
                CheckPile();
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

}

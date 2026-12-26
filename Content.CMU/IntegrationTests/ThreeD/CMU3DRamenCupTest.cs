using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DRamenCupTest : GameTest
{
    [TestCase("DrinkRamen")]
    [TestCase("DrinkHellRamen")]
    [TestCase("FoodPacketCupRamenTrash")]
    public async Task MetroCupsUseTheirDroppedLayerAndFootprint(string upperPrototype)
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
                EntityUid Place(string proto, Vector2 position)
                {
                    var uid = CEntMan.SpawnAttachedTo(proto, new EntityCoordinates(grid.Owner, position));
                    var model = catalog.Resolve(proto)!.Value.Model;
                    Assert.That(model.ID, Is.EqualTo("CMU3DMapRamenCup"));
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out var state), Is.True);
                    Assert.That(state, Does.StartWith("ramen:0"));
                    scene.CollectSheetContact(uid, sprite, model, position, 0, parts);
                    offsets[uid] = Vector3.Zero;
                    return uid;
                }

                // Saved Metro 8060 and 8061. Keep both off-center pivots.
                var lower = Place("DrinkRamen", new(-156.46004f, -103.18251f));
                var upper = Place(upperPrototype, new(-156.36218f, -103.204254f));
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[lower], Is.EqualTo(Vector3.Zero));
                Assert.That(offsets[upper].Z, Is.EqualTo(.377f).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

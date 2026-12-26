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
public sealed class CMU3DGamingDiceTest : GameTest
{
    [Test]
    public async Task FlightDiceRestOnFeltAndEachOther()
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

                EntityUid Register(string prototype, string modelId, float x, float y)
                {
                    var pivot = new EntityCoordinates(grid.Owner, new Vector2(x, y));
                    var uid = CEntMan.SpawnAttachedTo(prototype, pivot);
                    var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                    scene.CollectSheetContact(uid, CEntMan.GetComponent<SpriteComponent>(uid), model,
                        pivot.Position, 0, model.Parts);
                    offsets[uid] = Vector3.Zero;
                    return uid;
                }

                Register("CMTableWoodenGambling", "CMU3DInheritedStructureCMTableWoodenGamblingCloud", .5f, .5f);
                var center = Register("d6Dice", "CMU3DMapd6Dice", .5f, .5f);
                var edge = Register("d6Dice", "CMU3DMapd6Dice", .75f, .25f);
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[center].Z, Is.EqualTo(.869f).Within(.00001f));
                Assert.That(offsets[edge].Z, Is.EqualTo(1.089f).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task SelectedFaceTracksTheClientLayer()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var sprites = Client.System<SpriteSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            foreach (var n in new[] { 4, 6, 8, 10, 12, 20, 0 })
            {
                var owner = n == 0 ? "DiceBag" : $"d{n}Dice";
                var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var model = catalog.Resolve(owner)!.Value.Model;
                    Assert.That(model.SpriteStates.Count, Is.EqualTo(Math.Max(n, 1)));
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.True, owner);
                    foreach (var state in model.SpriteStates.Keys)
                    {
                        sprites.LayerSetRsiState((uid, sprite), 0, state);
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, state);
                        Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames.Single().Parts));
                    }
                    sprites.LayerSetColor((uid, sprite), 0, Color.Red);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }
}

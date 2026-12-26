using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DStrappedSupplyCaseTest : GameTest
{
    [TestCase(false, "RMCCrateGeneratorPACMAN")]
    [TestCase(true, "RMCCrateGeneratorPACMAN")]
    [TestCase(true, "RMCSecureCaseStrapped")]
    public async Task OverlappingGeneratorCasesRetainTheirSavedPivots(bool offsetPair, string prototype)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var maps = Client.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                // Both Solaris Ridge pivots share grid 1. The northern pivot lies in the next tile.
                var plating = new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                maps.SetTile(grid, Vector2i.Zero, plating);
                maps.SetTile(grid, new Vector2i(0, 1), plating);
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DStrappedCargoCase");
                var offsets = new Dictionary<EntityUid, Vector3>();
                var cases = new EntityUid[offsetPair ? 2 : 3];
                scene.BeginSheetContacts();
                for (var i = 0; i < cases.Length; i++)
                {
                    // Solaris Ridge 28385 and 28392. The southern print wins by Y.
                    var position = offsetPair && i == 0 ? pivot.Offset(new Vector2(-.137703f, .59363f)) : pivot;
                    var uid = cases[i] = CEntMan.SpawnAttachedTo(prototype, position);
                    var transform = CEntMan.GetComponent<TransformComponent>(uid);
                    Assert.That(transform.ParentUid, Is.EqualTo(grid.Owner));
                    Assert.That(transform.LocalPosition, Is.EqualTo(position.Position));
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                    scene.CollectSheetContact(uid, sprite, model, position.Position, 0, parts);
                    offsets[uid] = Vector3.Zero;
                }
                scene.PlaceSheetPiles(offsets);
                for (var i = 0; i < cases.Length; i++)
                {
                    var offset = offsets[cases[i]];
                    Assert.That(offset.X, Is.Zero);
                    Assert.That(offset.Y, Is.Zero);
                    Assert.That(offset.Z, Is.EqualTo(i * (offsetPair ? .826f : .832f)).Within(.00001f));
                }
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase("RMCSecureCaseStrapped")]
    [TestCase("RMCCrateGeneratorPACMAN")]
    [TestCase("RMCCratePowerLoaderYellow")]
    [TestCase("CMUSecureCaseStrappedHESCO")]
    public async Task SupplyCaseUsesItsActualBandLayer(string prototype)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var model = catalog.Resolve(prototype)!.Value.Model;
                Assert.That(model.ID, Is.EqualTo("CMU3DStrappedCargoCase"));
                var sprites = Client.System<SpriteSystem>();
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                Assert.That(parts, Is.SameAs(model.SpriteStates["base"].Frames[0].Parts));
                sprites.LayerSetRsiState((uid, sprite), 0, "base_unstrapped");
                Assert.That(scene.TrySpriteParts(sprite, model, out parts, out _), Is.True);
                Assert.That(parts, Is.SameAs(model.SpriteStates["base_unstrapped"].Frames[0].Parts));
                sprites.LayerSetColor((uid, sprite), 0, Color.Red);
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

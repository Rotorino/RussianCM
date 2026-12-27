using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DMiniCrateContactTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task ChancesCrateClearsBothCatwalksAtSavedAndSettledPositions()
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
                var tile = new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                for (var x = 0; x < 2; x++)
                for (var y = 0; y < 3; y++)
                    maps.SetTile(grid, new Vector2i(x, y), tile);

                var deck = CProtoMan.Index<CMU3DModelPrototype>("CMU3DPrisonCatwalk");
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapRMCCrateMini");
                var left = new Vector2(.5f, .5f);
                var right = new Vector2(1.5f, .5f);
                var a = CEntMan.SpawnAttachedTo("CMCatwalkPrison", new EntityCoordinates(grid.Owner, left));
                var b = CEntMan.SpawnAttachedTo("CMCatwalkPrison", new EntityCoordinates(grid.Owner, right));
                // Translate the saved neighborhood by (-30, 2) onto this grid.
                foreach (var (y, lift) in new[] { (1.3f, .035f), (1.0768261f, .035f), (2f, 0f) })
                {
                    var position = new Vector2(.8f, y);
                    var crate = CEntMan.SpawnAttachedTo("RMCCrateMini", new EntityCoordinates(grid.Owner, position));
                    scene.BeginSheetContacts();
                    scene.CollectSheetContact(a, CEntMan.GetComponent<SpriteComponent>(a), deck, left, 0, deck.Parts);
                    scene.CollectSheetContact(b, CEntMan.GetComponent<SpriteComponent>(b), deck, right, 0, deck.Parts);
                    scene.CollectSheetContact(crate, CEntMan.GetComponent<SpriteComponent>(crate), model, position, 0, model.Parts);
                    var offsets = new Dictionary<EntityUid, Vector3>();
                    scene.PlaceSheetPiles(offsets);
                    var offset = offsets.GetValueOrDefault(crate);
                    Assert.That(offset.X, Is.Zero);
                    Assert.That(offset.Y, Is.EqualTo(-lift).Within(.00001f));
                    Assert.That(offset.Z, Is.EqualTo(lift).Within(.00001f));
                    Assert.That(CEntMan.GetComponent<TransformComponent>(crate).LocalPosition, Is.EqualTo(position));
                    CEntMan.DeleteEntity(crate);
                }
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

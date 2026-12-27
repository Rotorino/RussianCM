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
public sealed class CMU3DHunterLoosePropsTest : GameTest
{
    [TestCase(-1, .862f)]
    [TestCase(0, .892125f)]
    public async Task RollingPinUsesActualTrayFootprint(int trayOffset, float height)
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
                EntityUid Register(string suffix, int x = 0)
                {
                    var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f + x, .5f));
                    var owner = "CMUHunterShipPlaced" + suffix;
                    var uid = CEntMan.SpawnAttachedTo(owner, pivot);
                    var model = catalog.Resolve(owner)!.Value.Model;
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, suffix);
                    scene.CollectSheetContact(uid, sprite, model, pivot.Position + model.GroundOffset, 0, parts);
                    offsets[uid] = new Vector3(0, 0, .862f);
                    return uid;
                }

                var pin = Register("RollingPinRollingPinSouthOffsetNeg5x1");
                var tray = Register("FoodPlateTraySouthOffset6x6", trayOffset);
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[tray].Z, Is.EqualTo(.862f).Within(.00001f));
                Assert.That(offsets[pin].Z, Is.EqualTo(height).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task LoosePropsKeepSourceColorAndOffsets()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var sprites = Client.System<SpriteSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(m => m.ID.StartsWith("CMU3DMapGalley", StringComparison.Ordinal)).ToArray();
            Assert.That(models, Has.Length.EqualTo(30));
            Assert.That(models.Count(m => m.ID.StartsWith("CMU3DMapGalleyServing", StringComparison.Ordinal)), Is.EqualTo(28));
            foreach (var model in models)
            {
                var owner = model.ReferencePrototype!;
                var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(catalog.Resolve(owner)!.Value.Model, Is.SameAs(model));
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, owner);
                    Assert.That(parts, Is.SameAs(model.SpriteStates[model.ReferenceState!].Frames.Single().Parts));
                    Assert.That(Vector2.Distance(model.GroundOffset, sprite.Offset), Is.LessThan(.00009f));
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

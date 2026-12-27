using System.Collections.Generic;
using System.Numerics;
using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DDroppedUniformTest : GameTest
{
    [Test]
    public async Task ClothRemainsUnderTheShowcase()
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
                const string shirt = "CMJumpsuitTShirtRed";
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                EntityUid Add(string prototype)
                {
                    var uid = CEntMan.SpawnAttachedTo(prototype, pivot);
                    var model = catalog.Resolve(prototype)!.Value.Model;
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    scene.CollectSheetContact(uid, sprite, model, pivot.Position, 0, model.Parts);
                    return uid;
                }

                var robot = Add("ShowcaseRobot");
                var cloth = Add(shirt);
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[cloth].Z, Is.Zero);
                Assert.That(offsets[robot].Z, Is.InRange(.066f, .0671f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task OriginalLayersRequiredForDroppedUniforms()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray();
            var catalog = new CMU3DSceneCatalog(models, _ => null);
            var sprites = Client.System<SpriteSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var uniforms = models.Where(m => m.ReferencePrototype != null &&
                m.ID == "CMU3DMapFoldedUniform" + m.ReferencePrototype).ToArray();
            Assert.That(uniforms, Has.Length.EqualTo(33));
            foreach (var model in uniforms)
            {
                var owner = model.ReferencePrototype!;
                var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(catalog.Resolve(owner)!.Value.Model, Is.SameAs(model));
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, owner);
                    Assert.That(parts, Is.SameAs(model.SpriteStates["icon"].Frames.Single().Parts));
                    sprites.LayerSetColor((uid, sprite), 0, Color.Red);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False, owner);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }
}

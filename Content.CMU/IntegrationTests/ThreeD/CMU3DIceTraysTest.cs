using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DIceTraysTest : GameTest
{
    [Test]
    public async Task TrayRowKeepsSavedDepthAndAlignsAcrossGrid()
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
                var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                    .Where(m => m.ID.StartsWith("CMU3DMapIceSlabTray", StringComparison.Ordinal)).ToArray();
                Assert.That(models, Has.Length.EqualTo(7));
                foreach (var model in models)
                {
                    var uid = CEntMan.SpawnAttachedTo(model.ReferencePrototype!, new EntityCoordinates(grid, .46663f, .74812f));
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.True);
                    Assert.That(scene.TryPlacedMaterialOffset(uid, sprite, model, 0, out var shift), Is.True);
                    Assert.That(shift.X, Is.EqualTo(.03337f).Within(.00001f));
                    Assert.That(shift.Y, Is.Zero);
                    Assert.That(scene.TryPlacedMaterialOffset(uid, sprite, model, MathF.PI/2, out shift), Is.True);
                    Assert.That(shift.Y, Is.EqualTo(.03337f).Within(.00001f));
                    CEntMan.DeleteEntity(uid);
                }
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DDisplaysTest : GameTest
{
    [TestCase("RMCWallMeterRed", "RMCWallHybrisaResearchReinforced", .023f)]
    [TestCase("RMCWallMeterGreen", "RMCWallBunker", .023f)]
    [TestCase("RMCTelescreenBroken", "RMCWallPrisonReinforced", -.039f)]
    public async Task DisplayFollowsWallTrim(string owner, string backing, float expected)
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
                var tile = new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                maps.SetTile(grid, Vector2i.Zero, tile);
                var point = new EntityCoordinates(grid, new Vector2(.5f));
                CEntMan.SpawnAttachedTo(backing, point);
                var uid = CEntMan.SpawnAttachedTo(owner, point);
                var model = catalog.Resolve(owner)!.Value.Model;
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.True);
                var yaw = 0f;
                Assert.That(scene.TryResolvedWallMount(catalog, uid, model, ref yaw, out var inside, out var offset), Is.True);
                Assert.That(inside, Is.False);
                Assert.That(offset.Y, Is.EqualTo(expected).Within(.0001f));
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

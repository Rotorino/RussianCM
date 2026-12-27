using System;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DCourtHoopsTest : GameTest
{
    [TestCase(1, "East")]
    [TestCase(-1, "West")]
    public async Task SidePostClearsSharedCourtRail(int side, string direction)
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
                for (var y = -1; y <= 1; y++)
                    maps.SetTile(grid, new Vector2i(0,y), tile);
                var point = new EntityCoordinates(grid, new Vector2(.5f));
                var transforms = Client.System<SharedTransformSystem>();
                var yaw = side * MathF.PI / 2;
                var hoop = CEntMan.SpawnAttachedTo("RMCBasketballHoop", point);
                transforms.SetLocalRotation(hoop, new Angle(yaw));
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapCourtHoop" + direction);
                var sprite = CEntMan.GetComponent<SpriteComponent>(hoop);
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out var key), Is.True);
                Assert.That(key, Is.EqualTo("hoop:0"));
                Assert.That(scene.BackWallMountOffset(hoop, model, yaw, catalog:catalog), Is.EqualTo(Vector2.Zero));
                var rail = CEntMan.SpawnAttachedTo("RMCBarricadeWireRail", point);
                transforms.SetLocalRotation(rail, new Angle(-yaw));
                var offset = scene.BackWallMountOffset(hoop, model, yaw, catalog:catalog);
                Assert.That(offset.X, Is.EqualTo(side / 32f).Within(.0001f));
                Assert.That(offset.Y, Is.EqualTo(0).Within(.0001f));
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

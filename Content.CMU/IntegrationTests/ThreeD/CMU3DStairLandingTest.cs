using System.Numerics;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DStairLandingTest : GameTest
{
    [Test]
    public async Task PartialCapUsesTheMeasuredRimHeightInTheClientMesh()
    {
        await Client.WaitAssertion(() =>
        {
            var maps = Client.System<SharedMapSystem>();
            var elevation = Client.System<CMU3DElevationSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                CEntMan.EnsureComponent<CMU3DElevationComponent>(grid.Owner).Profile = "CMUVaraderoYellowLanding";
                var cell = new Vector2i(62, 57);
                maps.SetTile(grid, cell, new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
                var point = new EntityCoordinates(grid.Owner, (Vector2)cell + new Vector2(.5f));
                var uid = CEntMan.SpawnAttachedTo("RMCStairsKutjevoRight", point);
                Assert.That(elevation.TryStair(uid, out var ramp), Is.True);
                Assert.That(ramp.Treads, Is.Not.Empty);
                Assert.That(elevation.EntityHeight(uid, true), Is.Zero);
                // Use the dimensions of the saved east frame's highest Kutjevo tread.
                var part = new CMU3DModelPart
                {
                    Min = new Vector3(-.5f, .25f, .508f),
                    Max = new Vector3(-.25f, .5f, .52f),
                };
                Assert.That(scene.AddModel(uid, [part], default, 0, Color.White, float.PositiveInfinity), Is.True);
                var output = typeof(CMU3DLiveSceneSystem).GetField("_entityBoxes",
                    System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic)!;
                var boxes = (List<CMU3DSceneBox>)output.GetValue(scene)!;
                var box = boxes.Last(b => b.Source == uid);
                Assert.That(box.Center.Z + box.HalfSize.Z, Is.EqualTo(.38f).Within(.0001f));
                Assert.That(box.HalfSize.X, Is.EqualTo(.125f).Within(.0001f));
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase("CMUBosenmoriLowerWoodLanding", 155, 194, 153, 192, .52f, 0f)]
    [TestCase("CMUBosenmoriNorthApproach", 76, 203, 74, 201, .39f, 0f)]
    [TestCase("CMUCharonTempleLandings", 139, 32, 139, 34, 0f, -.52f)]
    [TestCase("CMUCharonTempleLandings", 139, 32, 141, 44, 0f, -.52f)]
    [TestCase("CMUCharonTempleLandings", 153, 13, 153, 23, 0f, -.52f)]
    [TestCase("CMUCharonTempleLandings", 126, 49, 128, 49, .39f, 0f)]
    [TestCase("CMUShepherdCircuitLanding", 40, -153, 42, -153, .39f, 0f)]
    [TestCase("CMUVaraderoYellowLanding", 61, 57, 63, 57, .38f, 0f)]
    public async Task ClientSamplesBothLandings(string profile, int hx, int hy, int lx, int ly,
        float high, float low)
    {
        await Client.WaitAssertion(() =>
        {
            var maps = Client.System<SharedMapSystem>();
            var elevation = Client.System<CMU3DElevationSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                CEntMan.EnsureComponent<CMU3DElevationComponent>(grid.Owner).Profile = profile;
                var tile = new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                CheckLanding(new Vector2i(hx, hy), high);
                CheckLanding(new Vector2i(lx, ly), low);

                void CheckLanding(Vector2i cell, float expected)
                {
                    maps.SetTile(grid, cell, tile);
                    var point = new EntityCoordinates(grid.Owner, (Vector2)cell + new Vector2(.5f));
                    var uid = CEntMan.SpawnAttachedTo("CMPen", point);
                    Assert.That(elevation.EntityHeight(uid), Is.EqualTo(expected).Within(.0001f));
                    Assert.That(elevation.CameraHeight(uid, elevation.Depth(map)), Is.EqualTo(expected).Within(.0001f));
                    Assert.That(elevation.GroundAt(map, maps.GridTileToWorldPos(grid.Owner, grid.Comp, cell)),
                        Is.EqualTo(expected).Within(.0001f));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

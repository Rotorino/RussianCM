using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DTempleRoomTest : GameTest
{
    [Test]
    public async Task CharonTempleCameraFollowsAllFourEntrances()
    {
        await Client.WaitAssertion(() =>
        {
            var maps = Client.System<SharedMapSystem>();
            var transforms = Client.System<SharedTransformSystem>();
            var elevation = Client.System<CMU3DElevationSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                CEntMan.EnsureComponent<CMU3DElevationComponent>(grid.Owner).Profile = "CMUCharonTempleLandings";
                var tile = new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                for (var x = 167; x <= 181; x++)
                for (var y = 5; y <= 18; y++)
                    maps.SetTile(grid, new Vector2i(x, y), tile);

                // A grounded probe exercises the predicted camera's support query without moving the map.
                var probe = CEntMan.SpawnAttachedTo("CMPen", new EntityCoordinates(grid.Owner, new Vector2(174.5f, 11.5f)));
                var xform = CEntMan.GetComponent<TransformComponent>(probe);
                var depth = elevation.Depth(map);
                void Sample(float x, float y, float expected)
                {
                    var point = new Vector2(x, y);
                    transforms.SetLocalPosition(xform, point);
                    var h = elevation.CameraHeight(probe, depth);
                    var camera = CMU3DFirstPersonCamera.Frame(point, 0, 0, new Vector2(1280, 720), groundHeight: h);
                    Assert.That(h, Is.EqualTo(expected).Within(.0001f), point.ToString());
                    Assert.That(elevation.GroundAt(map, point), Is.EqualTo(expected).Within(.0001f), point.ToString());
                    Assert.That(camera.Origin.Z, Is.EqualTo(1.65f + expected).Within(.0001f), point.ToString());
                }

                // The south, east and west flights have five-pixel steps. North uses 8, 7, 7, 7.
                foreach (var direction in new[] { 1, -1 })
                {
                    for (var j = 0; j < 7; j++)
                    {
                        var i = direction == 1 ? j : 6 - j;
                        var rise = Math.Clamp(i, 0, 4) * .13f;
                        var u = new[] { -.25f, .078125f, .234375f, .390625f, .546875f, .8125f, 1.25f }[i];
                        var north = new[] { -.25f, .125f, .359375f, .578125f, .796875f, .96875f, 1.25f }[i];
                        for (var x = 172; x <= 176; x++)
                        {
                            Sample(x + .5f, 6 + u, rise);
                            Sample(x + .5f, 18 - north, rise);
                        }
                        for (var y = 10; y <= 13; y++)
                        {
                            Sample(168 + u, y + .5f, rise);
                            Sample(181 - u, y + .5f, rise);
                        }
                    }
                }

                // Under the two north rail ends the walkable shoulder bridges the second step to the platform.
                foreach (var x in new[] { 172f, 177f })
                {
                    var inward = x == 172 ? 1 : -1;
                    Sample(x - inward * .05f, 17.60f, .52f);
                    Sample(x + inward * .05f, 17.60f, .39f);
                    Sample(x + inward * .25f, 17.60f, .26f);
                }
                foreach (var x in new[] { 171.5f, 177.5f })
                {
                    Sample(x, 5.5f, 0);
                    Sample(x, 6.5f, .52f);
                    Sample(x, 17.5f, .52f);
                    Sample(x, 18.5f, 0);
                }
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.ShipWeapons;
using Content.Server.CMU14.ZLevels.Core;
using Content.Shared.CMU14.ShipWeapons;

namespace Content.IntegrationTests.CMU.ShipWeapons;

public sealed class CMUShipImpactTest : GameTest
{
    [TestCase("CMU120mmHEBarrage", "Plating", 1)]
    [TestCase("CMU120mmHEBarrage", null, 0)]
    [TestCase("CMU120mmHEBarrage", "CMURoofDestroyable", 1)]
    [TestCase("CMUPrecisionStrike", "CMURoofDestroyable", 0)]
    [TestCase("CMUPrecisionStrike", "Plating", 1)]
    public async Task StrikeMarksFirstBlockingSurface(string weapon, string? roof, int expectedDepth)
    {
        var surface = await Pair.CreateTestMap();
        var cave = await Pair.CreateTestMap();
        var upper = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var levels = Server.System<CMUZLevelsSystem>();
            var network = levels.CreateZNetwork();
            try
            {
                var maps = Server.System<SharedMapSystem>();
                var tiles = Server.ResolveDependency<ITileDefinitionManager>();
                var target = new Vector2i(2, 2);
                var floor = new Tile(tiles["Plating"].TileId);
                maps.SetTile(cave.Grid, target, floor);
                maps.SetTile(surface.Grid, target, floor);
                if (roof != null)
                    maps.SetTile(upper.Grid, target, new Tile(tiles[roof].TileId));

                Assert.That(levels.TryAddMapsIntoZNetwork(network, new()
                {
                    [cave.MapUid] = -1,
                    [surface.MapUid] = 0,
                    [upper.MapUid] = 1,
                }), Is.True);

                var coords = maps.GridTileToLocal(surface.Grid.Owner, surface.Grid.Comp, target);
                var aim = Server.System<SharedTransformSystem>().ToMapCoordinates(coords);
                Assert.That(Server.System<CMUShipWeaponsSystem>().StartStrike(aim, weapon,
                    CMUShipWeaponBearing.North, false), Is.True);

                var markers = new List<EntityUid?>();
                var query = SEntMan.EntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                while (query.MoveNext(out var meta, out var xform))
                {
                    if (meta.EntityPrototype?.ID == "RMCLaserDropshipTarget")
                        markers.Add(xform.MapUid);
                }
                Assert.That(markers, Is.EqualTo(new[] { expectedDepth == 1 ? upper.MapUid : surface.MapUid }));
            }
            finally
            {
                SEntMan.DeleteEntity(network);
            }
        });
    }

    [Test]
    public async Task WalkingBarrageResolvesTheRoofAtTheShellOffset()
    {
        var surface = await Pair.CreateTestMap();
        var upper = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var levels = Server.System<CMUZLevelsSystem>();
            var network = levels.CreateZNetwork();
            try
            {
                var maps = Server.System<SharedMapSystem>();
                var aimTile = new Vector2i(2, 10);
                var firstShell = new Vector2i(2, 2);
                maps.SetTile(surface.Grid, aimTile, surface.Tile.Tile);
                maps.SetTile(surface.Grid, firstShell, surface.Tile.Tile);
                maps.SetTile(upper.Grid, firstShell, surface.Tile.Tile);
                Assert.That(levels.TryAddMapsIntoZNetwork(network, new()
                {
                    [surface.MapUid] = 0,
                    [upper.MapUid] = 1,
                }), Is.True);

                // The first shot is eight tiles south of the aim point. Only that tile has a roof.
                var weapons = Server.System<CMUShipWeaponsSystem>();
                var aim = maps.GridTileToWorld(surface.Grid.Owner, surface.Grid.Comp, aimTile);
                Assert.That(weapons.StartStrike(aim, "CMUWalkingBarrage", CMUShipWeaponBearing.North, true), Is.True);
                weapons.Update(0);

                var effects = new List<MapCoordinates>();
                var query = SEntMan.EntityQueryEnumerator<MetaDataComponent>();
                while (query.MoveNext(out var uid, out var meta))
                {
                    if (meta.EntityPrototype?.ID == "RMCExplosionEffectClusterOB")
                        effects.Add(Server.System<SharedTransformSystem>().GetMapCoordinates(uid));
                }
                Assert.That(effects, Is.EqualTo(new[] { maps.GridTileToWorld(upper.Grid.Owner, upper.Grid.Comp, firstShell) }));
            }
            finally
            {
                SEntMan.DeleteEntity(network);
            }
        });
    }
}

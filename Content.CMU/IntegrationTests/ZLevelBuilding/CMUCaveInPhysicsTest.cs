using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.ZLevelBuilding;
using Content.Shared.CMU14.Mining;
using Content.Shared.CMU14.ZLevelBuilding;
using Content.Shared.Stacks;
using Robust.Shared.Map.Components;
using Robust.Shared.Physics.Components;
using Robust.Shared.Physics.Systems;

namespace Content.IntegrationTests.CMU.ZLevelBuilding;

public sealed class CMUCaveInPhysicsTest : GameTest
{
    [Test]
    public async Task BuriedDropsAndLateArrivalsSettleWithoutLosingOre()
    {
        var surface = await Pair.CreateTestMap();
        EntityUid cave = default;
        EntityUid gridUid = default;
        ZGeneratedStoneComponent stone = default!;
        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            var building = Server.System<ZLevelBuildingSystem>();
            var settings = SEntMan.EnsureComponent<ZBuildableMapComponent>(surface.MapUid);
            settings.MaxRoofSpan = 1;
            SEntMan.EnsureComponent<ZAuthoredLevelComponent>(surface.MapUid);
            Assert.That(building.EnsureNeighborLevel(surface.MapUid, -1, surface.Grid.Owner, Vector2.Zero,
                out cave, out gridUid), Is.True);
            var grid = SComp<MapGridComponent>(gridUid);
            stone = SEntMan.EnsureComponent<ZGeneratedStoneComponent>(cave);
            stone.StoneGrid = gridUid;
            stone.LocalizedToAuthoredLevel = true;
            for (var x = 0; x < 9; x++)
            for (var y = 0; y < 9; y++)
            {
                var tile = new Vector2i(x, y);
                stone.GeneratedTiles.Add(tile);
                stone.GeneratedChunks.Add(new Vector2i(x / settings.ChunkSize, y / settings.ChunkSize));
                maps.SetTile(surface.Grid, tile, surface.Tile.Tile);
                maps.SetTile(gridUid, grid, tile, surface.Tile.Tile);
                for (var i = 0; i < 3; i++)
                    SSpawnAtPosition("RUMCClayLump", maps.GridTileToLocal(gridUid, grid, tile));
            }
            stone.PendingCollapse[new Vector2i(4, 4)] = TimeSpan.Zero;
        });
        await RunSeconds(4);
        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            var grid = SComp<MapGridComponent>(gridUid);
            Assert.That(stone.CollapseQueue, Is.Empty);
            Assert.That(maps.GetAnchoredEntities(gridUid, grid, new Vector2i(4, 4))
                .Any(uid => SEntMan.HasComponent<ZLevelWallSupportComponent>(uid)), Is.True);
            // Simulate ore arriving from a higher level after the cave has filled.
            for (var x = 1; x < 8; x++)
            for (var y = 1; y < 8; y++)
                SSpawnAtPosition("RUMCIronOre1", maps.GridTileToLocal(gridUid, grid, new Vector2i(x, y)));
        });
        await RunSeconds(5);
        await Server.WaitAssertion(() =>
        {
            var stacks = Server.System<SharedStackSystem>();
            var iron = 0;
            EntityUid? sample = null;
            var query = SEntMan.EntityQueryEnumerator<GroundStackComponent, PhysicsComponent, TransformComponent>();
            while (query.MoveNext(out var uid, out _, out var body, out var xform))
            {
                if (xform.MapUid != cave)
                    continue;

                Assert.That(body.Awake, Is.False, $"Resource {uid} still moving at {xform.Coordinates}");
                Assert.That(body.ContactCount, Is.Zero, $"Resource {uid} still grinding against the cave");
                if (SComp<MetaDataComponent>(uid).EntityPrototype?.ID == "RUMCIronOre1")
                {
                    iron += stacks.GetCount(uid);
                    sample = uid;
                }
            }

            Assert.That(iron, Is.EqualTo(49));
            Assert.That(Server.System<SharedPhysicsSystem>().WakeBody(sample!.Value), Is.True,
                "A buried item must retain its normal dynamic fixtures.");
            SEntMan.DeleteEntity(cave);
        });
    }
}

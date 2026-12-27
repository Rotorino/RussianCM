using System.Linq;
using Content.Server.CMU14.Xenomorphs.Packs;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Maps;
using Robust.Shared.GameObjects;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;

namespace Content.IntegrationTests.CMU14.Xenomorphs;

public sealed class CMUXenoResinTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = false, Dirty = true };

    [Test]
    public void ResinGrowsFromBuiltPairs()
    {
        var nav = new CMUPackTerrainComponent();
        for (var x = -16; x <= 24; x++)
        for (var y = -16; y <= 16; y++)
            nav.Ground.Add(new Vector2i(x, y));

        void Place(string type, int x, int site)
        {
            var tiles = CMUResinKit.Chain(type, x, 0, 0).ToList();
            nav.Modules.Add(new ResinModule("Pinwheel", type, new Vector2i(site, 0), tiles));
            nav.Planned.UnionWith(tiles);
            nav.Built.UnionWith(tiles);
            if (type == "Post") nav.SolidResin.UnionWith(tiles);
            else foreach (var tile in tiles) nav.Gates[tile] = default;
        }
        Place("Post", -4, 0);
        Place("Gate", -2, 0);
        Place("Post", 0, 0);
        Place("Post", 8, 8);
        Place("Gate", 10, 8);
        Place("Post", 12, 8);
        var before = nav.Planned.ToHashSet();
        void Grow(int seconds) => CMUXenoPackSystem.ExpandCompounds(nav, System.TimeSpan.FromSeconds(seconds),
            new Vector2i(4, 1), _ => false);
        // One missing leaf on each side. Neither half is a valid anchor.
        nav.Gates.Remove(new Vector2i(-2, 0));
        nav.Gates.Remove(new Vector2i(10, 0));
        Grow(0);
        Assert.That(nav.Planned, Is.EquivalentTo(before));
        nav.Gates[new Vector2i(-2, 0)] = default;
        nav.Gates[new Vector2i(10, 0)] = default;
        nav.Exclusion.Add(new Vector2i(4, -1));
        Grow(10);
        var join = nav.Modules.Where(m => m.JoinsSites).ToArray();
        Assert.That(join.Count(m => m.Piece == "Gate"), Is.EqualTo(2));
        Assert.That(join.Count(m => m.Piece == "Post"), Is.EqualTo(1));
        Assert.That(nav.Planned.Overlaps(nav.Exclusion), Is.False);
        Assert.That(nav.Built, Is.EquivalentTo(before), "A new plan cannot spawn free resin");
        var size = nav.Planned.Count;
        Grow(20);
        Assert.That(nav.Planned.Count, Is.EqualTo(size), "Unfinished branches must wait");
        foreach (var m in nav.Modules.Where(m => m.AddedAt != null))
        {
            nav.Built.UnionWith(m.Tiles);
            if (m.Piece == "Post") nav.SolidResin.UnionWith(m.Tiles);
            else foreach (var tile in m.Tiles) nav.Gates[tile] = default;
        }
        Grow(30);
        Assert.That(nav.Planned.Count, Is.GreaterThan(size));
        Assert.That(nav.Planned.Count, Is.EqualTo(nav.Modules.Sum(m => m.Tiles.Count)));
        Assert.That(nav.Planned.IsSubsetOf(nav.Ground), Is.True);
        Assert.That(nav.Planned.Overlaps(nav.Exclusion), Is.False);
    }

    [Test]
    public void ResinAnchorsToCavernWalls()
    {
        // Two working posts along the middle of a passage with unequal shoulders.
        foreach (var gap in Enumerable.Range(1, 6))
        {
            var nav = new CMUPackTerrainComponent();
            for (var y = -12; y <= 12; y++)
            {
                for (var x = -gap; x <= 12; x++)
                    nav.Ground.Add(new Vector2i(x, y));
                nav.CavernWalls.Add(new Vector2i(-gap - 1, y));
            }
            void Place(string type, int y)
            {
                var tiles = CMUResinKit.Chain(type, 0, y, type == "Gate" ? 1 : 0).ToList();
                nav.Modules.Add(new ResinModule("Switchback", type, Vector2i.Zero, tiles));
                nav.Planned.UnionWith(tiles);
                nav.Built.UnionWith(tiles);
                if (type == "Post") nav.SolidResin.UnionWith(tiles);
                else foreach (var p in tiles) nav.Gates[p] = default;
            }
            Place("Post", 0);
            Place("Post", 4);
            Place("Gate", 2);
            nav.Exclusion.Add(new Vector2i(-1, 0));
            nav.Lava.Add(new Vector2i(-1, 4));
            // Keep a one-tile strip clear. A fully open four-tile shoulder
            // can take another regular 2x2 post instead of a short wall.
            void Grow(int seconds) => CMUXenoPackSystem.ExpandCompounds(nav, System.TimeSpan.FromSeconds(seconds),
                Vector2i.Zero, p => p.X >= 0 || p.Y == 5 || p.X < -1 && p.Y != 1);
            Grow(0);
            var added = nav.Modules.Where(m => m.WallSpan != null).ToArray();
            var span = added.SelectMany(m => m.Tiles).ToHashSet();
            Assert.That(span, Is.EquivalentTo(Enumerable.Range(1, gap).Select(i => new Vector2i(-i, 1))));
            Assert.That(span.Overlaps(nav.Built), Is.False);
            Assert.That(span.IsSubsetOf(nav.Planned), Is.True);
            var gate = added.Single(m => m.IsDoor);
            Assert.That(gate.Tiles.Count, Is.EqualTo(gap >= 3 ? 2 : 1));
            foreach (var m in added.Where(m => !m.IsDoor))
                nav.SolidResin.UnionWith(m.Tiles);
            foreach (var p in gate.Tiles)
            {
                Assert.That(nav.SolidResin.Contains(p + new Vector2i(1, 0)) ||
                    nav.SolidResin.Contains(p - new Vector2i(1, 0)), Is.True);
            }
            Grow(10);
            Assert.That(nav.Modules.Count(m => m.WallSpan != null), Is.EqualTo(added.Length));
        }
    }

    [Test]
    public async Task ResinRecognizesBuildingWalls()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            var descent = Server.System<CMUXenoPackSystem>();
            var plating = new Tile(Server.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
            var nav = new CMUPackTerrainComponent();
            for (var x = -4; x <= 6; x++)
            for (var y = -2; y <= 7; y++)
            {
                var p = new Vector2i(x, y);
                maps.SetTile(map.Grid, map.Grid.Comp, p, plating);
                if (x > -4) nav.Ground.Add(p);
            }
            var end = new Vector2i(-4, 1);
            var at = maps.GridTileToLocal(map.Grid, map.Grid.Comp, end);
            bool Structural(Vector2i p) => descent.IsBuildingWall(map.Grid, p);
            void Survey() => CMUXenoPackSystem.ExpandCompounds(nav, System.TimeSpan.Zero,
                Vector2i.Zero, p => p.Y != 1 || p.X >= 0, Structural);
            foreach (var (piece, y) in new[] { ("Post", 0), ("Post", 4), ("Gate", 2) })
            {
                var cells = CMUResinKit.Chain(piece, 0, y, piece == "Gate" ? 1 : 0).ToList();
                nav.Modules.Add(new ResinModule("Switchback", piece, Vector2i.Zero, cells));
                nav.Built.UnionWith(cells);
                nav.Planned.UnionWith(cells);
                if (piece == "Post") nav.SolidResin.UnionWith(cells);
                else foreach (var p in cells) nav.Gates[p] = default;
            }
            foreach (var id in new[] { "RMCWindowKutjevo", "RMCDrill" })
            {
                var obstacle = SSpawnAtPosition(id, at);
                Assert.That(Structural(end), Is.False, id);
                Survey();
                Assert.That(nav.Modules.Count, Is.EqualTo(3));
                SEntMan.DeleteEntity(obstacle);
            }
            foreach (var id in new[] { "CMWallMetal", "RMCWallBunker", "RMCWallKutjevo" })
            {
                var wall = SSpawnAtPosition(id, at);
                Assert.That(Structural(end), Is.True, id);
                Survey();
                Assert.That(nav.Modules.Where(m => m.WallSpan?.Wall == end).SelectMany(m => m.Tiles),
                    Is.EquivalentTo(new[] { new Vector2i(-1, 1), new Vector2i(-2, 1), new Vector2i(-3, 1) }));
                Assert.That(nav.Planned.Contains(end), Is.False);
                SEntMan.DeleteEntity(wall);
                Assert.That(Structural(end), Is.False);
            }
        });
    }
}

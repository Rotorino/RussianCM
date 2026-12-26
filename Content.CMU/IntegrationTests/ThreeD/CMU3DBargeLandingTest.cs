using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DBargeLandingTest : GameTest
{
    [Test]
    public async Task VaraderoGeneratorFollowsBothHydroTrayFrames()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var match = catalog.Resolve("RMCHydroElectricGenerator")!.Value;
            Assert.That(match.Exact, Is.True);
            Assert.That(match.Model.ID, Is.EqualTo("CMU3DMapBargeFloat"));
            var uid = CEntMan.Spawn("RMCHydroElectricGenerator", MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var sprites = Client.System<SpriteSystem>();
                var clip = match.Model.SpriteStates["hydro_tray"];
                Assert.That(clip.Frames.Count, Is.EqualTo(2));
                for (var i = 0; i < clip.Frames.Count; i++)
                {
                    sprites.LayerSetAnimationTime((uid, sprite), 0, clip.Delays.Take(i).Sum() + .001f);
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(clip.Frames[i].Parts));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [TestCase(true)]
    [TestCase(false)]
    public async Task SmallCornerFollowsCableDrawOrder(bool cornerLast)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var maps = CEntMan.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                var tile = new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                maps.SetTile(grid, Vector2i.Zero, tile);
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                var a = CEntMan.SpawnAttachedTo(cornerLast ? "RMCOrbitalCannonCable" : "RMCPlatformCornerSmall", pivot);
                var b = CEntMan.SpawnAttachedTo(cornerLast ? "RMCPlatformCornerSmall" : "RMCOrbitalCannonCable", pivot);
                var cap = cornerLast ? b : a;
                var scene = Client.System<CMU3DLiveSceneSystem>();
                scene.FindBargeLandings(catalog, [a,b]);
                var result = scene.BargeLanding(catalog, cap, catalog.Resolve("RMCPlatformCornerSmall"))!.Value.Model;
                Assert.That(result.ID, Is.EqualTo(cornerLast ? "CMU3DMapDeckCableCorner" : "CMU3DPlatformCornerSmall"));
                scene.FindBargeLandings(catalog, [cap]);
                Assert.That(scene.BargeLanding(catalog, cap, catalog.Resolve("RMCPlatformCornerSmall"))!.Value.Model.ID,
                    Is.EqualTo("CMU3DPlatformCornerSmall"));
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase(90, true)]
    [TestCase(-90, true)]
    [TestCase(90, false)]
    public async Task PairedFloatRespectsStockOrder(int angle, bool floatLast)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var maps = CEntMan.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                var tile = new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                maps.SetTile(grid, Vector2i.Zero, tile);
                maps.SetTile(grid, new Vector2i(1, 0), tile);
                var center = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                var first = CEntMan.SpawnAttachedTo(floatLast ? "CMPlatform" : "RMCBargeFloat", center);
                var second = CEntMan.SpawnAttachedTo(floatLast ? "RMCBargeFloat" : "CMPlatform", center);
                var floating = floatLast ? second : first;
                var platform = floatLast ? first : second;
                CEntMan.System<SharedTransformSystem>().SetLocalRotation(platform, Angle.FromDegrees(angle));
                var isolated = CEntMan.SpawnAttachedTo("RMCBargeFloat", center.Offset(Vector2.UnitX));
                var scene = Client.System<CMU3DLiveSceneSystem>();
                scene.FindBargeLandings(catalog, [floating, isolated, platform]);
                var side = angle > 0 ? "East" : "West";
                var edge = scene.BargeLanding(catalog, platform, catalog.Resolve("CMPlatform"))!.Value.Model;
                Assert.That(edge.ID, Is.EqualTo("CMU3DMapBargeLanding"+side+(floatLast ? "" : "Upper")));
                var raft = scene.BargeLanding(catalog, floating, catalog.Resolve("RMCBargeFloat"))!.Value.Model;
                Assert.That(raft.ID, Is.EqualTo("CMU3DMapBargeFloat"+(floatLast ? side : "")));
                Assert.That(scene.BargeLanding(catalog, isolated, catalog.Resolve("RMCBargeFloat"))!.Value.Model.ID,
                    Is.EqualTo("CMU3DMapBargeFloat"));
                var sprite = CEntMan.GetComponent<SpriteComponent>(floating);
                Assert.That(scene.TrySpriteParts(sprite, raft, out var parts, out _), Is.True);
                Assert.That(parts.Any(p => p.Label == "Platform shadow"), Is.EqualTo(floatLast));
                Assert.That(parts.Where(p => p.Label == "Water shadow").All(p => Math.Abs(p.Max.Z-.013f)<1e-5f), Is.True);
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

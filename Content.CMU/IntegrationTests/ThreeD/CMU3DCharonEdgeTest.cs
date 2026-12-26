using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DCharonEdgeTest : GameTest
{
    [Test]
    public async Task DamagedAndReplacementEdgesResolveSeparately()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var broken = catalog.Resolve("RMCPlatformStrataBroken")!.Value;
            var replacement = catalog.Resolve("RMCPlatformStrata")!.Value;
            Assert.That(broken.Exact && replacement.Exact, Is.True);
            Assert.That(broken.Model.ID, Is.EqualTo("CMU3DCharonEdgeRMCPlatformStrataBroken"));
            Assert.That(replacement.Model.ID, Is.EqualTo("CMU3DPlatformStrata"));
            Assert.That(broken.Model.Parts.Max(part => part.Max.Z), Is.EqualTo(.38f).Within(.00001f));
            Assert.That(broken.Model.Parts.Any(part => part.Label == "Torn lower plate"), Is.True);
            Assert.That(broken.Model.FloorOpening, Is.Null);
            Assert.That(broken.Model.CeilingOpening, Is.Null);
        });
    }

    [TestCase("CMUZLevelRopeThroughUp", true)]
    [TestCase("CMUZLevelRopeThroughDown2", false)]
    public async Task RopeAtStoryBoundary(string id, bool up)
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
                var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
                var match = catalog.Resolve(id)!.Value;
                var model = match.Model;
                Assert.That(match.Exact, Is.True);
                Assert.That(model.ID, Is.EqualTo("CMU3DCharonEdge" + id));
                var uid = CEntMan.SpawnAttachedTo(id, new EntityCoordinates(grid.Owner, new Vector2(.5f)));
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                Assert.That(parts.Min(part => part.Min.Z), Is.Zero);
                Assert.That(parts.Max(part => part.Max.Z), Is.EqualTo(up ? 3f : .875f));
                var opening = up ? model.CeilingOpening : model.FloorOpening;
                Assert.That(up ? model.FloorOpening : model.CeilingOpening, Is.Null);
                Assert.That(opening, Is.Not.Null);
                Assert.That(opening!.Min, Is.EqualTo(new Vector2(-.1875f)));
                Assert.That(opening.Max, Is.EqualTo(new Vector2(.1875f)));
                Assert.That(scene.TrySlabPlan(uid, sprite, model, 0), Is.True);
                Assert.That(scene.TrySlabPlan(uid, sprite, model, System.MathF.PI), Is.True);
                Assert.That(scene.TrySlabPlan(uid, sprite, model, 0, new Vector2(.45f, 0)), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

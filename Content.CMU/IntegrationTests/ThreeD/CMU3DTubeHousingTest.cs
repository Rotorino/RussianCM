using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Light;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DTubeHousingTest : GameTest
{
    [TestCase("RMCLightFixtureEmpty", "tube")]
    [TestCase("RMCLightFixtureBlueEmpty", "btube")]
    [TestCase("RMCLightFixtureDoubleEmpty", "ptube")]
    [TestCase("RMCLightFixtureBlueDoubleEmptyOffset", "bptube")]
    [TestCase("RMCLightFixtureRed", "tube")]
    public async Task TubeFollowsPowerLayer(string prototype, string prefix)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var match = catalog.Resolve(prototype)!.Value;
                Assert.That(match.Exact, Is.True);
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var (state, suffix) in new[] { (PoweredLightState.Empty, "-empty"), (PoweredLightState.On, "1"),
                             (PoweredLightState.Off, "0"), (PoweredLightState.Broken, "-broken"), (PoweredLightState.Burned, "-burned") })
                {
                    appearance.SetData(uid, PoweredLightVisuals.BulbState, state);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(scene.TryPoweredLightParts(uid, sprite, match.Model, out var parts, out var key), Is.True);
                    Assert.That(key, Is.EqualTo(prefix + suffix));
                    Assert.That(parts, Is.SameAs(match.Model.PoweredLightStates[key].Parts));
                }
                Client.System<SpriteSystem>().LayerSetColor((uid, sprite), 0, Color.Red);
                Assert.That(scene.TryPoweredLightParts(uid, sprite, match.Model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [Test]
    public async Task ShuttleTubeMountsAgainstPanelWithoutSmoothKey()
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
                maps.SetTile(grid, new Vector2i(1, 0), tile);
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                CEntMan.SpawnAttachedTo("RMCERTShuttleWallStandard15", pivot.Offset(Vector2.UnitX));
                var uid = CEntMan.SpawnAttachedTo("RMCLightFixtureRed", pivot);
                CEntMan.System<SharedTransformSystem>().SetLocalRotation(uid, Angle.FromDegrees(90));
                var model = catalog.Resolve("RMCLightFixtureRed")!.Value.Model;
                var yaw = MathF.PI / 2;
                Assert.That(scene.TryResolvedWallMount(catalog, uid, model, ref yaw, out var inside, out var offset), Is.True);
                Assert.That(inside, Is.True);
                Assert.That(offset.Length(), Is.LessThan(.0001f));
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

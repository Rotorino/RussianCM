using System;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using System.Linq;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DSignalControlTest : GameTest
{
    [TestCase("SignalButton")]
    [TestCase("SignalButtonDirectional")]
    public async Task ButtonKeepsGlowOnBothWallFaces(string owner)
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
                CEntMan.SpawnAttachedTo("CMWallReinforcedAlmayer", point);
                var uid = CEntMan.SpawnAttachedTo(owner, point);
                var model = catalog.Resolve(owner)!.Value.Model;
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var yaw = 0f;
                Assert.That(scene.TryResolvedWallMount(catalog, uid, model, ref yaw, out _, out _), Is.True);
                Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                Assert.That(parts.Any(p => p.Unshaded), Is.True);
                Assert.That(CMU3DSceneLayout.InsideWallParts(parts).Count(p => p.Unshaded),
                    Is.EqualTo(parts.Count(p => p.Unshaded)));
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

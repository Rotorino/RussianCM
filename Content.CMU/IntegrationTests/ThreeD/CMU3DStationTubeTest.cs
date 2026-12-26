using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Light;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DStationTubeTest : GameTest
{
    [TestCase("CMWallReinforced",0,.022f)]
    [TestCase("CMWallRock",-90,0f)]
    [TestCase("CMWallWood",90,.022f)]
    public async Task SmallBulbSocketMeetsItsBacking(string backing, int degrees, float distance)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var maps = Client.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                var tile = new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                var yaw = degrees*MathF.PI/180;
                var toward = new Vector2(-MathF.Sin(yaw),MathF.Cos(yaw));
                var step = new Vector2i((int)MathF.Round(toward.X),(int)MathF.Round(toward.Y));
                maps.SetTile(grid,Vector2i.Zero,tile);
                maps.SetTile(grid,step,tile);
                var pivot = new EntityCoordinates(grid.Owner,new Vector2(.5f));
                var lamp = CEntMan.SpawnAttachedTo("PoweredDimSmallLight",pivot);
                CEntMan.System<SharedTransformSystem>().SetLocalRotation(lamp,Angle.FromDegrees(degrees));
                CEntMan.SpawnAttachedTo(backing,pivot.Offset(new Vector2(step.X,step.Y)));
                var model = catalog.WithDirection(catalog.Resolve("PoweredDimSmallLight"),yaw)!.Value.Model;
                var offset = scene.FitFixtureBacking(catalog,lamp,model,yaw+MathF.PI,toward,Vector2.Zero);
                Assert.That(Vector2.Distance(offset,distance*toward),Is.LessThan(.00001f));
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase("Poweredlight", "CMU3DMapStationTubeSouth")]
    [TestCase("PoweredLightPostSmall", "CMU3DMapSmallPostLight")]
    [TestCase("LightPostSmall", "CMU3DMapSmallPostLight")]
    [TestCase("PoweredDimSmallLight", "CMU3DMapSmallWallLightSouth")]
    public async Task PoweredTubeUsesItsActualGlassAndSocketLayers(string prototype, string modelId)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                sprites.LayerSetVisible((uid, sprite), PoweredLightLayers.Glow, false);
                foreach (var state in new[] { "empty", "broken", "burned", "base" })
                {
                    sprites.LayerSetRsiState((uid, sprite), PoweredLightLayers.Base, state);
                    Assert.That(scene.TryStationTube(uid, sprite, model, out var parts, out var key), Is.True);
                    Assert.That(key, Is.EqualTo($"{state}:0"));
                    Assert.That(parts.Any(part => part.Unshaded), Is.False);
                }
                sprites.LayerSetVisible((uid, sprite), PoweredLightLayers.Glow, true);
                sprites.LayerSetColor((uid, sprite), PoweredLightLayers.Glow, Color.Red);
                Assert.That(scene.TryStationTube(uid, sprite, model, out var lit, out _), Is.True);
                var source = model.SpriteStates["glow"].Frames[0].Parts;
                Assert.That(lit.Any(part => part.Unshaded), Is.True);
                for (var i = 0; i < lit.Count; i++)
                    Assert.That(lit[i].Color, Is.EqualTo(source[i].Unshaded ? source[i].Color * Color.Red : source[i].Color));
                sprites.LayerSetRsiState((uid, sprite), PoweredLightLayers.Base, "broken");
                Assert.That(scene.TryStationTube(uid, sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

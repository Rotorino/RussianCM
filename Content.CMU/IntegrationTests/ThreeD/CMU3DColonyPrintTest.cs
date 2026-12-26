using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DColonyPrintTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected=true, Dirty=true };

    [Test]
    public async Task PostersAndAdvertsFollowTheirAdjacentSupports()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var maps = CEntMan.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                var tile = new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                var x = 0;
                EntityCoordinates NextMount()
                {
                    x += 4;
                    for (var i = -2; i <= 1; i++)
                        maps.SetTile(grid, new Vector2i(x + i, 0), tile);
                    maps.SetTile(grid, new Vector2i(x, 1), tile);
                    return new EntityCoordinates(grid.Owner, new Vector2(x + .5f, .5f));
                }

                void CheckPaper(string owner, string wall, Vector2 offset, Vector2 direction, float height)
                {
                    var center = NextMount();
                    var model = catalog.Resolve(owner)!.Value.Model;
                    var uid = CEntMan.SpawnAttachedTo(owner, center);
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    sprites.SetOffset((uid, sprite), offset);
                    Assert.That(scene.TryPaperPose(catalog, uid, sprite, model, out _), Is.False, owner);
                    CEntMan.SpawnAttachedTo(wall, center.Offset(direction));
                    Assert.That(scene.TryPaperPose(catalog, uid, sprite, model, out var pose), Is.True, owner);
                    var normal = new Vector2(MathF.Sin(pose.FrontYaw), -MathF.Cos(pose.FrontYaw));
                    Assert.That(Vector2.Distance(normal, -direction), Is.LessThan(.00001f), owner);
                    Assert.That(pose.Face.Top, Is.EqualTo(height).Within(.00001f), owner);
                    sprites.SetOffset((uid, sprite), offset + Vector2.UnitX / 64);
                    Assert.That(scene.TryPaperPose(catalog, uid, sprite, model, out _), Is.False, owner);
                }

                CheckPaper("CMPosterSafetyGuidance", "CMWallSolarisReinforced",
                    new Vector2(-11, 36) / 32, Vector2.UnitY, 2.24375f);
                CheckPaper("CMPostEat", "CMWallSolarisReinforced", new Vector2(30, 0) / 32,
                    Vector2.UnitX, 2.11875f);
                CheckPaper("CMPosterMissJanuary", "WallWood", new Vector2(5, 42) / 32,
                    Vector2.UnitY, 2.2125f);

                void CheckBeam(string owner, string beam, int degrees, float expectedX, float expectedLift)
                {
                    var center = NextMount();
                    var id = CEntMan.SpawnAttachedTo(owner, center);
                    var angle = Angle.FromDegrees(degrees);
                    CEntMan.System<SharedTransformSystem>().SetLocalRotation(id, angle);
                    var yaw = (float) angle.Theta;
                    Assert.That(scene.TryBillboardBeam(id, owner, yaw, out _, out _), Is.False, owner);
                    CEntMan.SpawnAttachedTo(beam, center.Offset(degrees == 90 ? -Vector2.UnitX : Vector2.Zero));
                    Assert.That(scene.TryBillboardBeam(id, owner, yaw, out var offset, out var lift), Is.True, owner);
                    Assert.That(Vector2.Distance(offset, new Vector2(expectedX, 0)), Is.LessThan(.00001f), owner);
                    Assert.That(lift, Is.EqualTo(expectedLift).Within(.00001f), owner);
                }

                CheckBeam("RMCOverheadBillboard4E", "RMCOverheadLatticeVertical3", 90, -1f, 0f);
                CheckBeam("RMCOverheadBillboardWallmount20", "RMCOverheadLatticeVertical3A", -90, .27f, .12f);
                CheckBeam("RMCOverheadBillboard3C", "RMCOverheadLatticeHorizontal6C", 0, 0f, .02f);
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

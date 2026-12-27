using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DStationSignMountTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected=true, Dirty=true };

    // Solaris UID 55037 faces into the next wall. Gixens UID 7722 shares its cell with a timber frame.
    // Legacy LV624 UID 26183, facing the wall at UID 31359.
    [TestCase("PosterContrabandUnreadableAnnouncement","RMCWallHybrisa","RMCWallHybrisa",24,-60,180,.54f,.01f)]
    [TestCase("SignJanitor","CMWallSolaris","CMWallSolaris",59,-107,180,.478f,.017f)]
    [TestCase("SignDangerMed","WoodenSupportWall","CMWallRock",87,29,0,.045f,.017f)]
    [TestCase("RMCCalendarWeYa","CMWallReinforced","CMWallReinforced",-25,-76,0,.478f,.01f)]
    public async Task PaintedFaceClearsItsSavedBacking(string sign,string backing,string north,
        int x,int y,int degrees,float backingDepth,float thickness)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease=Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog=new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(),_=>null);
            var model=catalog.Resolve(sign)!.Value.Model;
            var maps=CEntMan.System<SharedMapSystem>();
            var map=maps.CreateMap(out var mapId);
            try
            {
                var grid=maps.CreateGridEntity(mapId);
                var tile=new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                maps.SetTile(grid,new Vector2i(x,y),tile);
                maps.SetTile(grid,new Vector2i(x,y+1),tile);
                var center=new EntityCoordinates(grid.Owner,new Vector2(x+.5f,y+.5f));
                CEntMan.SpawnAttachedTo(backing,center);
                CEntMan.SpawnAttachedTo(north,center.Offset(Vector2.UnitY));
                var uid=CEntMan.SpawnAttachedTo(sign,center);
                CEntMan.System<SharedTransformSystem>().SetLocalRotation(uid,Angle.FromDegrees(degrees));
                var sprite=CEntMan.GetComponent<SpriteComponent>(uid);
                var scene=Client.System<CMU3DLiveSceneSystem>();
                Assert.That(scene.TryPaperPose(catalog,uid,sprite,model,out var pose),Is.True);
                var normal=new Vector2(MathF.Sin(pose.FrontYaw),-MathF.Cos(pose.FrontYaw));
                Assert.That(Vector2.Distance(normal,-Vector2.UnitY),Is.LessThan(.00001f));
                var depth=Vector2.Dot(pose.SourcePosition,normal);
                Assert.That(pose.Rear-depth,Is.EqualTo(backingDepth).Within(.00001f));
                Assert.That(pose.Front-pose.Rear,Is.EqualTo(thickness).Within(.00001f));
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

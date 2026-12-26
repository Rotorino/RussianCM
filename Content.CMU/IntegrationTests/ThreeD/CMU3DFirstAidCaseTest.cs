using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Storage.Components;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DFirstAidCaseTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected=true, Dirty=true };

    [Test]
    public async Task OffsetKitNeedsVisibleSameGridBacking()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease=Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog=new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(),_=>null);
            var model=catalog.FirstAidWallCase(catalog.Resolve("CMFirstAidKitFilled")!.Value)!.Value.Model;
            var maps=CEntMan.System<SharedMapSystem>();
            var map=maps.CreateMap(out var mapId);
            try
            {
                var grid=maps.CreateGridEntity(mapId);
                var tile=new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                maps.SetTile(grid,new Vector2i(0,0),tile);
                maps.SetTile(grid,new Vector2i(0,1),tile);
                var center=new EntityCoordinates(grid.Owner,new Vector2(.5f,.5f));
                var kit=CEntMan.SpawnAttachedTo("CMFirstAidKitFilled",center);
                var scene=Client.System<CMU3DLiveSceneSystem>();
                var sprite=CEntMan.GetComponent<SpriteComponent>(kit);
                Client.System<SpriteSystem>().SetOffset((kit,sprite),new Vector2(0,.875f));
                Assert.That(scene.TryFirstAidCaseParts(kit,sprite,model,out var parts,out _),Is.True);
                Assert.That(scene.TryFirstAidWallPlacement(catalog,kit,model,parts,0,out _),Is.False);
                var wall=CEntMan.SpawnAttachedTo("CMWallSolaris",center.Offset(Vector2.UnitY));
                Assert.That(scene.TryFirstAidWallPlacement(catalog,kit,model,parts,0,out var offset),Is.True);
                Assert.That(offset.X,Is.EqualTo(0).Within(.00001f));
                Assert.That(offset.Y,Is.EqualTo(.522f).Within(.00001f));
                Client.System<SpriteSystem>().SetVisible((wall,CEntMan.GetComponent<SpriteComponent>(wall)),false);
                Assert.That(scene.TryFirstAidWallPlacement(catalog,kit,model,parts,0,out _),Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase("CMFirstAidKit", "CMU3DMapFirstAidCase", "firstaid")]
    [TestCase("CMFirstAidKitFilled", "CMU3DMapFirstAidCase", "firstaid")]
    [TestCase("CMBurnAidKitFilled", "CMU3DMapBurnAidCase", "firefirstaid")]
    [TestCase("CMToxinAidKit", "CMU3DMapToxinAidCase", "antitoxin")]
    [TestCase("CMToxinAidKitFilled", "CMU3DMapToxinAidCase", "antitoxin")]
    [TestCase("RMCRadiationAidKitFilled", "CMU3DMapRadiationAidCase", "purplefirstaid")]
    public async Task StorageLidFollowsTheBagVisualizer(string prototype, string modelId, string closedState)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease=Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var model=CProtoMan.Index<CMU3DModelPrototype>(modelId);
            var scene=Client.System<CMU3DLiveSceneSystem>();
            var appearance=Client.System<AppearanceSystem>();
            var uid=CEntMan.Spawn(prototype,MapCoordinates.Nullspace);
            try
            {
                var sprite=CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var state in new[] {SharedBagState.Closed,SharedBagState.Open,SharedBagState.Closed})
                {
                    appearance.SetData(uid,SharedBagOpenVisuals.BagState,state);
                    appearance.OnChangeData(uid,sprite);
                    Assert.That(scene.TryFirstAidCaseParts(uid,sprite,model,out _,out var key),Is.True);
                    Assert.That(key,Is.EqualTo(state==SharedBagState.Open ? "kit_empty:0" : closedState+":0"));
                }
                Client.System<SpriteSystem>().LayerSetColor((uid,sprite),"openLayer",Color.Red);
                Assert.That(scene.TryFirstAidCaseParts(uid,sprite,model,out _,out _),Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

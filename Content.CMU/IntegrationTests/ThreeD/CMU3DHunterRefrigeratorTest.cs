using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Gameplay;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Storage.Components;
using Content.Shared.Storage.EntitySystems;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterRefrigeratorTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [TestCase("huntership",72.5f,53.5f,3)]
    [TestCase("huntership_lower",50.5f,24.5f,2)]
    [TestCase("huntership_upper",32.5f,38.5f,1)]
    [TestCase("huntership_upper",57.5f,38.5f,1)]
    public Task FilledCabinetsFollowTheirOwnDoors(string save,float x,float y,int expected) =>
        CheckDoors(save,x,y,expected,false);

    [TestCase("huntership",72.5f,50.5f,2)]
    [TestCase("huntership_lower",70.5f,63.5f,1)]
    public Task EmptyCabinetsFollowTheirOwnDoors(string save,float x,float y,int expected) =>
        CheckDoors(save,x,y,expected,true);

    [TestCase("huntership_lower",52.5f,34f,4)]
    public Task DoubleCabinetsFollowTheirOwnDoors(string save,float x,float y,int expected) =>
        CheckDoors(save,x,y,expected,true,true);

    [TestCase("huntership",29.5f,58.5f,7)]
    public Task BurialCasesFollowTheirOwnDoors(string save,float x,float y,int expected) =>
        CheckDoors(save,x,y,expected,true,burial:true);

    private async Task CheckDoors(string save,float x,float y,int expected,bool empty,bool paired=false,bool burial=false)
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid root = default;
        CMU3DModelLibrary.Lease? library = null;
        var cases = new List<(EntityUid Uid,NetEntity Net,bool Raised)>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(new ResPath($"/Maps/CMU14/Ships/HunterShip/{save}.yml"),
                    out var map,out _,DeserializationOptions.Default with { InitializeMaps = true }));
                root = map!.Value.Owner;
                var entities = SEntMan.AllEntityQueryEnumerator<EntityStorageComponent,TransformComponent,MetaDataComponent>();
                EntityUid grid = default;
                while (entities.MoveNext(out var uid,out var storage,out var transform,out var meta))
                {
                    if (transform.MapUid != root || Vector2.Distance(transform.LocalPosition,new Vector2(x,y))>5 ||
                        meta.EntityPrototype?.ID is not { } id)
                        continue;
                    if (burial)
                    {
                        if (id != "CMUHunterShipPlacedObjStructureClosetCoffinPredatorPredCoffinSouthOffset0x5")
                            continue;
                        Assert.That(storage.Open,Is.False);
                        cases.Add((uid,SEntMan.GetNetEntity(uid),transform.LocalPosition.Y is > 55.5f and < 61.5f));
                        grid = transform.ParentUid;
                        continue;
                    }
                    if (empty)
                    {
                        if (paired ? id != "CMUHunterShipPlacedCMLockerFridgeClosedSouth" :
                            id is not ("CMUHunterShipPlacedCMLockerFridgeFridge1South" or
                            "CMUHunterShipPlacedCMLockerFridgeClosedSouthVariant02"))
                            continue;
                        Assert.That(storage.Open,Is.False);
                        Assert.That(storage.Contents.ContainedEntities,Is.Empty);
                        cases.Add((uid,SEntMan.GetNetEntity(uid),save=="huntership"));
                        grid = transform.ParentUid;
                        continue;
                    }
                    (string Id,int Count)[]? wanted = id switch
                    {
                        "CMUHunterShipMeatLockerDrinkSoyMilkCartonx11FoodPieXenox2FoodTomatox6" =>
                            [("DrinkSoyMilkCarton",11),("FoodPieXeno",2),("FoodTomato",6)],
                        "CMUHunterShipMeatLockerFoodBreadMeatXenoSlicex5FoodMeatTomatox5" =>
                            [("FoodBreadMeatXenoSlice",5),("FoodMeatTomato",5)],
                        "CMUHunterShipYautjaGroceryFridgeFoodBreadMeatXenox8" => [("FoodBreadMeatXeno",8)],
                        "CMUHunterShipMeatLockerFoodMeatx16" => [("FoodMeat",16)],
                        "CMUHunterShipYautjaGroceryFridgeFoodBreadMeatXenox2FoodMeatx5FoodPieXenox2" =>
                            [("FoodBreadMeatXeno",2),("FoodMeat",5),("FoodPieXeno",2)],
                        _ => null,
                    };
                    if (wanted == null)
                        continue;
                    var contents = storage.Contents.ContainedEntities.Select(e => SEntMan.GetComponent<MetaDataComponent>(e).EntityPrototype?.ID).ToList();
                    foreach (var (item,amount) in wanted)
                        Assert.That(contents.Count(v => v==item),Is.EqualTo(amount),id);
                    Assert.That(storage.Open,Is.False);
                    cases.Add((uid,SEntMan.GetNetEntity(uid),id=="CMUHunterShipYautjaGroceryFridgeFoodBreadMeatXenox8"));
                    grid = transform.ParentUid;
                }
                Assert.That(cases.Count,Is.EqualTo(expected));
                Server.PlayerMan.SetAttachedEntity(session, SSpawnAtPosition("MobHuman",new EntityCoordinates(grid,new Vector2(burial ? x+1 : x,y-1))));
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await Client.WaitPost(() => library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld());
            foreach (var open in new bool?[] { null,true,false })
            {
                if (open is {} value)
                    await Server.WaitAssertion(() =>
                    {
                        var system = Server.System<SharedEntityStorageSystem>();
                        foreach (var (uid,_,_) in cases)
                        {
                            if (value)
                                system.OpenStorage(uid);
                            else
                                system.CloseStorage(uid);
                            Assert.That(SEntMan.GetComponent<EntityStorageComponent>(uid).Open,Is.EqualTo(value));
                        }
                    });
                await RunTicksSync(12);
                await Pair.RunUntilSynced();
                await Client.WaitAssertion(() =>
                {
                    CMU3DHunterMortuaryTest.FinishViewportRefresh(Client.System<CMU3DLiveSceneSystem>());
                    var view = (CMU3DSceneControl)Client.ResolveDependency<IEyeManager>().MainViewport!;
                    var snapshot = CMU3DLiveSceneTest.Snapshot(view);
                    foreach (var (_,net,raised) in cases)
                    {
                        var closet = empty && !raised;
                        var model = CProtoMan.Index<CMU3DModelPrototype>(burial ?
                            (raised ? "CMU3DHunterBurialCaseRaisedDeck" : "CMU3DHunterBurialCase") :
                            paired ? "CMU3DHunterStorageClosetDouble0x0RaisedDeck" :
                            closet ? "CMU3DHunterStorageClosetSingle0x0" :
                            raised ? "CMU3DHunterRefrigeratorRaisedDeck" : "CMU3DHunterRefrigerator");
                        var pose = burial ? (open==true ? "pred_coffin_open" : "pred_coffin") :
                            closet ? (open==true ? "open" : "closed") : (open==true ? "fridgeopen" : "fridge1");
                        var parts = model.SpriteStates[pose].Frames[0].Parts;
                        var boxes = snapshot.Where(b => b.Source==CEntMan.GetEntity(net)).ToArray();
                        Assert.That(boxes.Length,Is.EqualTo(parts.Count));
                        Assert.That(boxes.Min(b => b.Center.Z-b.HalfSize.Z),Is.EqualTo(paired || burial && raised ? .054f : raised ? .05f : 0f).Within(.00001f));
                    }
                });
            }
        }
        finally
        {
            await Client.WaitPost(() =>
            {
                Client.System<CMU3DLiveSceneSystem>().Close();
                library?.Dispose();
            });
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, previous));
            if (root.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(root);
        }
    }
}

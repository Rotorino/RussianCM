using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.VendingMachines;
using Content.Client.Wires.Visualizers;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DCigaretteVendorTest : GameTest
{
    [Test]
    public async Task HotFoodsCabinetAndBucketClearTheirNeighbors()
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
                maps.SetTile(grid,new Vector2i(0,0),tile);
                maps.SetTile(grid,new Vector2i(-1,0),tile);
                var center = new EntityCoordinates(grid.Owner,new Vector2(.5f,.5f));
                CEntMan.SpawnAttachedTo("RMCWallHybrisaEngi",new EntityCoordinates(grid.Owner,new Vector2(-.5f,.5f)));
                var wall = CEntMan.SpawnAttachedTo("RMCWallHybrisaEngi",center);
                var uid = CEntMan.SpawnAttachedTo("AU14CashVendorSnackMachine",center);
                var model = catalog.Resolve("AU14CashVendorSnackMachine")!.Value.Model;
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var yaw = scene.ApplianceYaw(uid,model,0);
                var shift = scene.BackWallMountOffset(uid,model,yaw,catalog:catalog);
                Assert.That(-shift.Y,Is.GreaterThan(.6f));
                Assert.That(MathF.Abs(shift.X),Is.LessThan(.00001f));
                var front = CMU3DLiveSceneSystem.RecessedCashVendor(model.Parts);
                Assert.That(front.Max(p => p.Max.Y)-front.Min(p => p.Min.Y),Is.LessThan(.05f));
                CEntMan.DeleteEntity(wall);
                Assert.That(scene.BackWallMountOffset(uid,model,yaw,catalog:catalog),Is.EqualTo(Vector2.Zero));
                var bucket = catalog.Resolve("RMCBucket")!.Value.Model;
                var delta = new Vector2(-.09394f,-.03496f);
                var offset = CMU3DLiveSceneSystem.CashVendorFloorPropOffset(bucket.Parts,0,model.Parts,0,delta);
                Assert.That(offset.Y,Is.LessThan(-.2f));
                Assert.That(CMU3DLiveSceneSystem.CashVendorFloorPropOffset(bucket.Parts,0,model.Parts,0,delta+offset),
                    Is.EqualTo(Vector2.Zero));
                foreach (var (source, savedDelta) in new[] {
                    ("CMMop", new Vector2(.05553f,-.14027f)), ("CMWetSign", new Vector2(-.25432f,-.037f)) })
                {
                    var janitorial = catalog.Resolve(source)!.Value.Model;
                    var clearance = CMU3DLiveSceneSystem.CashVendorFloorPropOffset(janitorial.Parts,0,front,0,savedDelta);
                    Assert.That(clearance.Y, Is.LessThan(0));
                    Assert.That(CMU3DLiveSceneSystem.CashVendorFloorPropOffset(janitorial.Parts,0,front,0,savedDelta+clearance),
                        Is.EqualTo(Vector2.Zero));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase("RMCVendorCigsFree","Brown",true)]
    [TestCase("RMCVendorCigsElectro","Electro",false)]
    [TestCase("RMCVendorCigsWeYa","WeYa",false)]
    [TestCase("RMCVendorCigsSPP","Komandir",true)]
    [TestCase("AU14CashVendorCigarettes","Brown",false)]
    [TestCase("CMUCashVendorCigsElectro","Electro",false)]
    [TestCase("AU14CashVendorSnackMachine","Snack",false)]
    public async Task CabinetDisplayAndServicePanel(string prototype, string family, bool paintedPanel)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var model = CProtoMan.Index<CMU3DModelPrototype>(family == "Snack"
                ? "CMU3DMapCashSnackVendor" : "CMU3DMapCigaretteVendor"+family);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var uid = CEntMan.Spawn(prototype,MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                if (prototype.Contains("Cash",StringComparison.Ordinal))
                {
                    Assert.That(scene.TryCigaretteVendorParts(uid,sprite,model,out _,out var key),Is.True);
                    Assert.That(key,Is.EqualTo("normal-unshaded:0"));
                    sprites.LayerSetVisible((uid,sprite),1,false);
                    Assert.That(scene.TryCigaretteVendorParts(uid,sprite,model,out var dark,out key),Is.True);
                    Assert.That(key,Is.EqualTo("off:0"));
                    Assert.That(dark.Any(part => part.Unshaded),Is.False);
                }
                else
                {
                    foreach (var state in new[] {"off","broken","normal-unshaded"})
                    foreach (var panel in new[] {false,true})
                    {
                        sprites.LayerSetRsiState((uid,sprite),VendingMachineVisualLayers.Base,state=="broken" ? "broken" : "off");
                        sprites.LayerSetRsiState((uid,sprite),VendingMachineVisualLayers.BaseUnshaded,"normal-unshaded");
                        sprites.LayerSetVisible((uid,sprite),VendingMachineVisualLayers.BaseUnshaded,state=="normal-unshaded");
                        sprites.LayerSetVisible((uid,sprite),WiresVisualLayers.MaintenancePanel,panel);
                        Assert.That(scene.TryCigaretteVendorParts(uid,sprite,model,out var parts,out var key),Is.True);
                        Assert.That(key,Is.EqualTo(state+":0"+(panel && paintedPanel ? ":panel" : "")));
                        Assert.That(parts.Any(p=>p.Unshaded),Is.EqualTo(state=="normal-unshaded"));
                    }
                }
                sprites.LayerSetColor((uid,sprite),0,Color.Red);
                Assert.That(scene.TryCigaretteVendorParts(uid,sprite,model,out _,out _),Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

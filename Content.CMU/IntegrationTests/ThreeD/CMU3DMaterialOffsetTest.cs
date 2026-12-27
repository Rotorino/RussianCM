using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DMaterialOffsetTest : GameTest
{
    [Test]
    public async Task BosenmoriRollRestsOnItsSameGridCrown()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var maps = Client.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var wallModel = CProtoMan.Index<CMU3DModelPrototype>("CMU3DShivaFabStructuralWall");
                var south = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapKevlonRollSouth");
                var north = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapKevlonRollNorth");
                var tile = new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                foreach (var cell in new[] { new Vector2i(-1,0), new Vector2i(-1,1), new Vector2i(0,1) })
                {
                    maps.SetTile(grid, cell, tile);
                    var pos = new Vector2(cell.X+.5f, cell.Y+.5f);
                    var wall = CEntMan.SpawnAttachedTo("RCMWallShivaFab", new EntityCoordinates(grid.Owner,pos));
                    scene.CollectWallCrown(wall,wallModel.ID,pos,0,wallModel.Parts);
                }
                maps.SetTile(grid, Vector2i.Zero, tile);
                var pivot = new Vector2(.5f);
                var item = CEntMan.SpawnAttachedTo("CMSheetPlasteel1", new EntityCoordinates(grid.Owner,pivot));
                Assert.That(scene.WallCrownHeight(item,south,pivot+new Vector2(-.25f,.53125f),0),
                    Is.EqualTo(2.802f).Within(.00001f));
                Assert.That(scene.WallCrownHeight(item,north,pivot+new Vector2(-.09375f,-.1875f),0),Is.Zero);
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase(0, -.25f, .53125f, 0)]
    [TestCase(180, .09375f, .1875f, 1)]
    public async Task SheetRollUsesVisibleDirectionAndOffset(int degrees,float x,float y,int direction)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(),_=>null);
            const string prototype = "CMSheetPlasteel1";
            var uid = CEntMan.Spawn(prototype,MapCoordinates.Nullspace);
            try
            {
                var stack = catalog.Resolve(prototype);
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var sprites = Client.System<SpriteSystem>();
                Assert.That(catalog.KevlonRoll(stack,prototype,sprite),Is.EqualTo(stack));
                sprites.LayerSetRsi((uid,sprite),0,new Robust.Shared.Utility.ResPath(CMU3DSceneCatalog.RollRsi),"kevlon_roll");
                Assert.That(sprites.TryGetLayer((uid,sprite),0,out var layer,false),Is.True);
                sprites.SetBaseRsi((uid,sprite),layer!.ActualRsi);
                sprites.SetOffset((uid,sprite),new Vector2(x,y));
                var yaw = (float)Angle.FromDegrees(degrees).Theta;
                var roll = catalog.WithDirection(catalog.KevlonRoll(stack,prototype,sprite),yaw)!.Value.Model;
                Assert.That(roll.ReferenceDirection,Is.EqualTo(direction));
                var scene = Client.System<CMU3DLiveSceneSystem>();
                Assert.That(scene.TryPlacedMaterialOffset(uid,sprite,roll,yaw,out var shift),Is.True);
                Assert.That(Vector2.Distance(shift,degrees==0 ? new Vector2(x,y) : new Vector2(-x,-y)),Is.LessThan(.00001f));
                Assert.That(scene.TrySpriteParts(sprite,roll,out _,out var key,true),Is.True);
                Assert.That(key,Is.EqualTo("kevlon_roll:0"));
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [Test]
    public Task RotatedPlankContactUsesTranslatedPivot() =>
        CheckRotatedContact("RMCPlankWood10","CMU3DMapPlankSingles");

    [TestCase("RMCCondimentSmallPepper","CMU3DMapCondimentPepper")]
    [TestCase("RMCCondimentSmallSalt","CMU3DMapCondimentSalt")]
    public Task RotatedShakerContactUsesTranslatedPivot(string prototype,string modelId) =>
        CheckRotatedContact(prototype,modelId);

    [TestCase("RMCTablePartTan","CMU3DMapFurnitureKitTan")]
    [TestCase("RMCMaskKutjevoRespirator","CMU3DMapRMCMaskKutjevoRespirator")]
    [TestCase("RMCBriefcase","CMU3DMapRMCBriefcase")]
    [TestCase("RMCDiamondOre1","CMU3DMapRMCDiamondOre1")]
    [TestCase("RMCBinocularsCiv","CMU3DUtilityRMCBinocularsCivCloud")]
    [TestCase("RMCBinocularsPVE","CMU3DMapFieldMonocular")]
    [TestCase("CMPen","CMU3DPen")]
    [TestCase("CMPenClicky","CMU3DCMPenClickyInheritedMiscCloud")]
    [TestCase("RMCBasePropCasing11","CMU3DMapSpentCaseProp11")]
    public Task RotatedLoosePropUsesTranslatedPivot(string prototype,string modelId) =>
        CheckRotatedContact(prototype,modelId);

    [Test]
    public async Task OffsetGlassFootCatchesTheTableEdge()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease=Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var model=CProtoMan.Index<CMU3DModelPrototype>("CMU3DRMCDrinkGlass");
            var uid=CEntMan.Spawn("RMCDrinkGlass",MapCoordinates.Nullspace);
            try
            {
                var sprite=CEntMan.GetComponent<SpriteComponent>(uid);
                var scene=Client.System<CMU3DLiveSceneSystem>();
                Assert.That(scene.TrySolutionGlassParts(uid,sprite,model,0,out _,out var original,out _),Is.True);
                Client.System<SpriteSystem>().SetOffset((uid,sprite),new Vector2(.09375f,.53125f));
                const float yaw=MathF.PI/2;
                Assert.That(scene.TrySolutionGlassParts(uid,sprite,model,yaw,out var parts,out var pose,out var shift),Is.True);
                Assert.That(pose,Is.EqualTo(original));
                Assert.That(Vector2.Distance(shift,new Vector2(-.53125f,.09375f)),Is.LessThan(1e-6f));
                var table=new CMU3DSceneSurface(EntityUid.Invalid,Vector2.Zero,yaw,
                    new Vector3(0,0,.849f),new Vector3(.34375f,.46875f,.86f));
                Assert.That(CMU3DScenePlacement.Offset(model,uid,shift,[table],yaw,glassParts:parts),
                    Is.EqualTo(.862f).Within(1e-6f));
                Assert.That(CMU3DScenePlacement.Offset(model,uid,shift-new Vector2(.125f,0),[table],yaw,glassParts:parts),Is.Zero);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    private async Task CheckRotatedContact(string prototype,string modelId)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var item = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                var sprite = CEntMan.GetComponent<SpriteComponent>(item);
                Client.System<SpriteSystem>().SetOffset((item, sprite), new Vector2(.125f, .46875f));
                var yaw = MathF.PI / 2;
                Assert.That(Client.System<CMU3DLiveSceneSystem>().TryPlacedMaterialOffset(item, sprite,
                    model, yaw, out var offset), Is.True);
                var center = new Vector2(-.46875f, .125f);
                Assert.That(Vector2.Distance(center, offset), Is.LessThan(1e-6f));
                var support = new CMU3DSceneSurface(EntityUid.Invalid, center, 0,
                    new Vector3(-.05f, -.05f, .5f), new Vector3(.05f, .05f, .75f));
                Assert.That(CMU3DScenePlacement.Offset(model, item, offset, [support], yaw), Is.EqualTo(.752f).Within(1e-5f));
                Assert.That(CMU3DScenePlacement.Offset(model, item, Vector2.Zero, [support], yaw), Is.Zero);
            }
            finally
            {
                CEntMan.DeleteEntity(item);
            }
        });
    }
}

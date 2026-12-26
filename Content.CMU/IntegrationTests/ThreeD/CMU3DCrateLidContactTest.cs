using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Storage.Visualizers;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DCrateLidContactTest : GameTest
{
    [TestCase(0f, 0f)]
    [TestCase(-.095272f, .104179f)]
    public async Task ShivaLooseSnowCoatsStackAtTheirSavedPivots(float dx, float dy)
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
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DRMCCoatSnowSurvivorWorldCloud");
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.BeginSheetContacts();
                EntityUid Coat(Vector2 position)
                {
                    var uid = CEntMan.SpawnAttachedTo("RMCCoatSnow", new EntityCoordinates(grid.Owner, position));
                    scene.CollectSheetContact(uid, CEntMan.GetComponent<SpriteComponent>(uid), model, position, 0, model.Parts);
                    offsets[uid] = new(0, 0, .862f);
                    return uid;
                }

                var first = Coat(new Vector2(.5f));
                var second = Coat(new Vector2(.5f + dx, .5f + dy));
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[dy == 0 ? first : second].Z, Is.EqualTo(.862f).Within(.00001f));
                Assert.That(offsets[dy == 0 ? second : first].Z, Is.EqualTo(.930f).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase(false)]
    [TestCase(true)]
    public async Task ReleasedPlantBagsFollowFlightToolOrder(bool firstBagArrivesBeforeTools)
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
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.BeginSheetContacts();
                EntityUid Register(string prototype, string modelId, float initialHeight)
                {
                    var uid = CEntMan.SpawnAttachedTo(prototype, pivot);
                    var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    IReadOnlyList<CMU3DModelPart> parts = model.Parts;
                    if (prototype == "RMCStoragePlantBag")
                    {
                        Assert.That(scene.TrySpriteParts(sprite, model, out var resolved, out _), Is.True);
                        parts = resolved!;
                    }
                    scene.CollectSheetContact(uid, sprite, model, pivot.Position, 0, parts);
                    offsets[uid] = new(0, 0, initialHeight);
                    return uid;
                }
                EntityUid Bag() => Register("RMCStoragePlantBag", "CMU3DMapPlantBag", .627f);
                var bag = firstBagArrivesBeforeTools ? Bag() : (EntityUid?)null;
                var clippers = Register("HydroponicsToolClippers", "CMU3DHandHydroponicsToolClippersCloud", .604063f);
                var bucket = Register("RMCBucket", "CMU3DHandRMCBucketCloud", .619f);
                bag ??= Bag();
                var duplicate = firstBagArrivesBeforeTools ? (EntityUid?)null : Bag();
                var hatchet = Register("RMCToolHatchet", "CMU3DLooseHatchet", .627f);
                duplicate ??= Bag();
                scene.PlaceSheetPiles(offsets);
                if (firstBagArrivesBeforeTools)
                {
                    Assert.That(offsets[bag.Value].Z, Is.LessThan(offsets[clippers].Z));
                    Assert.That(offsets[bag.Value].Z, Is.LessThan(offsets[bucket].Z));
                    Assert.That(offsets[duplicate.Value].Z, Is.GreaterThan(offsets[hatchet].Z));
                }
                else
                {
                    Assert.That(offsets[clippers].Z, Is.EqualTo(.604063f));
                    Assert.That(offsets[bag.Value].Z, Is.GreaterThan(offsets[bucket].Z));
                    Assert.That(offsets[duplicate.Value].Z - offsets[bag.Value].Z, Is.EqualTo(.184f).Within(.00001f));
                    Assert.That(offsets[hatchet].Z, Is.GreaterThan(offsets[duplicate.Value].Z));
                }
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase("CMVentScrubber", "CMU3DMapAirScrubber", "CMMachineFrameDestroyed", "CMU3DMapCMMachineFrameDestroyed", .157f)]
    [TestCase("DecorFloorPallet", "CMU3DTimberPallet", "RMCComputerFrameUnfinished", "CMU3DMapRMCComputerFrameUnfinished", .1535f)]
    [TestCase("CMCatwalkShiva", "CMU3DInheritedStructureCMCatwalkShivaCloud", "RMCAirScrubberPortable", "CMU3DMapRMCAirScrubberPortable", .032f)]
    [TestCase("CMCatwalkPrison", "CMU3DPrisonCatwalk", "AU14BuildBarrelYellow", "CMU3DRMCBarrelYellow", .022f)]
    [TestCase("RMCTablePrisonBeige", "CMU3DInheritedStructureRMCTablePrisonBeigeCloud", "RMCTelevision", "CMU3DBlueSignalCRTTVWest", .866f)]
    public async Task MachineFrameRestsOnItsFloorFixture(string floor, string floorModel, string frame,
        string frameModel, float expected)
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
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                scene.BeginSheetContacts();
                EntityUid Register(string prototype, string modelId, float yaw)
                {
                    var uid = CEntMan.SpawnAttachedTo(prototype, pivot);
                    var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                    scene.CollectSheetContact(uid, CEntMan.GetComponent<SpriteComponent>(uid), model,
                        pivot.Position, yaw, model.Parts);
                    return uid;
                }
                Register(floor, floorModel, floor switch
                {
                    "DecorFloorPallet" => MathF.PI,
                    "CMVentScrubber" => MathF.PI / 2,
                    _ => 0f,
                });
                var machine = Register(frame, frameModel, 0);
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[machine].Z, Is.EqualTo(expected).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public Task BarkersPenRestsOnDeskPhone() =>
        CheckLoosePair("RMCRotaryPhone", "CMU3DRotaryPhone", "CMPen", "CMU3DPen", .862f, 1.049f);

    [Test]
    public Task CorsatLightReplacerRestsOnMixedLightBox() =>
        CheckLoosePair("RMCBoxLightsMixed", "CMU3DMapRMCBoxLightsMixed", "RMCLightReplacer",
            "CMU3DEmptyLightReplacerCloud", .95f, 1.3895f);

    [Test]
    public Task LV624LightReplacerClearsTheBatBarrel() =>
        CheckLoosePair("RMCBaseballBatMetal", "CMU3DFieldRMCBaseballBatMetalCloud", "RMCLightReplacer",
            "CMU3DEmptyLightReplacerCloud", 0f, .136f);

    [Test]
    public async Task LV624LightReplacerLiesUnderCoLocatedFoam()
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
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                var bat = CEntMan.SpawnAttachedTo("RMCBaseballBatMetal", pivot);
                var tool = CEntMan.SpawnAttachedTo("RMCLightReplacer", pivot);
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DEmptyLightReplacerCloud");
                var resting = CProtoMan.Index<CMU3DModelPrototype>(model.ID + "Resting");
                var foam = CEntMan.SpawnAttachedTo("RMCFoamedAluminiumMetal", pivot);
                Assert.That(scene.LightReplacerParts(tool, model, model.Parts), Is.SameAs(resting.Parts));
                var batModel = CProtoMan.Index<CMU3DModelPrototype>("CMU3DFieldRMCBaseballBatMetalCloud");
                scene.BeginSheetContacts();
                scene.CollectSheetContact(bat, CEntMan.GetComponent<SpriteComponent>(bat), batModel,
                    pivot.Position, 0, batModel.Parts);
                scene.CollectSheetContact(tool, CEntMan.GetComponent<SpriteComponent>(tool), model,
                    pivot.Position, 0, resting.Parts);
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[tool].Z, Is.EqualTo(.131125f).Within(.00001f));
                CEntMan.DeleteEntity(foam);
                Assert.That(scene.LightReplacerParts(tool, model, model.Parts), Is.SameAs(model.Parts));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task FiveLightReplacersStackInClientOrder()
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
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DEmptyLightReplacerCloud");
                var tools = new List<EntityUid>();
                var counts = new Dictionary<(EntityUid, Vector2), int>();
                for (var i = 0; i < 5; i++)
                {
                    var uid = CEntMan.SpawnAttachedTo("RMCSprayBottleSpaceCleaner", pivot);
                    CMU3DLiveSceneSystem.CountLightReplacer("RMCSprayBottleSpaceCleaner",
                        CEntMan.GetComponent<TransformComponent>(uid), counts);
                    tools.Add(uid);
                }
                scene.BeginSheetContacts();
                for (var i = tools.Count - 1; i >= 0; i--)
                {
                    var uid = tools[i];
                    var parts = scene.LightReplacerParts(uid, model, model.Parts, counts);
                    scene.CollectSheetContact(uid, CEntMan.GetComponent<SpriteComponent>(uid), model, pivot.Position, 0, parts);
                }
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.PlaceSheetPiles(offsets);
                tools.Sort();
                for (var i = 0; i < tools.Count; i++)
                    Assert.That(offsets[tools[i]].Z, Is.EqualTo(i * .168f).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    private async Task CheckLoosePair(string lowerPrototype, string lowerModel, string upperPrototype,
        string upperModel, float startHeight, float upperHeight)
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
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                maps.SetTile(grid, Vector2i.Zero, new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.BeginSheetContacts();
                EntityUid Register(string prototype, string modelId)
                {
                    var uid = CEntMan.SpawnAttachedTo(prototype, pivot);
                    var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    scene.CollectSheetContact(uid, sprite, model, pivot.Position, 0, model.Parts);
                    offsets[uid] = new(0, 0, startHeight);
                    return uid;
                }
                var lower = Register(lowerPrototype, lowerModel);
                var upper = Register(upperPrototype, upperModel);
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[lower].Z, Is.EqualTo(startHeight).Within(.00001f));
                Assert.That(offsets[upper].Z, Is.EqualTo(upperHeight).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task SolarisDeskPhoneClearsRotatedTableFinish()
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
                scene.BeginSheetContacts();
                EntityUid Register(string prototype, string modelId, Vector2 position, float yaw)
                {
                    var uid = CEntMan.SpawnAttachedTo(prototype, new EntityCoordinates(grid.Owner, position));
                    var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    scene.CollectSheetContact(uid, sprite, model, position, yaw, model.Parts);
                    return uid;
                }
                Register("CMTable", "CMU3DSteelTable", new(.5f, .5f), -MathF.PI / 2);
                var phone = Register("RMCRotaryPhone", "CMU3DRotaryPhone", new(.52225f, .50196f), 0);
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[phone].Z, Is.EqualTo(.867f).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task SorokyneMaskAndWebbingFollowTheirStockOrder()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var maps = Client.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                maps.SetTile(grid, Vector2i.Zero, new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                scene.BeginSheetContacts();
                EntityUid Register(string prototype)
                {
                    var uid = CEntMan.SpawnAttachedTo(prototype, pivot);
                    var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMap"+prototype);
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    scene.CollectSheetContact(uid, sprite, model, pivot.Position, 0, model.Parts);
                    return uid;
                }
                var mask = Register("RMCMaskGasSPP");
                var webbing = Register("RMCOuterClothingExternalWebbingBrown");
                var offsets = new Dictionary<EntityUid, Vector3>
                {
                    [mask] = new(0, 0, .95f),
                    [webbing] = new(0, 0, .95f),
                };
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[mask].Z, Is.EqualTo(.95f).Within(.00001f));
                Assert.That(offsets[webbing].Z, Is.EqualTo(1.100f).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task HybrisaMopRestsOnTheMixedLightCarton()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var maps = Client.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                maps.SetTile(grid,Vector2i.Zero,new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
                scene.BeginSheetContacts();
                EntityUid Register(string prototype, string modelId, Vector2 position)
                {
                    var uid = CEntMan.SpawnAttachedTo(prototype,new EntityCoordinates(grid.Owner,position));
                    var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    scene.CollectSheetContact(uid,sprite,model,position,0,model.Parts);
                    return uid;
                }
                var carton = Register("RMCBoxLightsMixed","CMU3DMapRMCBoxLightsMixed",new(.53799f,.607353f));
                var mop = Register("CMMop","CMU3DJanitorialMop",new(.348747f,.248592f));
                var offsets = new Dictionary<EntityUid,Vector3>();
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[carton].Z,Is.Zero);
                Assert.That(offsets[mop].Z,Is.EqualTo(.3915f).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase("RMCCrateBase", .743f)]
    [TestCase("CMRack", .948f)]
    [TestCase("Rack", .770f)]
    public async Task SheetPileRespectsSourceOrderAndRaisedTrim(string furniture, float deck)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var maps = CEntMan.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                maps.SetTile(grid, Vector2i.Zero, new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
                var origin = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                scene.BeginSheetContacts();
                EntityUid Register(string proto, Vector2 offset)
                {
                    var uid = CEntMan.SpawnAttachedTo(proto, origin.Offset(offset));
                    var model = catalog.Resolve(proto)!.Value.Model;
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    IReadOnlyList<CMU3DModelPart> parts = model.Parts;
                    if (model.SpriteStates.Count > 0)
                        Assert.That(scene.TrySpriteParts(sprite, model, out parts, out _), Is.True);
                    scene.CollectSheetContact(uid, sprite, model, origin.Position+offset, 0, parts);
                    return uid;
                }
                Register(furniture, Vector2.Zero);
                var front = Register("CMSheetPlasteel1", new Vector2(.10f,-.10f));
                var rear = Register("CMSheetMetal1", new Vector2(.10f,.02f));
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[rear].Z, Is.GreaterThanOrEqualTo(deck));
                Assert.That(offsets[front].Z, Is.GreaterThan(offsets[rear].Z+.019f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase("CMDrinkCanMountainWind", -.23793f, -.54690f)]
    [TestCase("FoodBoxPizzaFilled", -.009056f, .233686f)]
    [TestCase("CMSheetPlasteel1", 0f, 0f)]
    [TestCase("RMCSheetAluminum1", .03f, -.04f)]
    public async Task LooseItemFollowsResolvedLid(string item, float dx, float dy)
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
                maps.SetTile(grid, Vector2i.Zero, tile);
                maps.SetTile(grid, new Vector2i(0,-1), tile);
                var origin = new Vector2(.5f);
                var delta = new Vector2(dx, dy);
                var coordinates = new EntityCoordinates(grid.Owner, origin);
                var crate = CEntMan.SpawnAttachedTo("RMCCratePlastic", coordinates);
                var loose = CEntMan.SpawnAttachedTo(item, coordinates.Offset(delta));
                var sprite = CEntMan.GetComponent<SpriteComponent>(crate);
                var itemSprite = CEntMan.GetComponent<SpriteComponent>(loose);
                var sprites = Client.System<SpriteSystem>();
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var model = catalog.Resolve("RMCCratePlastic")!.Value.Model;
                var prop = catalog.Resolve(item)!.Value.Model;
                IReadOnlyList<CMU3DModelPart> itemParts = prop.Parts;
                if (prop.SpriteStates.Count > 0)
                    Assert.That(scene.TrySpriteParts(itemSprite, prop, out itemParts, out _), Is.True);
                Assert.That(scene.CrateForeground(loose, itemSprite), Is.True);
                foreach (var state in new[] { "closed", "open", "closed" })
                {
                    sprites.LayerSetRsiState((crate,sprite), StorageVisualLayers.Door, state);
                    Assert.That(scene.TryWoodenCabinet(crate, sprite, model, out var parts, out _), Is.True);
                    scene.BeginCrateContacts();
                    scene.CollectCrateContact(crate, sprite, model, origin, 0, parts, true);
                    scene.CollectCrateContact(loose, itemSprite, prop, origin+delta, 0, itemParts, true);
                    var offsets = new Dictionary<EntityUid, Vector3>();
                    scene.PlaceCrateItems(offsets);
                    Assert.That(offsets.ContainsKey(loose), Is.EqualTo(state == "closed"));
                    var lid = CMU3DLiveSceneSystem.ClosedLid(crate, origin, 0, parts);
                    if (state == "open")
                    {
                        Assert.That(lid, Is.Null);
                        continue;
                    }
                    Assert.That(lid, Is.Not.Null);
                    Assert.That(CMU3DLiveSceneSystem.CrateLidHeight(itemParts, origin+delta, 0, lid!.Value), Is.GreaterThan(0));
                    Assert.That(CMU3DLiveSceneSystem.CrateLidHeight(itemParts, origin+Vector2.UnitX*2, 0, lid.Value), Is.Zero);
                }
                sprites.SetDrawDepth((loose,itemSprite), (int)Content.Shared.DrawDepth.DrawDepth.FloorObjects);
                Assert.That(scene.CrateForeground(loose, itemSprite), Is.False);
            }
            finally
            {
                Client.System<CMU3DLiveSceneSystem>().BeginCrateContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }
}

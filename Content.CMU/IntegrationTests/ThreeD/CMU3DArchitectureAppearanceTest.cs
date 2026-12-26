using System.Linq;
using System.Numerics;
using Content.Shared.Buckle;
using Content.Shared.Buckle.Components;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.Barricade.Components;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Light;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DArchitectureAppearanceTest : GameTest
{
    [Test]
    public async Task MohawkBulkheadControlsFollowTheVisibleSwitchFace()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray();
            var catalog = new CMU3DSceneCatalog(models, _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var owners = models.Where(m => m.ID.StartsWith("CMU3DSwitchCMUMohawk")).SelectMany(m => m.SourcePrototypes).ToArray();
            Assert.That(owners, Has.Length.EqualTo(16));
            foreach (var source in owners)
            {
                var uid = CEntMan.Spawn(source, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var layer = sprite.AllLayers.Single(l => l.Visible);
                    foreach (var turn in new[] { 0, 1, 2, 3 })
                    {
                        var yaw = turn * MathF.PI / 2;
                        var match = catalog.WithDirection(catalog.Resolve(source), yaw);
                        Assert.That(match?.Exact, Is.True, source);
                        var pose = match!.Value.Model;
                        Assert.That(pose.SourceSpriteOffset, Is.EqualTo(sprite.Offset), source);
                        Assert.That(pose.ReferenceState, Is.EqualTo(layer.RsiState.Name), source);
                        Assert.That(scene.TrySpriteParts(sprite, pose, out var parts, out _), Is.True, source);
                        Assert.That(parts, Is.SameAs(pose.SpriteStates[pose.ReferenceState!].Frames.Single().Parts));
                        var direction = pose.SourceDirections == 4 ? new[] { 0, 2, 1, 3 }[turn] : 0;
                        Assert.That(pose.ReferenceDirection ?? 0, Is.EqualTo(direction), source);
                    }
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [Test]
    public async Task MohawkTubeGeometryFollowsTheStockPoweredLayer()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var all = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray();
            var catalog = new CMU3DSceneCatalog(all, _ => null);
            var owners = all.Where(m => m.ID.StartsWith("CMU3DMohawkTube")).SelectMany(m => m.SourcePrototypes).ToArray();
            Assert.That(owners, Has.Length.EqualTo(14));
            foreach (var source in owners)
            {
                var uid = CEntMan.Spawn(source, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var model = catalog.Resolve(source)!.Value.Model;
                    Assert.That(model.GroundOffset, Is.EqualTo(new System.Numerics.Vector2(sprite.Offset.X, 0)), source);
                    foreach (var (state, suffix) in new[] { (PoweredLightState.Empty,"-empty"), (PoweredLightState.On,"1"),
                                 (PoweredLightState.Off,"0"), (PoweredLightState.Broken,"-broken"), (PoweredLightState.Burned,"-burned") })
                    {
                        appearance.SetData(uid, PoweredLightVisuals.BulbState,state);
                        appearance.FrameUpdate(.016f);
                        var key = model.ReferenceState![..^1] + suffix;
                        for (var turn = 0; turn < 4; turn++)
                        {
                            var pose = catalog.WithDirection(catalog.Resolve(source),turn*MathF.PI/2)!.Value.Model;
                            Assert.That(scene.TrySpriteParts(sprite,pose,out var parts,out _), Is.True, source + " " + key);
                            Assert.That(parts, Is.SameAs(pose.SpriteStates[key].Frames.Single().Parts), source);
                        }
                    }
                }
                finally { CEntMan.DeleteEntity(uid); }
            }
        });
    }

    [Test]
    public async Task MohawkSeatsRenderOneLayerAndFollowStrapAppearance()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(m => m.ID.StartsWith("CMU3DMohawkSeat") || m.ID.StartsWith("CMU3DMohawkCabinSeat")).ToArray();
            Assert.That(models.Length, Is.EqualTo(64));
            Assert.That(models.Sum(m => m.SourcePrototypes.Length), Is.EqualTo(54));
            foreach (var model in models)
            foreach (var source in model.SourcePrototypes)
            {
                var uid = CEntMan.Spawn(source, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var seat = CEntMan.GetComponent<Content.Shared.CMU14.Dropship.MultiDeck.MohawkSeatComponent>(uid);
                    Assert.That(sprite.Offset, Is.EqualTo(seat.VisualOffset), source);
                    Assert.That(model.SourceSpriteOffset, Is.EqualTo(sprite.Offset), source);
                    Assert.That(model.RotateGroundOffset, Is.True, source);
                    foreach (var occupied in new[]{false,true,false})
                    {
                        appearance.SetData(uid, Content.Shared.Buckle.Components.StrapVisuals.State, occupied);
                        appearance.FrameUpdate(.016f);
                        var visible = sprite.AllLayers.Where(l => l.Visible).ToArray();
                        Assert.That(visible.Length, Is.EqualTo(1), source);
                        var state = occupied && model.ReferenceState == "passenger_chair"
                            ? "passenger_chair_buckled" : model.ReferenceState!;
                        foreach (var turn in new[]{0,1,2,3})
                        {
                            var facing = catalog.WithDirection(catalog.Resolve(source),turn*MathF.PI/2);
                            if (state == "command_chair" && turn % 2 == 0)
                            {
                                Assert.That(facing, Is.Null, source);
                                continue;
                            }
                            Assert.That(facing, Is.Not.Null, source);
                            var pose = facing!.Value.Model;
                            Assert.That(scene.TrySpriteParts(sprite,pose,out var parts,out _), Is.True, source);
                            Assert.That(parts, Is.SameAs(pose.SpriteStates[state].Frames.Single().Parts), source);
                        }
                    }
                }
                finally { CEntMan.DeleteEntity(uid); }
            }
        });
    }

    [Test]
    public async Task MohawkBuckledRidersFollowTheirPhysicalCabinMount()
    {
        var map = await Pair.CreateTestMap();
        var riders = new NetEntity[2];
        var seats = new NetEntity[2];
        var names = new[] {"CMUMohawkOmahaNavyOmahaPassenger0bd6b0d17d","CMUMohawkOmahaNavyOmahaPassenger735764f85c"};
        await Server.WaitAssertion(() =>
        {
            for (var i=0;i<2;i++)
            {
                var seat = SEntMan.SpawnAttachedTo(names[i],map.GridCoords);
                var rider = SEntMan.SpawnAttachedTo("CMMobHuman",map.GridCoords);
                if (i==0)
                    Server.PlayerMan.SetAttachedEntity(ServerSession!,rider);
                Assert.That(Server.System<SharedBuckleSystem>().TryBuckle(rider,rider,seat),Is.True);
                riders[i]=SEntMan.GetNetEntity(rider);
                seats[i]=SEntMan.GetNetEntity(seat);
            }
        });
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            using var lease=Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog=new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(),_=>null);
            var scene=Client.System<CMU3DLiveSceneSystem>();
            var transforms=Client.System<SharedTransformSystem>();
            var seatVisuals=Client.System<Content.Client.CMU14.Dropship.MultiDeck.MohawkSeatSystem>();
            seatVisuals.FrameUpdate(.016f);
            var positions=new Vector2[2];
            for (var i=0;i<2;i++)
            {
                var seat=CEntMan.GetEntity(seats[i]);
                var rider=CEntMan.GetEntity(riders[i]);
                Assert.That(scene.TryCabinRiderMount(rider,out positions[i],out _,catalog),Is.True);
                var anchor=transforms.GetWorldPosition(seat);
                var lane=transforms.GetWorldRotation(seat).RotateVec(new Vector2(i==0?-.25f:.25f,.8125f));
                Assert.That(Vector2.Distance(positions[i],anchor+lane),Is.LessThan(.0001f));
                Assert.That(Vector2.Distance(transforms.GetWorldPosition(rider),anchor),Is.LessThan(.0001f));
                var pose=catalog.WithDirection(catalog.Resolve(names[i]),(float)transforms.GetWorldRotation(seat).Theta)!.Value.Model;
                var sprite=CEntMan.GetComponent<SpriteComponent>(seat);
                var riderSprite=CEntMan.GetComponent<SpriteComponent>(rider);
                var applied=seatVisuals.AppliedSpriteOffset(rider,riderSprite);
                Assert.That(applied.Length(),Is.EqualTo(sprite.Offset.Length()).Within(.0001f));
                Assert.That(Vector2.Distance(positions[i],anchor+transforms.GetWorldRotation(seat).RotateVec(sprite.Offset)),
                    Is.LessThan(.0001f));
                Assert.That(scene.TrySpriteParts(sprite,pose,out var parts,out _),Is.True);
                Assert.That(parts,Is.SameAs(pose.SpriteStates["passenger_chair_buckled"].Frames.Single().Parts));
            }
            Assert.That(Vector2.Distance(positions[0],positions[1]),Is.EqualTo(.5f).Within(.0001f));
            // Navy Omaha wall 144 is one tile north of both gameplay anchors.
            var firstSeat=CEntMan.GetEntity(seats[0]);
            var grid=CEntMan.GetComponent<TransformComponent>(firstSeat).ParentUid;
            var seatAnchor=transforms.GetWorldPosition(firstSeat);
            for (var i=0;i<2;i++)
                scene.AddCabinAssembly(grid,catalog.Resolve(names[i])!.Value.Model,seatAnchor,positions[i],0);
            var wall=catalog.Resolve("CMUMohawkOmahaNavyDropshipOmahacc59123a16")!.Value.Model;
            var wallCenter=seatAnchor+Vector2.UnitY;
            var fitted=scene.RecessCabinHull(grid,wallCenter,0,wall.Parts);
            Assert.That(fitted,Is.Not.SameAs(wall.Parts));
            Assert.That(fitted.Where(p=>!p.Label.StartsWith("hull shell ")),
                Is.EqualTo(wall.Parts.Where(p=>!p.Label.StartsWith("hull shell "))));
            foreach (var mount in positions)
            {
                var local=mount-wallCenter;
                Assert.That(fitted.Any(p=>p.Min.X<local.X && p.Max.X>local.X && p.Min.Y<local.Y &&
                    p.Max.Y>local.Y && p.Min.Z<1.65f && p.Max.Z>1.65f),Is.False);
                Assert.That(fitted.Any(p=>p.Min.X<local.X && p.Max.X>local.X && p.Min.Y<local.Y &&
                    p.Max.Y>local.Y && p.Min.Z<2.0f && p.Max.Z>2.0f),Is.True);
            }
        });
        await Server.WaitPost(() =>
        {
            foreach (var net in riders)
                Server.System<SharedBuckleSystem>().Unbuckle(SEntMan.GetEntity(net),null);
        });
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            var catalog=new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(),_=>null);
            foreach (var net in riders)
            {
                var rider=CEntMan.GetEntity(net);
                Assert.That(CEntMan.GetComponent<BuckleComponent>(rider).BuckledTo,Is.Null);
                Assert.That(Client.System<CMU3DLiveSceneSystem>().TryCabinRiderMount(rider,out _,out _,catalog),Is.False);
            }
        });
    }

    [Test]
    public async Task CorsatTargetsStandOnTheClosedCrateInStockOrder()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var maps = Client.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            var grid = maps.CreateGridEntity(mapId);
            maps.SetTile(grid,new Vector2i(0,0),new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
            var anchor = new EntityCoordinates(grid,.5f,.5f);
            var owners = new List<EntityUid>();
            var offsets = new Dictionary<EntityUid, System.Numerics.Vector3>();
            scene.ClearDisplayContacts();
            try
            {
                var crate = CEntMan.SpawnAttachedTo("RMCCrateBase", anchor);
                owners.Add(crate);
                var crateSprite = CEntMan.GetComponent<SpriteComponent>(crate);
                var model = catalog.Resolve("RMCCrateBase")!.Value.Model;
                scene.CollectDisplayContact(crate, "RMCCrateBase", crateSprite, model, default, 0, model.Parts, map);
                for (var i = 0; i < 6; i++)
                {
                    var uid = CEntMan.SpawnAttachedTo("RMCTargetArmored", anchor);
                    owners.Add(uid);
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(sprite.DrawDepth, Is.EqualTo(crateSprite.DrawDepth));
                    Assert.That(sprite.RenderOrder, Is.EqualTo(crateSprite.RenderOrder));
                    Assert.That(sprite.Bounds, Is.EqualTo(crateSprite.Bounds));
                    var target = catalog.Resolve("RMCTargetArmored")!.Value.Model;
                    scene.CollectDisplayContact(uid, "RMCTargetArmored", sprite, target, default, 0, target.Parts, map);
                }
                scene.PlaceDisplayTargets(offsets);
                for (var i = 0; i < 6; i++)
                {
                    var offset = offsets[owners[i+1]];
                    Assert.That(offset.Y, Is.EqualTo((2.5f-i)*.05f).Within(.00001f));
                    Assert.That(offset.Z, Is.GreaterThan(.7f));
                }

                // Use the mapped source types and their actual admitted model parts for floor contacts.
                foreach (var (source, expected) in new[] {
                    ("RMCCarpetBlue2", .014f), ("ConveyorBelt", .143f),
                    ("CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile5East", .054f),
                    ("CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile6East", .054f) })
                {
                    scene.ClearDisplayContacts();
                    offsets.Clear();
                    var host = CEntMan.SpawnAttachedTo(source, anchor);
                    owners.Add(host);
                    var hostModel = catalog.Resolve(source)!.Value.Model;
                    var hostSprite = CEntMan.GetComponent<SpriteComponent>(host);
                    scene.CollectDisplayContact(host, source, hostSprite, hostModel, default, 0, hostModel.Parts, map);
                    var target = owners[1];
                    var targetModel = catalog.Resolve("RMCTargetArmored")!.Value.Model;
                    var targetSprite = CEntMan.GetComponent<SpriteComponent>(target);
                    Assert.That(hostSprite.DrawDepth, Is.LessThan(targetSprite.DrawDepth), source);
                    scene.CollectDisplayContact(target, "RMCTargetArmored", targetSprite, targetModel, default, 0, targetModel.Parts, map);
                    scene.PlaceDisplayTargets(offsets);
                    Assert.That(offsets[target].Z, Is.EqualTo(expected).Within(.00001f), source);
                }
            }
            finally
            {
                scene.ClearDisplayContacts();
                foreach (var uid in owners)
                    CEntMan.DeleteEntity(uid);
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task MohawkIntercomsUseTheirSinglePoweredFace()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var radios = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(model => model.ID.StartsWith("CMU3DAircraftRadio")).ToArray();
            Assert.That(radios.Length, Is.EqualTo(6));
            Assert.That(radios.Sum(model => model.SourcePrototypes.Length), Is.EqualTo(8));
            foreach (var model in radios)
            foreach (var source in model.SourcePrototypes)
            {
                var uid = CEntMan.Spawn(source, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(sprite.Offset, Is.EqualTo(model.SourceSpriteOffset), source);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, source);
                    Assert.That(parts, Is.SameAs(model.SpriteStates["intercom"].Frames.Single().Parts), source);
                    sprites.LayerSetVisible((uid,sprite), 0, false);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False, source);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [Test]
    public async Task RoofFittingsAndDisplayTargetsFollowStockArt()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _=>null);
            var fittings = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(m=>m.ID.StartsWith("CMU3DFittingRMCPrefab")).ToArray();
            Assert.That(fittings.Length,Is.EqualTo(12));
            foreach (var model in fittings)
            {
                var uid = CEntMan.Spawn(model.SourcePrototypes.Single(),MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var clip = model.SpriteStates.Single().Value;
                    for (var f=0; f<clip.Frames.Count; f++)
                    {
                        sprites.LayerSetAnimationTime((uid,sprite),0,clip.Delays.Take(f).Sum()+.001f);
                        Assert.That(scene.TrySpriteParts(sprite,model,out var parts,out _),Is.True,model.ID);
                        Assert.That(parts,Is.SameAs(clip.Frames[f].Parts),model.ID);
                    }
                }
                finally { CEntMan.DeleteEntity(uid); }
            }
            var targets = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(m=>m.ID.StartsWith("CMU3DDisplay") && m.SourcePrototypes.Any(p=>p.Contains("Target"))).ToArray();
            Assert.That(targets.Length,Is.EqualTo(7));
            foreach (var m in targets)
            {
                var prototype = m.SourcePrototypes.Single();
                var uid = CEntMan.Spawn(prototype,MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(catalog.Resolve(prototype)!.Value.Model.ID,Is.EqualTo(m.ID));
                    Assert.That(sprite.NoRotation,Is.True);
                    Assert.That(CMU3DSceneLayout.RenderYaw(m,MathF.PI/2,sprite.NoRotation,sprite.SnapCardinals),Is.Zero);
                }
                finally { CEntMan.DeleteEntity(uid); }
            }
            var x = System.Numerics.Vector2.UnitX;
            var foot = new CMU3DLiveSceneSystem.RoofRect(x/4,x,new(.25f,.1f),0);
            var roof = new CMU3DLiveSceneSystem.RoofRect(-x/2,x,new(.5f,.5f),2.75f);
            Assert.That(foot.Intersects(roof),Is.False);
            Assert.That((foot with { Center=foot.Center-x/32 }).Intersects(roof),Is.True);
        });
    }

    [Test]
    public async Task MetalShelvesSeatAgainstTheirSavedBacking()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _=>null);
            var model = catalog.Resolve("ShelfMetal")!.Value.Model;
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var maps = CEntMan.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                var tile = new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                foreach (var (angle, wallAngle, behind) in new[]{(-MathF.PI/2,MathF.PI/2,false),
                             (MathF.PI/2,-MathF.PI/2,true),(MathF.PI,0f,true)})
                {
                    var forward = new System.Numerics.Vector2(MathF.Sin(angle),-MathF.Cos(angle));
                    var wallCell = behind ? new Vector2i((int)MathF.Round(-forward.X),(int)MathF.Round(-forward.Y)) : Vector2i.Zero;
                    maps.SetTile(grid,Vector2i.Zero,tile);
                    maps.SetTile(grid,wallCell,tile);
                    var pivot = new System.Numerics.Vector2(.5f,.5f);
                    var wall = CEntMan.SpawnAttachedTo("RMCWallHybrisa",new EntityCoordinates(grid.Owner,pivot+new System.Numerics.Vector2(wallCell.X,wallCell.Y)));
                    var shelf = CEntMan.SpawnAttachedTo("ShelfMetal",new EntityCoordinates(grid.Owner,pivot));
                    var transforms = CEntMan.System<SharedTransformSystem>();
                    transforms.SetLocalRotation(wall,new Angle(wallAngle));
                    transforms.SetLocalRotation(shelf,new Angle(angle));
                    var yaw = angle;
                    Assert.That(scene.TryResolvedWallMount(catalog,shelf,model,ref yaw,out var mirrored,out var offset),Is.True);
                    Assert.That(mirrored,Is.False);
                    var target = forward * (behind ? -.95f : .05f);
                    Assert.That((offset-target).Length(),Is.LessThan(.001f),
                        $"Shelf yaw {angle}, backing yaw {wallAngle}, measured {offset}, expected {target}");
                    CEntMan.DeleteEntity(shelf);
                    CEntMan.DeleteEntity(wall);
                }
            }
            finally { CEntMan.DeleteEntity(map); }
        });
    }

    [Test]
    public async Task ShopCabinetsFollowTheirStockDisplayLayers()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene=Client.System<CMU3DLiveSceneSystem>();
            var sprites=Client.System<SpriteSystem>();
            var models=CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().Where(m=>m.ID.StartsWith("CMU3DShopCabinet")).ToArray();
            Assert.That(models.Length, Is.EqualTo(15));
            var counter = models.Single(m => m.SourcePrototypes.Contains("AU14ShopkeeperVendor"));
            var wall = CProtoMan.Index<CMU3DModelPrototype>("CMU3DHybrisaRibbedWall");
            Assert.That(CMU3DLiveSceneSystem.ShopSideClearance(counter.Parts, wall.Parts,
                System.Numerics.Vector2.UnitX, 0, 0), Is.EqualTo(-.042f).Within(.00001f));
            Assert.That(CMU3DLiveSceneSystem.ShopSideClearance(counter.Parts, wall.Parts,
                System.Numerics.Vector2.Zero, 0, 0), Is.Zero);
            var grate = CProtoMan.Index<CMU3DModelPrototype>("CMU3DColonyGratingRMCCatwalkKutjevo");
            Assert.That(CMU3DReagentTankPlacement.Offset(counter, grate, "RMCCatwalkKutjevo",
                System.Numerics.Vector2.Zero, 0), Is.EqualTo(.037f).Within(.00001f));
            foreach (var model in models)
            foreach (var source in model.SourcePrototypes)
            {
                var uid=CEntMan.Spawn(source,MapCoordinates.Nullspace);
                try
                {
                    var sprite=CEntMan.GetComponent<SpriteComponent>(uid);
                    if (!model.SpriteStates.TryGetValue("normal-unshaded",out var display))
                    {
                        Assert.That(scene.TrySpriteParts(sprite,model,out _,out _),Is.True,source);
                        continue;
                    }
                    for (var f=0;f<display.Frames.Count;f++)
                    {
                        sprites.LayerSetAnimationTime((uid,sprite),1,display.Delays.Take(f).Sum()+.001f);
                        Assert.That(scene.TryCigaretteVendorParts(uid,sprite,model,out var parts,out _),Is.True,source);
                        Assert.That(parts,Is.SameAs(display.Frames[f].Parts),source);
                    }
                    sprites.LayerSetVisible((uid,sprite),1,false);
                    Assert.That(scene.TryCigaretteVendorParts(uid,sprite,model,out var dark,out _),Is.True,source);
                    Assert.That(dark.All(p=>!p.Unshaded),Is.True,source);
                }
                finally { CEntMan.DeleteEntity(uid); }
            }
        });
    }

    [Test]
    public async Task ArcadeCabinetsFollowComputerPowerAndServiceLayers()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease=Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene=Client.System<CMU3DLiveSceneSystem>();
            var sprites=Client.System<SpriteSystem>();
            foreach (var id in new[]{"CMU3DShopBlockGameArcade","CMU3DShopSpaceVillainArcade"})
            {
                var model=CProtoMan.Index<CMU3DModelPrototype>(id);
                foreach (var source in model.SourcePrototypes)
                {
                    var uid=CEntMan.Spawn(source,MapCoordinates.Nullspace);
                    try
                    {
                        var sprite=CEntMan.GetComponent<SpriteComponent>(uid);
                        var display=model.SpriteStates[model.ReferenceState!];
                        foreach (var powered in new[]{false,true})
                        foreach (var open in new[]{false,true})
                        {
                            sprites.LayerSetVisible((uid,sprite),1,powered);
                            sprite.LayerSetShader(1,"unshaded");
                            sprites.LayerSetVisible((uid,sprite),2,open);
                            for (var f=0;f<(powered?display.Frames.Count:1);f++)
                            {
                                sprites.LayerSetAnimationTime((uid,sprite),1,display.Delays.Take(f).Sum()+.001f);
                                Assert.That(scene.TryArcadeParts(uid,sprite,model,-MathF.PI/2,out var parts,out var key,out var offset),
                                    Is.True,$"{source} power={powered} panel={open} frame={f}");
                                Assert.That(parts.Any(p=>p.Label=="service panel"),Is.EqualTo(open));
                                Assert.That(parts.Any(p=>p.Label=="game screen" && p.Unshaded),Is.EqualTo(powered));
                                Assert.That(key,Does.Contain($":{f}:"));
                                Assert.That(offset.X,Is.EqualTo(-1f/32).Within(.00001f));
                            }
                        }
                    }
                    finally { CEntMan.DeleteEntity(uid); }
                }
            }
        });
    }

    [Test]
    public async Task TraversalLaddersFollowTheirSourceAndCutTheirDeck()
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
                var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().Where(m =>
                    m.ID.StartsWith("CMU3DArch") && m.ReferencePrototype?.Contains("Ladder") == true &&
                    (m.FloorOpening != null || m.CeilingOpening != null)).ToArray();
                Assert.That(models.Length, Is.GreaterThanOrEqualTo(9));
                foreach (var model in models)
                {
                    var uid = CEntMan.SpawnAttachedTo(model.ReferencePrototype!, new EntityCoordinates(grid, new System.Numerics.Vector2(.5f)));
                    try
                    {
                        var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                        Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.True, model.ID);
                        Assert.That(scene.TrySlabPlan(uid, sprite, model, 0), Is.True, model.ID);
                        if (model.ReferencePrototype == "RMCLadderThrough")
                        {
                            sprite.Offset = new(0, .21875f);
                            Assert.That(scene.TryPlacedMaterialOffset(uid, sprite, model, MathF.PI/2, out var shift), Is.True);
                            Assert.That(shift.X, Is.EqualTo(-.21875f).Within(.00001f));
                            Assert.That(scene.TrySpriteParts(sprite, model, out _, out _, true), Is.True);
                            Assert.That(scene.TrySlabPlan(uid, sprite, model, MathF.PI/2, shift), Is.True);
                        }
                        if (model.ReferencePrototype == "CMUZLevelLadderThroughDown1")
                        {
                            var transform = Client.System<SharedTransformSystem>();
                            transform.SetCoordinates(uid, new EntityCoordinates(grid, 1.5f, .5f));
                            Assert.That(CEntMan.GetComponent<TransformComponent>(uid).Anchored, Is.False);
                            Assert.That(scene.TrySlabPlan(uid, sprite, model, 0), Is.True, "unanchored over Space");
                            maps.SetTile(grid, new Vector2i(1, 0), new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
                            Assert.That(scene.TrySlabPlan(uid, sprite, model, 0), Is.True, "centered traversal over plating");
                            transform.SetCoordinates(uid, new EntityCoordinates(grid, 1.25f, .5f));
                            Assert.That(scene.TrySlabPlan(uid, sprite, model, 0), Is.False, "off-center loose ladder");
                        }
                        sprite.Color = Color.Red;
                        Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False, model.ID);
                    }
                    finally
                    {
                        CEntMan.DeleteEntity(uid);
                    }
                }
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task PrintedPanelsRetainArtworkOffsetsAndSpriteFade()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().Where(m =>
                m.ID.StartsWith("CMU3DPrintedAU14WallFlag") || m.ID.StartsWith("CMU3DPrintedRMCOverheadBillboard") ||
                m.ID.StartsWith("CMU3DPrintedRMCOverheadRoadsign") || m.ID=="CMU3DPrintedRMCBannerTSE").ToArray();
            Assert.That(models.Length, Is.EqualTo(72));
            foreach (var model in models)
            foreach (var source in model.SourcePrototypes)
            {
                var uid = CEntMan.Spawn(source, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(scene.TryPrintedMount(sprite, model, 0, out var offset), Is.True, model.ID);
                    Assert.That(offset, Is.EqualTo(System.Numerics.Vector2.Zero), model.ID);
                    sprite.Color = Color.White.WithAlpha(.35f);
                    Assert.That(scene.TryPrintedMount(sprite, model, 0, out _), Is.True, model.ID);
                    Assert.That(CMU3DSceneLayout.PresentationTint(model, sprite.Color).A, Is.EqualTo(.35f).Within(.001f));
                    if (model.ReferencePrototype=="AU14WallFlagTWEWorn")
                    {
                        sprite.Offset = new(1, .90625f);
                        Assert.That(scene.TryPrintedMount(sprite, model, 0, out offset), Is.True);
                        Assert.That(offset, Is.EqualTo(sprite.Offset));
                    }
                    sprite.Scale *= 2;
                    Assert.That(scene.TryPrintedMount(sprite, model, 0, out _), Is.False, model.ID);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [Test]
    public async Task CraneRailJunctionsKeepTheSourceFacingAndFade()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            foreach (var source in new[] { "RMCOverheadCraneTrack3", "RMCOverheadCraneTrack7", "RMCOverheadCraneTrack12" })
            {
                var uid = CEntMan.Spawn(source, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    sprite.Color = Color.White.WithAlpha(.35f);
                    var facings = new HashSet<string>();
                    for (var i=0; i<4; i++)
                    {
                        var model = catalog.WithDirection(catalog.Resolve(source), i*MathF.PI/2)!.Value.Model;
                        Assert.That(scene.TrySpriteParts(sprite,model,out var parts,out _), Is.True, model.ID);
                        Assert.That(parts.Any(p => p.Label=="inset support web"), Is.True, model.ID);
                        Assert.That(CMU3DSceneLayout.PresentationTint(model,sprite.Color).A, Is.EqualTo(.35f).Within(.001f));
                        facings.Add(model.ID);
                    }
                    Assert.That(facings.Count,Is.EqualTo(source=="RMCOverheadCraneTrack7" ? 4 : 1));
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [Test]
    public async Task SectionalCouchesUseTheLiveUpholsteryState()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            foreach (var color in new[] { "Red", "Black" })
            foreach (var section in new[] { "EndLower", "EndUpper", "Mid" })
            {
                var source = $"RMCCouch{section}{color}";
                var uid = CEntMan.Spawn(source, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    for (var turn = 0; turn < 4; turn++)
                    {
                        var match = catalog.WithDirection(catalog.Resolve(source), turn * MathF.PI / 2);
                        Assert.That(match.HasValue, Is.True, source);
                        var model = match!.Value.Model;
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, model.ID);
                        Assert.That(parts.Any(p => p.Label == "seat cushion"), Is.True, model.ID);
                    }
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [Test]
    public async Task MapTablesJoinAtTheirPaintedSupportHeight()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var maps = Client.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                var plating = new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                foreach (var x in new[] { 0, 1 })
                    maps.SetTile(grid,new Vector2i(x,0),plating);
                foreach (var source in new[] { "RMCTablePrisonBrown", "TableCounterMetal", "Table", "TableCarpet",
                             "TableFancyBlack", "TableFancyPink", "TableFancyWhite", "TableGlass", "TableWood", "TableCounterWood" })
                {
                    var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DArch"+source);
                    var uid = CEntMan.SpawnAttachedTo(source,new EntityCoordinates(grid,new System.Numerics.Vector2(.5f,.5f)));
                    var east = CEntMan.SpawnAttachedTo(source,new EntityCoordinates(grid,new System.Numerics.Vector2(1.5f,.5f)));
                    Assert.That(scene.TryConnections(uid,out var mask,out _,false,true),Is.True,source);
                    Assert.That(mask,Is.EqualTo(4),source);
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(sprite.Color,Is.EqualTo(model.ReferenceTint));
                    Assert.That(CMU3DSceneLayout.PresentationTint(model,sprite.Color),Is.EqualTo(Color.White));
                    var parts = CMU3DSceneLayout.CornerParts(model,mask);
                    var supports = new System.Collections.Generic.List<CMU3DSceneSurface>();
                    CMU3DScenePlacement.CollectSurfaces(model,uid,System.Numerics.Vector2.Zero,0,supports,parts);
                    Assert.That(supports,Is.Not.Empty);
                    Assert.That(supports.All(s=>s.Max.Z==.86f),Is.True);
                    Assert.That(supports.Any(s=>s.Max.X==.5f),Is.True);
                    CEntMan.DeleteEntity(east);
                    Assert.That(scene.TryConnections(uid,out mask,out _,false,true),Is.True);
                    Assert.That(mask,Is.Zero);
                    CEntMan.DeleteEntity(uid);
                }
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase("CMUHunterShipPlacedCMChairComfyComfychair", "seat cushion")]
    [TestCase("CMUHunterShipPlacedCMChairNonFoldChair", "seat")]
    public async Task HunterComfyChairsKeepTheirPinnedFacingAndOffset(string prefix, string seatLabel)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().Where(m =>
                m.ReferencePrototype?.StartsWith(prefix)==true).ToArray();
            Assert.That(models,Has.Length.EqualTo(11));
            foreach (var model in models)
            {
                var uid = CEntMan.Spawn(model.ReferencePrototype!,MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var owner = CEntMan.GetComponent<Content.Shared.CMU14.Yautja.YautjaChairFacingComponent>(uid);
                    Assert.That(sprite.DirectionOverride,Is.EqualTo(owner.Direction));
                    Assert.That(sprite.Offset,Is.EqualTo(model.GroundOffset));
                    Assert.That(scene.TrySpriteParts(sprite,model,out var parts,out _),Is.True,model.ID);
                    Assert.That(parts.Any(p=>p.Label==seatLabel),Is.True);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [Test]
    public async Task HunterWorkSurfacesUseTheirPaintedFootprints()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().Where(m =>
                m.ID == "CMU3DHunterStorageRack" || m.ID.StartsWith("CMU3DHunterTablePrison")).ToArray();
            Assert.That(models,Has.Length.EqualTo(18));
            foreach (var model in models)
            {
                var uid = CEntMan.Spawn(model.ReferencePrototype!,MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(scene.TrySpriteParts(sprite,model,out var parts,out _),Is.True,model.ID);
                    Assert.That(parts.All(p=>p.Color==model.ReferenceTint),Is.True);
                    var supports = new System.Collections.Generic.List<CMU3DSceneSurface>();
                    CMU3DScenePlacement.CollectSurfaces(model,uid,System.Numerics.Vector2.Zero,0,supports,parts);
                    Assert.That(supports,Has.Count.EqualTo(model.SupportSurfaces.Length));
                    Assert.That(supports,Is.Not.Empty);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [Test]
    public async Task DisposalCastingsFollowExposedTilesAndAnchorStates()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var maps = CEntMan.System<SharedMapSystem>();
            var tiles = Client.ResolveDependency<ITileDefinitionManager>();
            var scene = CEntMan.System<CMU3DLiveSceneSystem>();
            var sprites = CEntMan.System<SpriteSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                foreach (var source in new[] { "DisposalPipe","DisposalBend","DisposalTrunk","DisposalRouter",
                             "DisposalRouterFlipped","DisposalYJunction","DisposalTagger","DisposalPipeBroken" })
                {
                    maps.SetTile(grid, Vector2i.Zero, new Tile(tiles["Plating"].TileId));
                    var uid = CEntMan.SpawnAttachedTo(source, new EntityCoordinates(grid, new System.Numerics.Vector2(.5f)));
                    try
                    {
                        var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                        foreach (var installed in new[] { true, false })
                        {
                            var model = catalog.WithAnchorState(catalog.Resolve(source), installed)!.Value.Model;
                            sprites.LayerSetRsiState((uid,sprite), 0, model.ReferenceState!);
                            sprites.LayerSetVisible((uid,sprite), 0, true);
                            Assert.That(scene.TrySpriteParts(sprite,model,out var parts,out _), Is.True,source);
                            Assert.That(parts.Any(p => p.Label=="cast pipe"), Is.True);
                            if (installed)
                            {
                                Assert.That(scene.TrySlabPlan(uid,sprite,model,0), Is.True,source);
                                maps.SetTile(grid,Vector2i.Zero,new Tile(tiles["FloorSteel"].TileId));
                                Assert.That(scene.TrySlabPlan(uid,sprite,model,0), Is.False,source);
                            }
                            else
                                Assert.That(model.FloorOpening, Is.Null);
                        }
                    }
                    finally
                    {
                        CEntMan.DeleteEntity(uid);
                    }
                }
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task HunterGirdersAndBrazierFramesFollowSource()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var roots = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().Where(m =>
                m.ID.StartsWith("CMU3DHunterLattice") || m.ID.StartsWith("CMU3DHunterFire") ||
                m.ID.StartsWith("CMU3DHunterScannerShell")).ToArray();
            Assert.That(roots.Count(m => m.ID.StartsWith("CMU3DHunterLattice")), Is.EqualTo(16));
            Assert.That(roots.Count(m => m.ID.StartsWith("CMU3DHunterFire")), Is.EqualTo(13));
            Assert.That(roots.Count(m => m.ID.StartsWith("CMU3DHunterScannerShell")), Is.EqualTo(4));
            foreach (var model in roots)
            {
                var uid = CEntMan.Spawn(model.ReferencePrototype!, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(sprite.Offset, Is.EqualTo(model.GroundOffset));
                    var state = model.SpriteStates[model.ReferenceState!];
                    var time = .001f;
                    for (var i = 0; i < state.Frames.Count; i++)
                    {
                        Client.System<SpriteSystem>().LayerSetAnimationTime((uid,sprite),0,time);
                        Assert.That(scene.TrySpriteParts(sprite,model,out var parts,out _), Is.True, model.ID);
                        Assert.That(parts, Is.SameAs(state.Frames[i].Parts), $"{model.ID} frame {i}");
                        Assert.That(parts.All(p => p.Color == model.ReferenceTint), Is.True);
                        time += state.Delays[i];
                    }
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [Test]
    public async Task EngineerLightAndHunterFeedsFollowSource()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            foreach (var name in new[] { "EngineerShipLight", "HunterFeedSouthEast", "HunterFeedSouthWest", "HunterFeedWest" })
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3D" + name);
                var uid = CEntMan.Spawn(model.ReferencePrototype!, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    if (!model.SourcePinnedFacing)
                    {
                        var light = CEntMan.GetComponent<PointLightComponent>(uid);
                        Assert.That(light.Radius, Is.EqualTo(14));
                        Assert.That(light.Energy, Is.EqualTo(3));
                        Assert.That(light.Color, Is.EqualTo(Color.FromHex("#00FFA0")));
                    }
                    foreach (var angle in new[] { Angle.Zero, Angle.FromDegrees(90), Angle.FromDegrees(-137) })
                    {
                        Client.System<SharedTransformSystem>().SetLocalRotation(uid, angle);
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, name);
                        Assert.That(parts, Is.Not.Empty);
                        Assert.That(CMU3DSceneLayout.RenderYaw(model, (float)angle.Theta, sprite.NoRotation, sprite.SnapCardinals), Is.Zero);
                    }
                    if (model.SourcePinnedFacing)
                    {
                        sprite.DirectionOverride = Direction.North;
                        Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
                    }
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [Test]
    public async Task RailwayKeepsStockDirectionalArtwork()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var uid = CEntMan.Spawn("Rails", MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                Assert.That(sprite.DrawDepth, Is.EqualTo((int)Content.Shared.DrawDepth.DrawDepth.FloorObjects));
                Assert.That(sprite.NoRotation, Is.False);
                Assert.That(sprite.Offset, Is.EqualTo(System.Numerics.Vector2.Zero));
                foreach (var direction in new[] { Direction.South, Direction.North, Direction.East, Direction.West })
                {
                    Client.System<SharedTransformSystem>().SetLocalRotation(uid, direction.ToAngle());
                    var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DN14Rails" + direction);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                    Assert.That(parts.Any(p => p.Label == "running rail"), Is.True);
                    Assert.That(parts.Any(p => p.Label == "sleeper"), Is.True);
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [Test]
    public async Task HatchPivotsFollowSourceWorldRotation()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var poses = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(m => m.ReferenceState == "gear_hatch" && m.RotateGroundOffset).ToArray();
            Assert.That(poses, Has.Length.EqualTo(32));
            foreach (var model in poses)
            {
                var uid = CEntMan.Spawn(model.ReferencePrototype!, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var rotation = CEntMan.GetComponent<TransformComponent>(uid).LocalRotation;
                    var expected = rotation.RotateVec(sprite.Offset);
                    Assert.That(CMU3DSceneLayout.GroundPivot(model, (float)rotation.Theta, sprite.NoRotation),
                        Is.EqualTo(expected).Using<System.Numerics.Vector2>((a,b) => (a-b).Length() < .00001f));
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [TestCase("CMUWallAICoreHull")]
    [TestCase("CMWallReinforcedHeavyAlmayerAI")]
    [TestCase("CMWallReinforcedAlmayerAI")]
    public async Task WallFollowsFourIndependentSourceClocks(string prototype)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var charon = prototype == "CMUWallAICoreHull";
            var model = CProtoMan.Index<CMU3DModelPrototype>(charon
                ? "CMU3DCharonAICoreHull"
                : "CMU3DAlmayerAnimatedAIWall");
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var sprites = Client.System<SpriteSystem>();
                Assert.That(CMU3DLiveSceneSystem.TryAnimatedCornerParts(sprite, model, "aiwall", out _), Is.True);
                int[] directions = [0, 2, 1, 3];
                int[] states = [7, 0, 4, 2];
                int[] frames = [0, 1, 4, 6];
                var index = -1;
                foreach (var entry in sprite.AllLayers)
                {
                    index++;
                    if (entry is not SpriteComponent.Layer layer || !entry.RsiState.IsValid)
                        continue;
                    if (charon && index == 0 && sprite.AllLayers.Count() == 5)
                    {
                        Assert.That(layer.State.Name, Is.EqualTo("aiwall0"));
                        continue;
                    }
                    var corner = layer.DirOffset switch
                    {
                        SpriteComponent.DirectionOffset.None => 0,
                        SpriteComponent.DirectionOffset.CounterClockwise => 1,
                        SpriteComponent.DirectionOffset.Flip => 2,
                        SpriteComponent.DirectionOffset.Clockwise => 3,
                        _ => throw new AssertionException("Unexpected direction offset"),
                    };
                    sprites.LayerSetRsiState((uid, sprite), index, $"aiwall{states[corner]}");
                    sprites.LayerSetAnimationTime((uid, sprite), index, model.LiquidFrameDelays.Take(frames[corner]).Sum() + .001f);
                }
                Assert.That(CMU3DLiveSceneSystem.TryAnimatedCornerParts(sprite, model, "aiwall", out var parts), Is.True);
                for (var i = 0; i < 4; i++)
                {
                    var table = frames[i] == 0 ? model.CornerSurfaces : model.LiquidCornerFrames[frames[i] - 1];
                    Assert.That(parts![i].Surface, Is.EqualTo(table[states[i] * 4 + directions[i]]));
                }
                Assert.That(parts!.Skip(4), Is.EqualTo(model.Parts.Skip(4)));
                sprites.AddRsiLayer((uid, sprite), "aiwall0");
                Assert.That(CMU3DLiveSceneSystem.TryAnimatedCornerParts(sprite, model, "aiwall", out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
    [Test]
    public async Task DeckLightsUseTheirActualShaderAndFrame()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var sprites = Client.System<SpriteSystem>();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().Where(m => m.HunterDeckLight).ToList();
            Assert.That(models, Has.Count.EqualTo(29));
            Assert.That(models.Any(m => m.SourcePrototypes.Length > 0), Is.True, "Missing placed deck lights");
            Assert.That(models.Any(m => m.ID.EndsWith("OnSocket", StringComparison.Ordinal)), Is.True,
                "Missing socket variants of the deck lights");
            foreach (var model in models)
            {
                var uid = CEntMan.Spawn(model.ReferencePrototype!, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    if (model.SpriteStates.TryGetValue(model.ReferenceState!, out var pose))
                    {
                        for (var frame = 0; frame < pose.Frames.Count; frame++)
                        {
                            sprites.LayerSetAnimationTime((uid, sprite), 0, frame * .1f + .001f);
                            Assert.That(CMU3DLiveSceneSystem.TryHunterDeckLight(sprite, model, out var lit), Is.True);
                            Assert.That(lit, Is.SameAs(pose.Frames[frame].Parts));
                        }
                    }
                    else
                    {
                        Assert.That(CMU3DLiveSceneSystem.TryHunterDeckLight(sprite, model, out var parts), Is.True);
                        Assert.That(parts!.All(p => p.Unshaded), Is.True);
                    }
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [Test]
    public async Task ArchitecturalMaterialsMatchSourceTint()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            string[] names = ["CMU3DPlatformSandstone", "CMU3DFlightStairs", "CMU3DHybrisaStairFlight",
                "CMU3DHybrisaPerspectiveStairs", "CMU3DSoroStairs"];
            foreach (var id in names)
            foreach (var suffix in new[] { "", "North", "East", "West" })
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>(id + suffix);
                var uid = CEntMan.Spawn(model.ReferencePrototype!, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(CMU3DSceneLayout.PresentationTint(model, sprite.Color), Is.EqualTo(Color.White));
                    Assert.That(model.Parts.All(p => p.Surface != null && p.Color == sprite.Color), Is.True);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
            foreach (var skin in CProtoMan.EnumeratePrototypes<CMU3DStairSkinPrototype>())
            {
                var uid = CEntMan.Spawn(skin.ID["CMU3DCurve".Length..], MapCoordinates.Nullspace);
                try
                {
                    if (skin.RotatingSingleFrame)
                        Client.System<SpriteSystem>().LayerSetVisible((uid, CEntMan.GetComponent<SpriteComponent>(uid)), 0, true);
                    foreach (var axis in new[] { Direction.East, Direction.North })
                    {
                        var geometry = CMU3DZProjection.StairParts([1f, .1f], axis, false, 0, 0);
                        Assert.That(scene.TryStairStrips(uid, geometry, out var strips, out var tint, out _), Is.True);
                        Assert.That(tint, Is.EqualTo(skin.SourceTint));
                        Assert.That(strips!.Length, Is.EqualTo(geometry.Length));
                        foreach (var strip in strips)
                            Assert.That(CProtoMan.Index(strip).AtlasIndex, Is.Positive);
                    }
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [Test]
    public async Task HunterWindowsFollowTheirOriginalLayer()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var sprites = Client.System<SpriteSystem>();
            foreach (var facing in new[] { "South", "North", "East", "West" })
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DHunterRedGlass" + facing);
                var uid = CEntMan.Spawn(model.ReferencePrototype!, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(CEntMan.HasComponent<Content.Client.IconSmoothing.IconSmoothComponent>(uid), Is.False);
                    Assert.That(CMU3DLiveSceneSystem.TryHunterWindow(sprite, model, out var initial), Is.True);
                    Assert.That(initial, Is.SameAs(model.HunterWindowStates["rwindow"]));
                    foreach (var (name, geometry) in model.HunterWindowStates)
                    {
                        sprites.LayerSetRsiState((uid, sprite), 0, name);
                        Assert.That(CMU3DLiveSceneSystem.TryHunterWindow(sprite, model, out var parts), Is.True);
                        Assert.That(parts, Is.SameAs(geometry));
                    }
                    sprites.LayerSetVisible((uid, sprite), 0, false);
                    Assert.That(CMU3DLiveSceneSystem.TryHunterWindow(sprite, model, out _), Is.False);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [Test]
    public async Task FoldingBarricadeFollowsDamageAndAcid()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().Where(m =>
                m.ReferencePrototype == "CMBarricadeMetalDoor" && m.FoldingBarricadeLayers.Count != 0).ToArray();
            Assert.That(models, Has.Length.EqualTo(8));
            var facings = new[] { Direction.South, Direction.North, Direction.East, Direction.West };
            foreach (var model in models)
            {
                var uid = CEntMan.Spawn("CMBarricadeMetalDoor", MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Client.System<SharedTransformSystem>().SetLocalRotation(uid, facings[model.ReferenceDirection!.Value].ToAngle());
                    foreach (var grade in new[] { 0, 4, 8, 12 })
                    {
                        var state = $"DamageOverlay_{grade}";
                        sprites.LayerSetRsi((uid, sprite), 1, new Robust.Shared.Utility.ResPath(model.ReferenceRsi!), state);
                        sprites.LayerSetVisible((uid, sprite), "acided", false);
                        Assert.That(scene.TryFoldingBarricade(uid, sprite, model, out var dry), Is.True, model.ID);
                        Assert.That(dry, Is.EqualTo(model.FoldingBarricadeLayers[state].Frames[0].Parts));
                        sprites.LayerSetRsi((uid, sprite), "acided", new Robust.Shared.Utility.ResPath("_RMC14/Effects/xeno_spray_acid.rsi"), "acid");
                        sprites.LayerSetVisible((uid, sprite), "acided", true);
                        Assert.That(sprites.LayerMapTryGet((uid, sprite), "acided", out var acidIndex, false), Is.True);
                        for (var i = 0; i < 5; i++)
                        {
                            sprites.LayerSetAnimationTime((uid, sprite), acidIndex, i*.1f + .001f);
                            Assert.That(scene.TryFoldingBarricade(uid, sprite, model, out var wet), Is.True, model.ID);
                            Assert.That(wet, Is.EqualTo(dry!.Concat(model.FoldingBarricadeLayers["acid"].Frames[i].Parts)));
                        }
                    }
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [TestCase("Grille", "electrified")]
    [TestCase("GrilleDiagonal", "electrified_diagonal")]
    public async Task GrilleFollowsSourceSparks(string reference, string sparks)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DStation" + reference);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var uid = CEntMan.Spawn(reference, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var index = sprite.AllLayers.Select((layer, i) => (layer, i)).Single(x => x.layer.RsiState.Name == sparks).i;
                Assert.That(scene.TryGrilleParts(uid, sprite, model, out var dry, out _), Is.True);
                Assert.That(dry!.Any(p => p.Unshaded), Is.False);
                var stream = model.GrilleLayers[sparks + "/0"];
                Assert.That(stream.Frames, Has.Count.EqualTo(6));
                sprites.LayerSetVisible((uid, sprite), index, true);
                for (var i = 0; i < stream.Frames.Count; i++)
                {
                    sprites.LayerSetAnimationTime((uid, sprite), index, stream.Delays.Take(i).Sum() + .001f);
                    Assert.That(scene.TryGrilleParts(uid, sprite, model, out var lit, out _), Is.True);
                    Assert.That(lit!.Where(p => p.Unshaded), Is.EqualTo(stream.Frames[i].Parts));
                    Assert.That(lit.Where(p => !p.Unshaded), Is.EqualTo(dry));
                }
                foreach (var (degrees, direction) in new[] { (-180, 1), (44, 2), (136, 2), (-44, 3) })
                {
                    Client.System<SharedTransformSystem>().SetLocalRotation(uid, Angle.FromDegrees(degrees));
                    Assert.That(scene.TryGrilleParts(uid, sprite, model, out var rotated, out _), Is.True);
                    Assert.That(rotated!.Where(p => p.Unshaded), Is.EqualTo(
                        model.GrilleLayers[$"{sparks}/{direction}"].Frames[^1].Parts), $"{reference} at {degrees} degrees");
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [Test]
    public async Task AttachmentHullTracksEmptySourceLayers()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var roots = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(m => m.EmptyHullMount && m.SourcePrototypes.Length > 0).ToArray();
            Assert.That(roots, Has.Length.EqualTo(15));
            Assert.That(roots.Any(m => m.ReferencePrototype == "RMCEngineAttachmentPoint"), Is.True);
            Assert.That(roots.Any(m => m.ID.StartsWith("CMU3DAttachmentHull", StringComparison.Ordinal)), Is.True);
            foreach (var model in roots)
            {
                var uid = CEntMan.Spawn(model.ReferencePrototype!, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(scene.HullMountEmpty(uid, sprite, model), Is.True, model.ReferencePrototype);
                    // The engine socket has a hidden attachment before the visible base.
                    var basis = Array.FindIndex(sprite.AllLayers.ToArray(),
                        layer => layer.Visible && layer.RsiState.Name == model.ReferenceState);
                    Assert.That(basis, Is.GreaterThanOrEqualTo(0), model.ID);
                    Client.System<SpriteSystem>().LayerSetColor((uid, sprite), basis, Color.Red);
                    Assert.That(scene.HullMountEmpty(uid, sprite, model), Is.False, model.ID);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [Test]
    public async Task FoamedWallsUseTheirOwnFiveLayers()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var sprites = Client.System<SpriteSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            foreach (var reference in new[] { CMU3DFoamAppearance.Prototype, CMU3DFoamAppearance.IronPrototype })
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3D" + reference);
                var uid = CEntMan.Spawn(reference, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    for (var mask = 0; mask < 16; mask++)
                    {
                        for (var i = 0; i < 4; i++)
                            sprites.LayerSetVisible((uid, sprite), i + 1, (mask & (1 << i)) != 0);
                        Assert.That(scene.TryFoamParts(uid, sprite, model, out var parts, out var key), Is.True);
                        Assert.That(key, Is.EqualTo($"foam:edges-{mask}"));
                        Assert.That(parts.All(part => part.Color == sprite.Color), Is.True);
                    }
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [Test]
    public async Task WoodenSupportHasNoVisibleSource()
    {
        await Client.WaitAssertion(() =>
        {
            var uid = CEntMan.Spawn("WoodenSupport", MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                Assert.That(sprite.AllLayers.Any(l => l.Visible && l.Color.A > 0 &&
                    (l.RsiState.IsValid || l.Texture != null)), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [Test]
    public async Task BosenmoriFreightUsesSavedOffset()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            foreach (var source in new[] { "RMCContainerRedMiddle", "RMCContainerRedRight", "RMCContainerApocraphyLeft" })
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DColony" + source);
                var uid = CEntMan.Spawn(source, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(scene.TryPlacedMaterialOffset(uid, sprite, model, 0, out _), Is.False);
                    Client.System<SpriteSystem>().SetOffset((uid, sprite), new System.Numerics.Vector2(-.4375f, .6875f));
                    foreach (var yaw in new[] { Angle.Zero, Angle.FromDegrees(90), Angle.FromDegrees(-180) })
                    {
                        Assert.That(scene.TryPlacedMaterialOffset(uid, sprite, model, (float)yaw.Theta, out var delta), Is.True);
                        var expected = yaw.RotateVec(new System.Numerics.Vector2(-.4375f, .1875f));
                        Assert.That((delta - expected).Length(), Is.LessThan(.00001f));
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _, true), Is.True);
                        Assert.That(parts, Is.Not.Empty);
                    }
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [Test]
    public async Task BosenmoriGateUsesSavedReplacementLayer()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var uid = CEntMan.Spawn("BlastDoor", MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var original = catalog.Resolve("BlastDoor")!.Value;
                var replacement = catalog.WithBunkerGate(original)!.Value.Model;
                Assert.That(scene.TrySpriteParts(sprite, replacement, out _, out _), Is.False);
                while (sprite.AllLayers.Count() > 1)
                    sprites.RemoveLayer((uid, sprite), sprite.AllLayers.Count()-1);
                sprites.LayerMapRemove((uid, sprite), Content.Shared.Doors.Components.DoorVisualLayers.Base);
                sprites.LayerSetRsi((uid, sprite), 0, new Robust.Shared.Utility.ResPath(replacement.ReferenceRsi!), "gate_west");
                Assert.That(sprites.TryGetLayer((uid, sprite), 0, out var gate, false), Is.True);
                sprites.SetBaseRsi((uid, sprite), gate!.ActualRsi);
                Assert.That(scene.TrySpriteParts(sprite, replacement, out var parts, out _), Is.True);
                Assert.That(parts.Single().Surface, Is.EqualTo(replacement.Parts.Single().Surface));
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [Test]
    public async Task FixedMetalFollowsSourceWireVisualizer()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var uid = CEntMan.Spawn("CMBarricadeMetal", MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                appearance.SetData(uid, BarbedWireVisualLayers.Wire, BarbedWireVisuals.WiredClosed);
                appearance.OnChangeData(uid, sprite);
                var facings = new[] { Direction.South, Direction.North, Direction.East, Direction.West };
                foreach (var facing in facings)
                {
                    Client.System<SharedTransformSystem>().SetLocalRotation(uid, facing.ToAngle());
                    var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DWiredMetalClosed" + facing);
                    Assert.That(scene.TryFoldingBarricade(uid, sprite, model, out var parts), Is.True, model.ID);
                    var expected = model.FoldingBarricadeLayers["DamageOverlay_0"].Frames[0].Parts
                        .Concat(model.FoldingBarricadeLayers["metal_wire"].Frames[0].Parts);
                    Assert.That(parts, Is.EqualTo(expected));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [Test]
    public async Task WideDoorDenialFollowsStockFlick()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var sprites = Client.System<SpriteSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var missing = 0;
            var present = 0;
            foreach (var model in CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().Where(m =>
                         m.AirlockLayers.Count > 0 && (m.ReferenceRsi!.Contains("/DoubleDoor/") || m.ReferenceRsi.EndsWith("_cargo.rsi"))))
            foreach (var reference in model.SourcePrototypes)
            {
                var uid = CEntMan.Spawn(reference, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var door = CEntMan.GetComponent<Content.Shared.Doors.Components.DoorComponent>(uid);
                    var key = Content.Shared.Doors.Components.DoorVisualLayers.BaseUnlit;
                    Assert.That(sprites.TryGetLayer((uid, sprite), key, out var overlay, false), Is.True);
                    appearance.SetData(uid, Content.Shared.Power.PowerDeviceVisuals.Powered, true);
                    appearance.SetData(uid, Content.Shared.Doors.Components.DoorVisuals.State, Content.Shared.Doors.Components.DoorState.Closed);
                    appearance.OnChangeData(uid, sprite);
                    var previous = overlay!.State.Name;
                    appearance.SetData(uid, Content.Shared.Doors.Components.DoorVisuals.State, Content.Shared.Doors.Components.DoorState.Denying);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(Client.System<AnimationPlayerSystem>().HasRunningAnimation(uid, Content.Shared.Doors.Components.DoorComponent.DenyKey), Is.True);
                    // Nullspace entities may be paused. Advance the actual registered track directly.
                    var track = ((Robust.Client.Animations.Animation)door.DenyingAnimation).AnimationTracks.Single();
                    var (index, time) = track.InitPlayback();
                    track.AdvancePlayback(uid, index, time, .01f);
                    Assert.That(overlay.Visible, Is.True, reference);
                    if (model.AirlockLayers.ContainsKey("door_deny"))
                    {
                        present++;
                        Assert.That(overlay.State.Name, Is.EqualTo("door_deny"), reference);
                    }
                    else
                    {
                        missing++;
                        Assert.That(overlay.State.Name, Is.EqualTo(previous), reference);
                    }
                    Assert.That(scene.TryLayeredAirlock(uid, sprite, model, out _), Is.True, reference);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
            Assert.That((missing, present), Is.EqualTo((15, 4)));
        });
    }

    [Test]
    public async Task LayeredAirlocksFollowActualLayers()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var bindings = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(m => m.AirlockLayers.Count > 0)
                .SelectMany(m => m.SourcePrototypes.Select(source => (Model: m, Source: source))).ToArray();
            Assert.That(bindings, Is.Not.Empty);
            foreach (var (model, source) in bindings)
            {
                var uid = CEntMan.Spawn(source, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var door = CEntMan.GetComponent<Content.Shared.Doors.Components.DoorComponent>(uid);
                    Assert.That(sprites.LayerMapTryGet((uid, sprite), Content.Shared.Doors.Components.DoorVisualLayers.Base,
                        out var basis, false), Is.True, source);
                    var stable = new[] { door.ClosedSpriteState, door.OpenSpriteState };
                    var transitions = new[] { door.OpeningSpriteState, door.ClosingSpriteState };
                    foreach (var state in stable.Concat(transitions.Where(model.AirlockLayers.ContainsKey)).Distinct())
                    {
                        Assert.That(model.AirlockLayers.ContainsKey(state), Is.True, $"{source} missing {state}");
                        sprites.LayerSetRsiState((uid, sprite), basis, state);
                        var pose = model.AirlockLayers[state];
                        Assert.That(pose.Frames, Is.Not.Empty, $"{source} has no frames for {state}");
                        var time = .001f;
                        for (var frame = 0; frame < pose.Frames.Count; frame++)
                        {
                            sprites.LayerSetAnimationTime((uid, sprite), basis, time);
                            Assert.That(scene.TryLayeredAirlock(uid, sprite, model, out var parts), Is.True,
                                $"{source} {state} frame {frame}, visible layers: " +
                                string.Join(", ", sprite.AllLayers.Where(l => l.Visible).Select(l => l.RsiState.Name)));
                            Assert.That(parts![0].Surface, Is.EqualTo(pose.Frames[frame].Parts[0].Surface));
                            time += pose.Delays[frame];
                        }
                    }
                    if (model.AirlockLayers.ContainsKey("locked"))
                    {
                        Assert.That(sprites.LayerMapTryGet((uid, sprite), Content.Shared.Doors.Components.DoorVisualLayers.BaseBolted,
                            out var bolts, false), Is.True, source);
                        sprites.LayerSetVisible((uid, sprite), bolts, true);
                        Assert.That(scene.TryLayeredAirlock(uid, sprite, model, out var locked), Is.True);
                        Assert.That(locked!.Count(p => p.Unshaded && p.Label == "locked"), Is.EqualTo(2));
                    }
                    if (model.ReferencePrototype == "CMUFirelock")
                    {
                        Assert.That(model.SourceDirections, Is.EqualTo(1));
                        sprites.LayerSetVisible((uid, sprite), 4, true);
                        var facings = new[] { Direction.South, Direction.North, Direction.East, Direction.West };
                        for (var i = 0; i < facings.Length; i++)
                        {
                            Client.System<SharedTransformSystem>().SetLocalRotation(uid, facings[i].ToAngle());
                            Assert.That(scene.TryLayeredAirlock(uid, sprite, model, out var firelock), Is.True);
                            var label = $"external/{i}/panel_open";
                            var panel = model.AirlockLayers[label].Frames[0].Parts[0].Surface;
                            Assert.That(firelock!.Count(p => p.Label == label && p.Surface == panel), Is.EqualTo(2));
                        }
                    }
                    if (model.FixedAirlockFacing)
                    {
                        Assert.That(sprite.DirectionOverride, Is.EqualTo(Direction.East));
                        sprites.LayerSetRsiState((uid, sprite), basis, door.ClosedSpriteState);
                        var expected = model.AirlockLayers[door.ClosedSpriteState].Frames[0].Parts[0].Surface;
                        var sparks = sprite.AllLayers.Select((layer, i) => (layer, i)).Single(x => x.layer.RsiState.Name == "electrified").i;
                        sprites.LayerSetVisible((uid, sprite), sparks, true);
                        var facings = new[] { Direction.South, Direction.North, Direction.East, Direction.West };
                        for (var i = 0; i < facings.Length; i++)
                        {
                            Client.System<SharedTransformSystem>().SetLocalRotation(uid, facings[i].ToAngle());
                            Assert.That(scene.TryLayeredAirlock(uid, sprite, model, out var live), Is.True, source);
                            Assert.That(live![0].Surface, Is.EqualTo(expected));
                            Assert.That(live.Any(p => p.Unshaded && p.Label == $"Effects/electricity.rsi/{i}/electrified"), Is.True);
                        }
                    }
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

}

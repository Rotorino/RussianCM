using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.Telephone;
using Content.Shared._RMC14.Item;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Fax;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DMapMachineryPoseTest : GameTest
{
    [Test]
    public async Task ColonyFaxFollowsItsDisplayAndFeed()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn("CMFaxColonyAdmin", MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapColonyFax");
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var appearance = Client.System<AppearanceSystem>();
                var sprites = Client.System<SpriteSystem>();
                foreach (var (visual, state) in new[] { (FaxMachineVisualState.Printing, "printing"), (FaxMachineVisualState.Normal, "icon") })
                {
                    appearance.SetData(uid, FaxMachineVisuals.VisualState, visual);
                    appearance.OnChangeData(uid, sprite);
                    CheckFrames(state);
                }
                foreach (var state in new[] { "inserting", "inserting_mouse" })
                {
                    sprites.LayerSetRsiState((uid, sprite), FaxMachineVisuals.VisualState, state);
                    CheckFrames(state);
                }
                void CheckFrames(string state)
                {
                    var pose = model.SpriteStates[state];
                    for (var frame = 0; frame < pose.Frames.Count; frame++)
                    {
                        sprites.LayerSetAnimationTime((uid, sprite), 0, pose.Delays.Take(frame).Sum() + .001f);
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                        Assert.That(parts, Is.SameAs(pose.Frames[frame].Parts));
                    }
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [TestCase("RMCComputerFrameUnfinished", "0", 15)]
    [TestCase("CMMachineFrameDestroyed", "destroyed", 105)]
    public async Task MachineFrameFollowsStockRotation(string prototype, string state, float degrees)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMap"+prototype);
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var yaw = (float) Angle.FromDegrees(105).Theta;
                Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames[0].Parts));
                Assert.That(CMU3DSceneLayout.RenderYaw(model, yaw, sprite.NoRotation, sprite.SnapCardinals),
                    Is.EqualTo((float) Angle.FromDegrees(degrees).Theta).Within(.00001f));
                Client.System<SpriteSystem>().SetSnapCardinals((uid,sprite), !sprite.SnapCardinals);
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [Test]
    public async Task StandardComputerFrameFollowsConstructionLayer()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn("ComputerFrame", MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var appearance = Client.System<AppearanceSystem>();
                string[] stages = ["frameUnsecured", "boardUnsecured", "missingWires", "monitorMissing", "monitorUnsecured"];
                var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
                foreach (var (suffix, degrees) in new[] {("South",0), ("North",180), ("East",90), ("West",-90)})
                {
                    var angle = Angle.FromDegrees(degrees);
                    Client.System<SharedTransformSystem>().SetLocalRotation(uid, angle);
                    var model = catalog.WithDirection(catalog.Resolve("ComputerFrame"), (float) angle.Theta)!.Value.Model;
                    Assert.That(model.ID, Is.EqualTo("CMU3DMapComputerFrame"+suffix));
                    for (var i = 0; i < stages.Length; i++)
                    {
                        appearance.SetData(uid, Content.Shared.Construction.ConstructionVisuals.Key, stages[i]);
                        appearance.OnChangeData(uid, sprite);
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                        Assert.That(parts, Is.SameAs(model.SpriteStates[i.ToString()].Frames[0].Parts));
                    }
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [TestCase("RMCBinoculars", "CMU3DMapFieldBinoculars", "binoculars")]
    [TestCase("RMCBinocularsCiv", "CMU3DUtilityRMCBinocularsCivCloud", "binoculars_civ")]
    [TestCase("RMCBinocularsCivPVE", "CMU3DUtilityRMCBinocularsCivCloud", "binoculars_civ")]
    [TestCase("RMCBinocularsPVE", "CMU3DMapFieldMonocular", "monocular")]
    public async Task DroppedOpticsFollowPlanetCamouflage(string prototype, string modelId, string basis)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var appearance = Client.System<AppearanceSystem>();
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var (camo, prefix) in new[] {
                    (CamouflageType.Desert, "d_"), (CamouflageType.Snow, "s_"),
                    (CamouflageType.Classic, "c_"), (CamouflageType.Urban, "u_"), (CamouflageType.Jungle, "") })
                {
                    appearance.SetData(uid, ItemCamouflageVisuals.Camo, camo);
                    appearance.OnChangeData(uid, sprite);
                    var state = prototype == "RMCBinoculars" ? prefix + basis : basis;
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames[0].Parts));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [TestCase("RMCRotaryPhone")]
    [TestCase("RMCRotaryPhoneAdmin")]
    public async Task DeskPhoneFollowsItsReceiverLayer(string prototype)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DRotaryPhone");
                var appearance = Client.System<AppearanceSystem>();
                var sprites = Client.System<SpriteSystem>();
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var (state, name) in new[] {
                    (RotaryPhoneVisuals.Base, "rotary_phone"),
                    (RotaryPhoneVisuals.Ring, "rotary_phone_ring"),
                    (RotaryPhoneVisuals.Ear, "rotary_phone_ear") })
                {
                    appearance.SetData(uid, RotaryPhoneLayers.Layer, state);
                    appearance.OnChangeData(uid, sprite);
                    var pose = model.SpriteStates[name];
                    var time = .001f;
                    for (var i = 0; i < pose.Frames.Count; i++)
                    {
                        sprites.LayerSetAnimationTime((uid, sprite), "base", time);
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                        Assert.That(parts, Is.SameAs(pose.Frames[i].Parts));
                        time += pose.Delays[i];
                    }
                }
                sprites.LayerSetColor((uid, sprite), "base", Color.Red);
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [TestCase("RMCAirScrubberPortable", "pscrubber", 2)]
    [TestCase("RMCAirScrubberStationary", "scrubber", 4)]
    [TestCase("RMCAirPumpPortable", "psiphon", 9)]
    public async Task AtmosMachineFollowsItsRunningLayer(string prototype, string basis, int runningFrames)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMap"+prototype);
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var sprites = Client.System<SpriteSystem>();
                var appearance = Client.System<AppearanceSystem>();
                var scene = Client.System<CMU3DLiveSceneSystem>();
                Client.System<SharedTransformSystem>().SetLocalRotation(uid, Angle.FromDegrees(37));
                Assert.That(CMU3DSceneLayout.RenderYaw(model, (float)Angle.FromDegrees(37).Theta,
                    sprite.NoRotation, sprite.SnapCardinals), Is.Zero);
                foreach (var full in new[] { false, true })
                foreach (var running in new[] { false, true, false })
                {
                    appearance.SetData(uid, Content.Shared.Atmos.Visuals.PortableScrubberVisuals.IsFull, full);
                    appearance.SetData(uid, Content.Shared.Atmos.Visuals.PortableScrubberVisuals.IsRunning, running);
                    appearance.OnChangeData(uid, sprite);
                    var pose = model.SpriteStates[basis + (running ? "_1" : "_0")];
                    Assert.That(pose.Frames.Count, Is.EqualTo(running ? runningFrames : 1));
                    var time = .001f;
                    for (var i = 0; i < pose.Frames.Count; i++)
                    {
                        sprites.LayerSetAnimationTime((uid,sprite), 0, time);
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                        Assert.That(parts, Is.SameAs(pose.Frames[i].Parts));
                        time += pose.Delays[i];
                    }
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [TestCase("RMCHardhatWhite", "CMU3DMapWhiteHardhat")]
    [TestCase("RMCHardhatRed", "CMU3DMapRedHardhat")]
    [TestCase("RMCHardhatRedTMCC", "CMU3DMapRedHardhat")]
    public async Task IndustrialHelmetFollowsItsLightLayer(string prototype, string modelId)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                var appearance = Client.System<AppearanceSystem>();
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var powered in new[] { false, true, false })
                {
                    appearance.SetData(uid, Content.Shared.Toggleable.ToggleableVisuals.Enabled, powered);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.EqualTo(!powered));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [TestCase("AU14BootsJungle")]
    [TestCase("CMBootsThigh")]
    [TestCase("RMCBootsRoyal")]
    [TestCase("CMBootsBlack")]
    [TestCase("RMCShoesJackboots")]
    public async Task DroppedBootsFollowSlotOccupancy(string prototype)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var maps = CEntMan.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                maps.SetTile(grid, Vector2i.Zero, new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                var boots = CEntMan.SpawnAttachedTo(prototype, pivot);
                var item = CEntMan.SpawnAttachedTo("RMCM5Bayonet", pivot);
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMap"+prototype);
                var sprite = CEntMan.GetComponent<SpriteComponent>(boots);
                var slots = Client.System<Content.Shared.Containers.ItemSlots.ItemSlotsSystem>();
                var scene = Client.System<CMU3DLiveSceneSystem>();
                foreach (var filled in new[] { true, false, true })
                {
                    if (filled)
                        Assert.That(slots.TryInsert(boots, "item", item, null), Is.True);
                    else
                        Assert.That(slots.TryEject(boots, "item", null, out _), Is.True);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out var key), Is.True);
                    Assert.That(key, Is.EqualTo(filled ? "filled:0" : "icon:0"));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase("RMCAlienTankEmpty", 90)]
    [TestCase("RMCAlienTankBroken", 180)]
    [TestCase("RMCAlienTankParasite", 270)]
    [TestCase("RMCAlienTankLarva", 90)]
    [TestCase("RMCAlienTank", 180)]
    public async Task CryoVesselRetainsSourceFaceInsideWindowExterior(string prototype, int degrees)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var maps = CEntMan.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                maps.SetTile(grid, Vector2i.Zero, new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                var tank = CEntMan.SpawnAttachedTo(prototype, pivot);
                var window = CEntMan.SpawnAttachedTo("CMWindowReinforcedDirectional", pivot);
                var machine = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMap"+prototype);
                var glass = CProtoMan.Index<CMU3DModelPrototype>("CMU3DDirectionalReinforcedWindow");
                var xform = Client.System<SharedTransformSystem>();
                xform.SetLocalRotation(window, Angle.FromDegrees(degrees));
                var sprite = CEntMan.GetComponent<SpriteComponent>(window);
                var yaw = CMU3DSceneLayout.RenderYaw(glass, (float)xform.GetWorldRotation(window).Theta,
                    sprite.NoRotation, sprite.SnapCardinals);
                var x = MathF.Sin(yaw);
                var y = -MathF.Cos(yaw);
                Assert.That(Client.System<CMU3DLiveSceneSystem>().TrySpriteParts(
                    CEntMan.GetComponent<SpriteComponent>(tank), machine, out var parts, out _), Is.True);
                Assert.That(parts.Min(p => p.Min.X), Is.EqualTo(-13f/32));
                Assert.That(parts.Max(p => p.Max.X), Is.EqualTo(14f/32));
                Assert.That(parts.Max(p => p.Max.Z), Is.EqualTo(32f/20));
                var edge = parts.Max(p => MathF.Max(x*p.Min.X,x*p.Max.X) + MathF.Max(y*p.Min.Y,y*p.Max.Y));
                var scene = Client.System<CMU3DLiveSceneSystem>();
                scene.CollectCryoWindow(window, glass.ID, pivot.Position, yaw, map);
                scene.CollectCryoWindow(tank, machine.ID, pivot.Position, 0, map);
                var inward = new Vector2(-x, -y);
                foreach (var part in glass.Parts)
                {
                    var mid = (part.Min + part.Max) / 2;
                    var world = pivot.Position + mid.X * new Vector2(-y, x) + mid.Y * inward;
                    var box = new CMU3DSceneBox(new Vector3(world, mid.Z), (part.Max-part.Min)/2, yaw, part.Color, window);
                    var fitted = scene.FitCryoWindow(box);
                    var depth = Vector2.Dot(new Vector2(fitted.Center.X, fitted.Center.Y) - pivot.Position, inward);
                    Assert.That(depth - fitted.HalfSize.Y, Is.EqualTo(part.Min.Y).Within(1e-5));
                    Assert.That(-depth - fitted.HalfSize.Y - edge, Is.GreaterThanOrEqualTo(degrees == 180 ? .00499f : .00199f));
                    Assert.That(fitted.HalfSize.Y, Is.Positive);
                    if (degrees == 180)
                        Assert.That(fitted, Is.EqualTo(box));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task UnfinishedShuttleComputerFitsBetweenHullAndPilotSeat()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var maps = CEntMan.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                maps.SetTile(grid, Vector2i.Zero, new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                var frame = CEntMan.SpawnAttachedTo("RMCComputerFrameUnfinished", pivot);
                var hull = CEntMan.SpawnAttachedTo("RMCERTShuttleWallStandard20", pivot);
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapRMCComputerFrameUnfinished");
                var scene = Client.System<CMU3DLiveSceneSystem>();
                scene.CollectShuttleFrame(frame, model.ID, pivot.Position, 0, map);
                scene.CollectShuttleFrame(hull, "CMU3DShipHullRMCERTShuttleWallStandard20", pivot.Position, 0, map);
                foreach (var part in model.Parts)
                {
                    var center = new Vector3(pivot.Position, 0) + (part.Min + part.Max) / 2;
                    var box = new CMU3DSceneBox(center, (part.Max-part.Min)/2, 0, part.Color, frame);
                    var fitted = scene.FitShuttleFrame(box);
                    Assert.That(fitted.Center.Y + fitted.HalfSize.Y - pivot.Y, Is.LessThanOrEqualTo(-.50199f));
                    Assert.That(fitted.Center.Y - fitted.HalfSize.Y - pivot.Y, Is.GreaterThan(-.71f));
                    Assert.That((fitted.Center.X, fitted.Center.Z, fitted.HalfSize.X, fitted.HalfSize.Z),
                        Is.EqualTo((box.Center.X, box.Center.Z, box.HalfSize.X, box.HalfSize.Z)));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase("RMCAlienTankParasite", "tank_hugger", 2)]
    [TestCase("RMCAlienTankLarva", "tank_larva", 2)]
    [TestCase("SolarPanel", "solar_panel_glass", 1)]
    [TestCase("SolarPanelPlasma", "solar_panel_plasma", 1)]
    [TestCase("SolarPanelUranium", "solar_panel_uranium", 1)]
    [TestCase("RMCOrbitalCannonFuel", "ob_fuel", 1)]
    [TestCase("RMCBoxLightsMixed", "lightmixed", 1)]
    [TestCase("RMCHazardVest", "icon", 1)]
    [TestCase("RMCHazardVestBlue", "icon", 1)]
    [TestCase("RMCHazardVestBlack", "icon", 1)]
    [TestCase("RMCHazardVestYellow", "icon", 1)]
    [TestCase("RMCHazardVestTMCC", "icon", 1)]
    [TestCase("RMCMaskGasSPP", "icon", 1)]
    [TestCase("RMCMaskRebreather", "icon", 1)]
    [TestCase("RMCMaskKutjevoRespirator", "icon", 1)]
    [TestCase("RMCBriefcase", "icon", 1)]
    [TestCase("RMCBriefcaseStowAway", "icon", 1)]
    [TestCase("RMCOuterClothingExternalWebbingBrown", "icon", 1)]
    [TestCase("RMCOuterClothingExternalWebbing", "icon", 1)]
    [TestCase("RMCShoesSnow", "icon", 1)]
    [TestCase("RMCIronOre1", "iron", 1)]
    [TestCase("RMCDiamondOre1", "diamond", 1)]
    [TestCase("RMCUraniumOre1", "uranium", 1)]
    [TestCase("RMCGoldOre1", "gold", 1)]
    [TestCase("RMCCoal1", "coal", 1)]
    [TestCase("RMCSilverOre1", "silver", 1)]
    public async Task MachineUsesCurrentFrameAndAzimuth(string prototype, string state, int frames)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMap"+prototype);
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var sprites = Client.System<SpriteSystem>();
                var transforms = Client.System<SharedTransformSystem>();
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var pose = model.SpriteStates[state];
                Assert.That(pose.Frames.Count, Is.EqualTo(frames));
                var time = .001f;
                for (var i = 0; i < frames; i++)
                {
                    sprites.LayerSetAnimationTime((uid,sprite), 0, time);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(pose.Frames[i].Parts));
                    if (prototype.StartsWith("SolarPanel", StringComparison.Ordinal))
                    {
                        var cable = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapHVCable");
                        var crown = cable.SpriteStates.Values.SelectMany(cableState => cableState.Frames)
                            .SelectMany(frame => frame.Parts).Max(p => p.Max.Z);
                        var bridge = parts.Where(p => p.Label is "Bearing" or "Support axle" or "Axle collars");
                        Assert.That(bridge.Min(p => p.Min.Z), Is.GreaterThan(crown));
                        Assert.That(parts.Count(p => p.Label == "Mounting foot" && p.Min.Z == 0), Is.EqualTo(3));
                    }
                    time += pose.Delays[i];
                }
                var angle = Angle.FromDegrees(37);
                transforms.SetLocalRotation(uid, angle);
                var yaw = (float)transforms.GetWorldRotation(uid).Theta;
                Assert.That(CMU3DSceneLayout.RenderYaw(model, yaw, sprite.NoRotation, sprite.SnapCardinals),
                    Is.EqualTo((float)angle.Theta).Within(.00001f));
                if (prototype.StartsWith("RMCHazardVest", StringComparison.Ordinal))
                {
                    sprites.AddRsiLayer((uid, sprite), state);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}

using System.Linq;
using System.Numerics;
using Content.Client._RMC14.Vehicle;
using Content.Client.CMU14.Lighting;
using Content.Client.Power.Components;
using Content.Client.Viewport;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.Stealth;
using Content.Shared._RMC14.Xenonids.Invisibility;
using Content.Shared.CCVar;
using Content.Shared.CMU14.Lighting;
using Robust.Client.GameObjects;
using Robust.Client.Graphics;
using Robust.Shared.Configuration;
using Robust.Shared.GameObjects;
using Robust.Shared.Graphics;
using Robust.Shared.Map;
using Robust.Shared.Maths;
using Robust.Shared.Physics.Systems;
using Robust.Shared.Prototypes;
using ClientEye = Robust.Shared.Graphics.Eye;
using Content.Client.Graphics;
using Content.Client.CMU14.Lighting.Configuration;
using Robust.Client.ResourceManagement;
using Moq;
using Robust.Shared.ContentPack;
using Robust.Shared.Graphics.RSI;
using Robust.Shared.Utility;
using SixLabors.ImageSharp.PixelFormats;
using Serilog.Events;

namespace Content.IntegrationTests.CMU14.Lighting;

// CMU14 class: content lighting, visibility boundaries, and resource ownership regressions.
[TestFixture]
public sealed class CinematicLightingIntegrationTest : GameTest
{
    [Test]
    public async Task ShaderSourcesAndInheritedEmitterDataLoad()
    {
        await Client.WaitAssertion(() =>
        {
            string[] shaders = ["CMUCinematicEmission", "CMUCinematicDownsample", "CMUCinematicSpill",
                "CMUCinematicAtmosphere", "CMUCinematicSmokeDensity", "CMUCinematicComposite", "CMUCinematicDiagnostic", "CMUCinematicSurfaceComposite", "CMUCinematicLightComposite", "CMUCinematicLightCopy", "CMUCinematicWallReceiver", "CMUCinematicSilhouette", "CMUCinematicContact",
                "CMUCinematicBodyHeight", "CMUCinematicSolid", "CMUCinematicGround", "CMUCinematicContactComposite", "CMUCinematicWaterMaterial", "CMUCinematicWaterReflection", "RMCWaterSubmersion"];
            foreach (var id in shaders)
            {
                using var shader = CProtoMan.Index<ShaderPrototype>(id).InstanceUnique();
                Assert.That(shader.Mutable, Is.True, id);
            }
            using (var pool = new CinematicShaderPool(CProtoMan.Index<ShaderPrototype>("CMUCinematicEmission"), 2))
            {
                var first = pool.Get(0);
                var second = pool.Get(1);
                Assert.That(first, Is.Not.SameAs(second), "Queued sources must not share mutable uniforms.");
                Assert.That(pool.Get(0), Is.SameAs(first), "Steady frames reuse the same source slot.");
                pool.Dispose();
            }
            string[] prototypes = ["RMCLightFixtureAlwaysPowered", "RMCSmallFloodlight", "RMCTallFloodlight",
                "AU14TallFloodlight", "CMUWarshipAlertBeaconRed", "RMCPropCommunicationsConsole", "ExplosionLight",
                "RMCTileFire", "AU14TileFire", "RMCTileFireNapalm", "RMCTileFireBlue", "RMCCampfire", "RMCBrazier", "RMCFireProp",
                "Flare", "CMFlare", "RuMCFlareWhite", "RuMCFlareGreen", "RuMCFlareRedCAS",
                "RMCFlareBullet", "RMCAirFlare", "RuMCAirFlareGreen", "RMCLampGreen",
                "VehicleTank", "VehicleAPC", "VehicleHumvee", "VehicleVan", "VehicleBoxVan",
                "CMUVehicleLowBeam", "CMUVehicleHighBeam", "CMUVehicleSearchlightBeam",
                "CMUVehicleLampGlow", "CMUVehicleInteriorLight", "CMUEmergencyLightbarSlow"];
            foreach (var id in prototypes)
            {
                var entity = CProtoMan.Index<EntityPrototype>(id);
                Assert.That(entity.Components.TryGetValue("CMUCinematicEmitter", out var entry), Is.True, id);
                var emitter = (CMUCinematicEmitterComponent) entry.Component;
                Assert.That(CProtoMan.HasIndex(emitter.Profile), Is.True, id);
            }
            Assert.That(CProtoMan.Index<EntityPrototype>("CMWindowReinforcedAlmayer")
                .Components.ContainsKey("CMUCinematicMaterial"), Is.True);
        });
    }

    [TestCase("composite.swsl")]
    [TestCase("diagnostic.swsl")]
    public async Task CompositeFitsSixteenCombinedTextureUnits(string filename)
    {
        await Client.WaitAssertion(() =>
        {
            var resources = Client.ResolveDependency<IResourceManager>();
            // Clyde starts custom sampler bindings at Texture6. Count declarations
            // from the actual include tree, even those a driver might optimize away.
            var count = Samplers("/Textures/Shaders/CMU14/Cinematic/" + filename);
            Assert.That(count, Is.InRange(1, 10), filename);

            int Samplers(string path)
            {
                var total = 0;
                using var file = resources.ContentFileRead(new ResPath(path));
                using var reader = new System.IO.StreamReader(file);
                while (reader.ReadLine() is { } line)
                {
                    line = line.Trim();
                    if (line.StartsWith("#include \"", System.StringComparison.Ordinal))
                        total += Samplers(line[10..^1]);
                    else if (line.StartsWith("uniform ", System.StringComparison.Ordinal) && line.Contains("sampler2D"))
                        total++;
                }
                return total;
            }
        });
    }

    [Test]
    public async Task AuthoredMasksAndIndependentSurfaceResponsesAreValid()
    {
        await Client.WaitAssertion(() =>
        {
            var cache = Client.ResolveDependency<IResourceCache>();
            var tube = CProtoMan.Index<CMUCinematicEmissionMaskPrototype>("CMUTubeMask");
            var rsi = cache.GetResource<RSIResource>(new Robust.Shared.Utility.ResPath(tube.Rsi)).RSI;
            Assert.That(rsi.Size, Is.EqualTo(tube.FrameSize));
            Assert.That(tube.Directions.Count, Is.EqualTo(4));
            foreach (var region in tube.Directions.Values)
            {
                Assert.That(region.X, Is.GreaterThanOrEqualTo(0));
                Assert.That(region.Y, Is.GreaterThanOrEqualTo(0));
                Assert.That(region.Z, Is.LessThanOrEqualTo(1));
                Assert.That(region.W, Is.LessThanOrEqualTo(1));
                Assert.That((region.Z - region.X) * (region.W - region.Y), Is.InRange(0.001f, 0.04f),
                    "A tube mask must isolate the luminous element, not the full RSI rectangle.");
            }
            var fixture = CProtoMan.Index<CMUCinematicLightProfilePrototype>("CMUFixture");
            Assert.That(fixture.Shape, Is.EqualTo(CMUCinematicSourceShape.Linear));
            Assert.That(fixture.WallMounted, Is.True);
            Assert.That(fixture.Indirect, Is.GreaterThan(0));
            Assert.That(fixture.InnerGlow, Is.GreaterThan(fixture.OuterGlow));
            var asphalt = CProtoMan.Index<CMUCinematicMaterialPrototype>("CMUAsphalt");
            Assert.That(asphalt.RainSensitive, Is.True);
            var opening = CProtoMan.Index<CMUCinematicLightProfilePrototype>("CMUAperture");
            Assert.That(opening.Reflection, Is.Zero);
            Assert.That(opening.RequireLight, Is.True);
            var matte = CProtoMan.Index<CMUCinematicMaterialPrototype>("CMUMatteMetal");
            var polished = CProtoMan.Index<CMUCinematicMaterialPrototype>("CMUPolishedMetal");
            var wet = CProtoMan.Index<CMUCinematicMaterialPrototype>("CMUWetFloor");
            Assert.That(polished.Reflectivity * polished.SpecularStrength,
                Is.GreaterThan(matte.Reflectivity * matte.SpecularStrength * 4));
            Assert.That(polished.Roughness, Is.LessThan(matte.Roughness));
            Assert.That(wet.Stretch, Is.GreaterThan(polished.Stretch));
            var controls = CEntMan.System<CinematicLightingSystem>().Controls;
            controls.Indirect = false;
            controls.Reflections = false;
            Assert.That(controls.Direct && controls.Glow && controls.Atmosphere, Is.True);
            controls.Reset();
            var all = controls.EnabledMask;
            controls.Received = false;
            Assert.That(controls.Contacts, Is.True, "The floor must keep receiving shadows.");
            Assert.That(controls.EnabledMask, Is.EqualTo(63), "Changing only sprite reception preserves the six existing switches.");
            Assert.That(controls.EnabledMask, Is.Not.EqualTo(all), "A/B capture must detect a change to sprite reception.");
            controls.Reset();
            Assert.That(controls.Received, Is.True);
            Assert.That(controls.EnabledMask, Is.EqualTo(all));
        });
    }

    [Test]
    public async Task EachTubeCropContainsAnEmittingStripeInAllFourDirections()
    {
        await Client.WaitAssertion(() =>
        {
            var resources = Client.ResolveDependency<IResourceManager>();
            var mask = CProtoMan.Index<CMUCinematicEmissionMaskPrototype>("CMUTubeMask");
            foreach (var state in new[] { "tube1", "btube1", "ptube1", "bptube1" })
            {
                using var file = resources.ContentFileRead(new ResPath($"{mask.Rsi}/{state}.png"));
                using var image = SixLabors.ImageSharp.Image.Load<Rgba32>(file);
                var size = mask.FrameSize;
                var columns = image.Width / size.X;
                foreach (var (direction, crop) in mask.Directions)
                {
                    var id = direction switch
                    {
                        RsiDirection.North => "CMUIndustrial",
                        RsiDirection.South => "CMUFixture",
                        _ => "CMUTechnicalFixture",
                    };
                    var profile = CProtoMan.Index<CMUCinematicLightProfilePrototype>(id);
                    var startX = (int) direction % columns * size.X;
                    var startY = (int) direction / columns * size.Y;
                    var lit = 0;
                    for (var x = (int) (crop.X * size.X); x < crop.Z * size.X; x++)
                    for (var y = (int) (crop.Y * size.Y); y < crop.W * size.Y; y++)
                    {
                        var pixel = image[startX + x, startY + size.Y - 1 - y];
                        if (pixel.A < 128)
                            continue;
                        var linear = Color.FromSrgb(new Color(pixel.R, pixel.G, pixel.B));
                        var brightness = linear.R * 0.2126f + linear.G * 0.7152f + linear.B * 0.0722f;
                        if (brightness >= profile.Threshold + 0.08f)
                            lit++;
                    }
                    Assert.That(lit, Is.GreaterThanOrEqualTo(12), $"{state} {direction} lost its luminous stripe.");
                }
            }
        });
    }

    [Test]
    public async Task SavedQualitySurvivesTheNewInstallationDefault()
    {
        await Client.WaitAssertion(() =>
        {
            var config = Client.ResolveDependency<IConfigurationManager>();
            var setting = CCVars.CMUCinematicLighting;
            var original = config.GetCVar(setting);
            try
            {
                foreach (var saved in new[] { 0, 1, 2, 4 })
                {
                    using var file = new System.IO.MemoryStream();
                    config.SetCVar(setting, saved);
                    config.SaveToTomlStream(file, [setting.Name]);
                    config.SetCVar(setting, setting.DefaultValue);
                    Assert.That(CEntMan.System<CinematicLightingSystem>().Quality.SurfaceEffects, Is.True);
                    using var reload = new System.IO.MemoryStream(file.ToArray());
                    config.LoadFromTomlStream(reload);
                    Assert.That(config.GetCVar(setting), Is.EqualTo(saved));
                }
            }
            finally
            {
                config.SetCVar(setting, original);
            }
        });
    }

    [Test]
    public async Task PresetsSwitchLiveAndViewportScopeCannotLeakIntoAnotherCameraOrZLevel()
    {
        await Client.WaitAssertion(() =>
        {
            var config = Client.ResolveDependency<IConfigurationManager>();
            var clyde = Client.ResolveDependency<IClyde>();
            var overlays = Client.ResolveDependency<IOverlayManager>();
            var lights = Client.ResolveDependency<ILightManager>();
            var system = CEntMan.System<CinematicLightingSystem>();
            var original = config.GetCVar(CCVars.CMUCinematicLighting);
            var drawLighting = lights.DrawLighting;
            using var first = clyde.CreateViewport(new Vector2i(65, 33));
            using var second = clyde.CreateViewport(new Vector2i(33, 17));
            first.Eye = new ClientEye();
            second.Eye = new ClientEye();
            try
            {
                lights.DrawLighting = true;
                for (var cycle = 0; cycle < 10; cycle++)
                foreach (var quality in new[] { 1, 2, 3, 4, 0 })
                {
                    config.SetCVar(CCVars.CMUCinematicLighting, quality);
                    Assert.That(overlays.HasOverlay<CinematicLightingOverlay>(), Is.EqualTo(quality != 0));
                    Assert.That(overlays.HasOverlay<CinematicSurfaceLightingOverlay>(), Is.EqualTo(quality >= 3));
                    Assert.That(overlays.HasOverlay<CinematicIrradianceOverlay>(), Is.EqualTo(quality >= 2));
                    Assert.That(overlays.HasOverlay<CinematicWaterSurfaceOverlay>(), Is.EqualTo(quality >= 3));
                    Assert.That(overlays.HasOverlay<CinematicShadowOverlay>(), Is.EqualTo(quality >= 3));
                    Assert.That(system.IsEligible(first, lights), Is.False);
                    using (system.BeginViewport(first))
                    {
                        Assert.That(system.IsEligible(first, lights), Is.EqualTo(quality != 0));
                        Assert.That(system.IsEligible(second, lights), Is.False);
                        using (system.BeginViewport(second))
                            Assert.That(system.IsEligible(second, lights), Is.EqualTo(quality != 0));
                        Assert.That(system.IsEligible(first, lights), Is.EqualTo(quality != 0));
                        first.Eye = new ScalingViewport.ZEye { Depth = -1 };
                        Assert.That(system.IsEligible(first, lights), Is.False);
                        first.Eye = new ClientEye();
                    }
                    Assert.That(system.IsEligible(first, lights), Is.False);
                }
                config.SetCVar(CCVars.CMUCinematicLighting, 3);
                using (system.BeginViewport(first))
                {
                    var halfNightVision = new Content.Client._RMC14.NightVision.HalfNightVisionBrightnessOverlay();
                    overlays.AddOverlay(halfNightVision);
                    try
                    {
                        Assert.That(system.IsEligible(first, lights), Is.False, "Partial NV has its own brightness pass.");
                    }
                    finally
                    {
                        overlays.RemoveOverlay(halfNightVision);
                        halfNightVision.Dispose();
                    }
                    Assert.That(system.IsEligible(first, lights), Is.True);
                    lights.DrawLighting = false;
                    Assert.That(system.IsEligible(first, lights), Is.False, "Full night vision retains native presentation.");
                }
            }
            finally
            {
                lights.DrawLighting = drawLighting;
                config.SetCVar(CCVars.CMUCinematicLighting, original);
            }
        });
    }

    [Test]
    public async Task TankCabinExteriorAndExitKeepLightingOnTheViewedMap()
    {
        var map = await Pair.CreateTestMap();
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid tank = default;
        EntityUid passenger = default;
        var config = Client.ResolveDependency<IConfigurationManager>();
        var saved = config.GetCVar(CCVars.CMUCinematicLighting);
        try
        {
            await Client.WaitPost(() => config.SetCVar(CCVars.CMUCinematicLighting, 3));
            await Server.WaitAssertion(() =>
            {
                tank = SEntMan.SpawnEntity("VehicleTank", map.GridCoords);
                Assert.That(Server.System<Content.Shared._RMC14.Vehicle.VehicleSystem>()
                    .TryGetInteriorEntryCoordinates(tank, 0, out var entry), Is.True);
                passenger = SEntMan.SpawnEntity("CMMobHuman", entry);
                Server.PlayerMan.SetAttachedEntity(session, passenger);
            });

            using var viewport = Client.ResolveDependency<IClyde>().CreateViewport(new Vector2i(65, 33));
            foreach (var phase in new[] { "cabin", "exterior", "cabin", "exit" })
            {
                await Server.WaitPost(() =>
                {
                    Server.System<SharedEyeSystem>().SetTarget(passenger, phase == "exterior" ? tank : null);
                    if (phase == "exit")
                        Server.System<SharedTransformSystem>().SetCoordinates(passenger, map.GridCoords);
                });
                await Pair.RunUntilSynced();
                await Pair.RunTicksSync(14);
                await Client.WaitAssertion(() =>
                {
                    var body = ToClientUid(passenger);
                    var target = CEntMan.GetComponent<Robust.Shared.GameObjects.EyeComponent>(body).Target ?? body;
                    var coords = Client.System<SharedTransformSystem>().GetMapCoordinates(target);
                    var eye = new ClientEye { Position = coords };
                    viewport.Eye = eye;
                    var system = Client.System<CinematicLightingSystem>();
                    using var scope = system.BeginViewport(viewport);
                    Assert.That(system.IsEligible(viewport, Client.ResolveDependency<ILightManager>()), Is.True, phase);
                    Assert.That(config.GetCVar(CCVars.CMUCinematicLighting), Is.EqualTo(3));
                    Assert.That(coords.MapId == map.MapId, Is.EqualTo(phase != "cabin"), phase);
                    var lamp = CEntMan.SpawnEntity("CMUVehicleInteriorLight", coords);
                    try
                    {
                        var sources = new List<CinematicLightSource>();
                        system.CollectSources(coords.MapId, Box2.CenteredAround(coords.Position, new Vector2(14)), eye, sources);
                        Assert.That(sources.Any(s => s.Uid == lamp && s.Energy > 0f), Is.True, phase);
                    }
                    finally
                    {
                        CEntMan.DeleteEntity(lamp);
                    }
                });
            }
        }
        finally
        {
            await Client.WaitPost(() => config.SetCVar(CCVars.CMUCinematicLighting, saved));
            await Server.WaitPost(() =>
            {
                Server.PlayerMan.SetAttachedEntity(session, previous);
                if (SEntMan.EntityExists(passenger))
                    SEntMan.DeleteEntity(passenger);
                if (SEntMan.EntityExists(tank))
                    SEntMan.DeleteEntity(tank);
            });
        }
    }

    [Test]
    public async Task VendorDisplayFollowsPowerAndDamageIndependentlyOfNativeBulb()
    {
        var map = await Pair.CreateTestMap();
        NetEntity grid = default;
        await Server.WaitPost(() =>
        {
            Server.PlayerMan.SetAttachedEntity(ServerSession!, map.Grid.Owner);
            grid = SEntMan.GetNetEntity(map.Grid.Owner);
        });
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            var config = Client.ResolveDependency<IConfigurationManager>();
            var saved = config.GetCVar(CCVars.CMUCinematicLighting);
            var system = CEntMan.System<CinematicLightingSystem>();
            var lights = CEntMan.System<SharedPointLightSystem>();
            var coords = CEntMan.System<SharedTransformSystem>().GetMapCoordinates(CEntMan.GetEntity(grid));
            var eye = new ClientEye { Position = coords };
            var bounds = Box2.CenteredAround(coords.Position, new Vector2(18));
            var sources = new List<CinematicLightSource>();
            try
            {
                config.SetCVar(CCVars.CMUCinematicLighting, 3);
                foreach (var id in new[] { "CMVendorCola", "CMVendorSnack", "CMVendorCoffee" })
                {
                    var uid = CEntMan.SpawnAtPosition(id, new EntityCoordinates(CEntMan.GetEntity(grid), map.GridCoords.Position));
                    try
                    {
                        var receiver = CEntMan.GetComponent<ApcPowerReceiverComponent>(uid);
                        var vendor = CEntMan.GetComponent<Content.Shared.VendingMachines.Components.VendingMachineComponent>(uid);
                        var light = CEntMan.GetComponent<PointLightComponent>(uid);
                        receiver.Powered = true;
                        lights.SetEnabled(uid, false, light);
                        system.CollectSources(coords.MapId, bounds, eye, sources);
                        Assert.That(sources.Count(s => s.Uid == uid && s.Energy > 0), Is.EqualTo(1), id);
                        Assert.That(light.Enabled, Is.False, id);
                        lights.SetEnabled(uid, true, light);
                        system.CollectSources(coords.MapId, bounds, eye, sources);
                        Assert.That(sources.Count(s => s.Uid == uid), Is.EqualTo(1), id);
                        var display = sources.Single(s => s.Uid == uid);
                        Assert.That(display.Radius, Is.EqualTo(display.Profile.Radius), id);
                        lights.SetContainerOccluded(uid, true, light);
                        system.CollectSources(coords.MapId, bounds, eye, sources);
                        Assert.That(sources.Any(s => s.Uid == uid), Is.False, id);
                        lights.SetContainerOccluded(uid, false, light);
                        vendor.Broken = true;
                        system.CollectSources(coords.MapId, bounds, eye, sources);
                        Assert.That(sources.Any(s => s.Uid == uid), Is.False, id);
                        vendor.Broken = false;
                        receiver.Powered = false;
                        system.CollectSources(coords.MapId, bounds, eye, sources);
                        Assert.That(sources.Any(s => s.Uid == uid), Is.False, id);
                        receiver.Powered = true;
                        system.CollectSources(coords.MapId, bounds, eye, sources);
                        Assert.That(sources.Any(s => s.Uid == uid), Is.True, id);
                    }
                    finally
                    {
                        CEntMan.DeleteEntity(uid);
                    }
                }
            }
            finally
            {
                config.SetCVar(CCVars.CMUCinematicLighting, saved);
            }
        });
        await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(ServerSession!, null));
    }

    [Test]
    public async Task CashVendorReplacementsKeepTheirDisplaysAcrossCameraChanges()
    {
        var map = await Pair.CreateTestMap();
        // These cash machines replace the map's original vendors at round start.
        (string Id, string Profile)[] replacements =
        [
            ("AU14CashVendorSodas", "CMUVendorRed"),
            ("CMUCashVendorColaResearch", "CMUVendorRed"),
            ("CMUCashVendorColaSPP", "CMUVendorRed"),
            ("CMUCashVendorSodaSoviet", "CMUVendor"),
            ("AU14CashVendorSnackMachine", "CMUVendor"),
            ("CMUCashVendorSnackSimple", "CMUVendor"),
            ("AU14CashVendorHotDrinks", "CMUVendor"),
            ("CMUCashVendorCoffeeSimple", "CMUVendor"),
        ];
        var vendors = new List<NetEntity>();
        await Server.WaitPost(() =>
        {
            Server.PlayerMan.SetAttachedEntity(ServerSession!, map.Grid.Owner);
            foreach (var (id, _) in replacements)
                vendors.Add(SEntMan.GetNetEntity(SSpawnAtPosition(id, map.GridCoords)));
        });
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            var config = Client.ResolveDependency<IConfigurationManager>();
            var saved = config.GetCVar(CCVars.CMUCinematicLighting);
            var system = CEntMan.System<CinematicLightingSystem>();
            var coords = CEntMan.System<SharedTransformSystem>().GetMapCoordinates(CEntMan.GetEntity(vendors[0]));
            var sources = new List<CinematicLightSource>();
            try
            {
                config.SetCVar(CCVars.CMUCinematicLighting, 3);
                foreach (var offset in new[] { -5f, 0f, 5f, 0f })
                {
                    var eye = new ClientEye { Position = new MapCoordinates(coords.Position + Vector2.UnitX * offset, coords.MapId) };
                    var bounds = Box2.CenteredAround(eye.Position.Position, new Vector2(18));
                    system.CollectSources(coords.MapId, bounds, eye, sources);
                    for (var i = 0; i < vendors.Count; i++)
                    {
                        var uid = CEntMan.GetEntity(vendors[i]);
                        var (id, profile) = replacements[i];
                        Assert.That(sources.Count(s => s.Uid == uid && s.Profile.ID == profile && s.Energy > 0),
                            Is.EqualTo(1), id);
                        Assert.That(CEntMan.HasComponent<PointLightComponent>(uid), Is.False, id);
                    }
                }
            }
            finally
            {
                config.SetCVar(CCVars.CMUCinematicLighting, saved);
            }
        });
        await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(ServerSession!, null));
    }

    [Test]
    public async Task FlareAndHeadlightFollowTheNativeSwitchAndLens()
    {
        var map = await Pair.CreateTestMap();
        NetEntity grid = default;
        await Server.WaitPost(() =>
        {
            Server.PlayerMan.SetAttachedEntity(ServerSession!, map.Grid.Owner);
            grid = SEntMan.GetNetEntity(map.Grid.Owner);
        });
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            var config = Client.ResolveDependency<IConfigurationManager>();
            var saved = config.GetCVar(CCVars.CMUCinematicLighting);
            var system = CEntMan.System<CinematicLightingSystem>();
            var lights = CEntMan.System<SharedPointLightSystem>();
            var transform = CEntMan.System<SharedTransformSystem>();
            var coords = transform.GetMapCoordinates(CEntMan.GetEntity(grid));
            var eye = new ClientEye { Position = coords };
            var sources = new List<CinematicLightSource>();
            var bounds = Box2.CenteredAround(coords.Position, new Vector2(18));
            try
            {
                config.SetCVar(CCVars.CMUCinematicLighting, 3);
                foreach (var id in new[] { "CMFlare", "RuMCFlareGreen", "CMUVehicleHighBeam", "RMCLampGreen",
                             "RMCFireProp", "RMCCampfire", "RMCTileFireForever", "RMCTileFireBlue" })
                {
                    var uid = CEntMan.SpawnEntity(id, coords);
                    try
                    {
                        var light = CEntMan.GetComponent<PointLightComponent>(uid);
                        lights.SetEnabled(uid, false, light);
                        system.CollectSources(coords.MapId, bounds, eye, sources);
                        Assert.That(sources.Any(s => s.Uid == uid), Is.False, id);
                        lights.SetEnabled(uid, true, light);
                        transform.SetWorldRotationNoLerp(uid, Angle.FromDegrees(90));
                        system.CollectSources(coords.MapId, bounds, eye, sources);
                        var active = sources.Single(s => s.Uid == uid);
                        Assert.That(active.Energy, Is.Positive, id);
                        Assert.That(active.NativeColor, Is.EqualTo(light.Color), id);
                        // Anchored fires snap to tile centres on spawn.
                        var expected = transform.GetMapCoordinates(uid).Position + Angle.FromDegrees(90).RotateVec(light.Offset);
                        Assert.That(Vector2.Distance(active.Position, expected), Is.LessThan(0.001f), id);
                    }
                    finally
                    {
                        CEntMan.DeleteEntity(uid);
                    }
                }
            }
            finally
            {
                config.SetCVar(CCVars.CMUCinematicLighting, saved);
            }
        });
        await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(ServerSession!, null));
    }

    [Test]
    public async Task ExistingLightAndPowerStatesImmediatelyGateEmissionIncludingChildBeacons()
    {
        var testMap = await Pair.CreateTestMap();
        NetEntity fixtureNet = default;
        await Server.WaitPost(() =>
        {
            Server.PlayerMan.SetAttachedEntity(ServerSession!, testMap.Grid.Owner);
            var fixture = SEntMan.SpawnEntity("RMCLightFixtureAlwaysPowered", testMap.GridCoords);
            fixtureNet = SEntMan.GetNetEntity(fixture);
        });
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            var config = Client.ResolveDependency<IConfigurationManager>();
            var original = config.GetCVar(CCVars.CMUCinematicLighting);
            config.SetCVar(CCVars.CMUCinematicLighting, 3);
            var fixture = CEntMan.GetEntity(fixtureNet);
            var xform = CEntMan.GetComponent<TransformComponent>(fixture);
            var transform = CEntMan.System<SharedTransformSystem>();
            var coords = transform.GetMapCoordinates(fixture);
            var eye = new ClientEye { Position = coords };
            var sources = new List<CinematicLightSource>();
            var system = CEntMan.System<CinematicLightingSystem>();
            var lights = CEntMan.System<SharedPointLightSystem>();
            var native = CEntMan.GetComponent<PointLightComponent>(fixture);
            var radius = native.Radius;
            var beacon = CEntMan.SpawnEntity("CMUWarshipAlertBeaconRed", coords);
            transform.SetParent(beacon, fixture);
            transform.SetLocalPosition(beacon, Vector2.Zero);
            var receiver = CEntMan.AddComponent<ApcPowerReceiverComponent>(fixture);
            receiver.NetSyncEnabled = false;
            receiver.NeedsPower = true;
            receiver.Powered = true;
            var renderedSprite = CEntMan.GetComponent<SpriteComponent>(fixture);
            var spriteColor = renderedSprite.Color;
            var sprites = CEntMan.System<SpriteSystem>();
            var materialFrame = new CinematicRenderContext(CProtoMan, Client.ResolveDependency<IResourceCache>());
            materialFrame.Map = coords.MapId;
            var materials = new CinematicMaterialRenderer(CEntMan, CProtoMan,
                Client.ResolveDependency<ITileDefinitionManager>(), materialFrame);
            var beaconTransform = CEntMan.GetComponent<TransformComponent>(beacon);
            try
            {
                Collect();
                Assert.That(sources.Exists(source => source.Uid == fixture), Is.True);
                Assert.That(sources.Exists(source => source.Uid == beacon), Is.True);
                var beaconLight = CEntMan.GetComponent<PointLightComponent>(beacon);
#pragma warning disable RA0002 // Set animation-owned state explicitly in this headless regression fixture.
                beaconLight.Rotation = Angle.FromDegrees(37);
#pragma warning restore RA0002
                Collect();
                Assert.That(sources.Find(source => source.Uid == beacon).Rotation, Is.EqualTo(beaconLight.Rotation),
                    "Cinematic beams must follow the live native animation, not just the entity transform.");
#pragma warning disable RA0002 // Exercise the native mount-relative mask mode without changing its production prototype.
                beaconLight.MaskAutoRotate = true;
#pragma warning restore RA0002
                transform.SetLocalRotation(beacon, Angle.FromDegrees(29));
                Collect();
                Assert.That(sources.Find(source => source.Uid == beacon).Rotation,
                    Is.EqualTo(beaconLight.Rotation + transform.GetWorldRotation(beacon)),
                    "A directional native mask must retain its own rotation plus the mounted pose.");
                Assert.That(materials.VisibleSurface(beacon, beaconTransform), Is.True);
                var modelSource = sources.Find(source => source.Uid == fixture);
                Assert.That(modelSource.NativeColor, Is.EqualTo(native.Color));
                Assert.That(modelSource.NativeEnergy, Is.EqualTo(native.Energy));
                Assert.That(modelSource.NativeRadius, Is.EqualTo(native.Radius));
                sprites.SetContainerOccluded((fixture, renderedSprite), true);
                Collect();
                Assert.That(sources.Exists(source => source.Uid == fixture), Is.True,
                    "A container can pass native light while hiding the standalone item sprite.");
                Assert.That(sources.Find(source => source.Uid == fixture).Sprite, Is.Null,
                    "A held light must not duplicate its item sprite over the actor.");
                lights.SetContainerOccluded(fixture, true, native);
                Collect();
                Assert.That(sources.Exists(source => source.Uid == fixture || source.Uid == beacon), Is.False);
                lights.SetContainerOccluded(fixture, false, native);
                sprites.SetContainerOccluded((fixture, renderedSprite), false);
                Collect();
                var rotation = transform.GetWorldRotation(fixture);
                Assert.That(sources.Find(source => source.Uid == fixture).Position,
                    Is.EqualTo(coords.Position + rotation.RotateVec(native.Offset)),
                    "Match Clyde's light origin exactly: a 0.016m bias can move RMC fixtures inside a wall.");
                var spriteRotation = renderedSprite.NoRotation ? -eye.Rotation : rotation;
                var expectedEmission = coords.Position + spriteRotation.RotateVec(renderedSprite.Offset);
                Assert.That(sources.Find(source => source.Uid == fixture).EmissionPosition,
                    Is.EqualTo(expectedEmission), "RMC wall-light sprite offsets must not detach bloom from the lamp.");
                sprites.SetColor((fixture, renderedSprite), spriteColor.WithAlpha(0f));
                Collect();
                Assert.That(sources.Exists(source => source.Uid == fixture || source.Uid == beacon), Is.False,
                    "A hidden parent must not disclose itself through a child emitter.");
                Assert.That(materials.VisibleSurface(beacon, beaconTransform), Is.False,
                    "A hidden parent must not disclose itself through a child material footprint either.");
                sprites.SetColor((fixture, renderedSprite), spriteColor);
                lights.SetEnabled(fixture, false, native);
                Collect();
                Assert.That(sources.Exists(source => source.Uid == fixture || source.Uid == beacon), Is.False);
                lights.SetEnabled(fixture, true, native);
                receiver.Powered = false;
                Collect();
                Assert.That(sources.Exists(source => source.Uid == fixture || source.Uid == beacon), Is.False);
                receiver.Powered = true;
                Collect();
                Assert.That(sources.Exists(source => source.Uid == fixture), Is.True);
                system.CollectSources(new MapId(int.MaxValue), Box2.CenteredAround(coords.Position, new Vector2(20)), eye, sources);
                Assert.That(sources, Is.Empty, "A viewport never reads sources from another map or Z level.");
                Assert.That(native.Radius, Is.EqualTo(radius), "Cosmetic presets must not modify native light radius.");
            }
            finally
            {
                CEntMan.DeleteEntity(beacon);
                CEntMan.RemoveComponent<ApcPowerReceiverComponent>(fixture);
                lights.SetContainerOccluded(fixture, false, native);
                sprites.SetContainerOccluded((fixture, renderedSprite), false);
                lights.SetEnabled(fixture, true, native);
                sprites.SetColor((fixture, renderedSprite), spriteColor);
                config.SetCVar(CCVars.CMUCinematicLighting, original);
            }

            void Collect() => system.CollectSources(xform.MapID,
                Box2.CenteredAround(coords.Position, new Vector2(20)), eye, sources);
        });
        await Server.WaitPost(() =>
        {
            SEntMan.DeleteEntity(SEntMan.GetEntity(fixtureNet));
            Server.PlayerMan.SetAttachedEntity(ServerSession!, null);
        });
    }

    [Test]
    public async Task SmokeAccumulatesVisibleLayersAndDropsHiddenCloudsImmediately()
    {
        var map = await Pair.CreateTestMap();
        NetEntity grid = default;
        await Server.WaitPost(() =>
        {
            Server.PlayerMan.SetAttachedEntity(ServerSession!, map.Grid.Owner);
            grid = SEntMan.GetNetEntity(map.Grid.Owner);
        });
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            var coords = new EntityCoordinates(CEntMan.GetEntity(grid), map.GridCoords.Position);
            var origin = CEntMan.System<SharedTransformSystem>().ToMapCoordinates(coords);
            var clyde = Client.ResolveDependency<IClyde>();
            using var viewport = clyde.CreateViewport(new Vector2i(256, 192));
            viewport.Eye = new ClientEye { Position = origin };
            using var resources = new CinematicViewportResources(clyde, CEntMan, CProtoMan,
                Client.ResolveDependency<IResourceCache>(), Client.ResolveDependency<ITileDefinitionManager>(),
                Client.ResolveDependency<IConfigurationManager>(), CinematicLightingQuality.For(3));
            resources.EnsureSize(viewport.Size, origin.MapId);
            resources.Frame.Viewport = viewport;
            resources.Frame.Map = origin.MapId;
            resources.Frame.Bounds = new Box2Rotated(Box2.CenteredAround(origin.Position, new Vector2(8)), Angle.Zero);
            var first = CEntMan.SpawnEntity("CMUSmokeGrenade", coords);
            var second = CEntMan.SpawnEntity("CMUSmokeGrenade", coords);
            try
            {
                var atmosphere = resources.Atmosphere!;
                var sprites = CEntMan.System<SpriteSystem>();
                var both = atmosphere.CollectSmoke();
                sprites.SetVisible((first, CEntMan.GetComponent<SpriteComponent>(first)), false);
                var one = atmosphere.CollectSmoke();
                Assert.That(one, Is.Positive);
                Assert.That(both, Is.EqualTo(2 * one));
                sprites.SetContainerOccluded((second, CEntMan.GetComponent<SpriteComponent>(second)), true);
                Assert.That(atmosphere.CollectSmoke(), Is.Zero);
            }
            finally
            {
                CEntMan.DeleteEntity(first);
                CEntMan.DeleteEntity(second);
            }
        });
        await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(ServerSession!, null));
    }

    [Test]
    public async Task WaterCoverageRejectsHiddenSpritesAndAnyLayerAtOrAboveCarpets()
    {
        var testMap = await Pair.CreateTestMap();
        NetEntity waterNet = default;
        await Server.WaitPost(() =>
        {
            Server.PlayerMan.SetAttachedEntity(ServerSession!, testMap.Grid.Owner);
            waterNet = SEntMan.GetNetEntity(SEntMan.SpawnEntity("RMCEntityDesertWaterShallow", testMap.GridCoords));
        });
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            var water = CEntMan.GetEntity(waterNet);
            var coords = CEntMan.System<SharedTransformSystem>().GetMapCoordinates(water);
            var sprite = CEntMan.GetComponent<SpriteComponent>(water);
            var sprites = CEntMan.System<SpriteSystem>();
            var clyde = Client.ResolveDependency<IClyde>();
            using var viewport = clyde.CreateViewport(new Vector2i(65, 33));
            viewport.Eye = new ClientEye { Position = coords };
            using var resources = new CinematicViewportResources(clyde, CEntMan, CProtoMan,
                Client.ResolveDependency<IResourceCache>(), Client.ResolveDependency<ITileDefinitionManager>(),
                Client.ResolveDependency<IConfigurationManager>(), CinematicLightingQuality.For(3));
            resources.EnsureSize(viewport.Size, coords.MapId);
            resources.Frame.Viewport = viewport;
            resources.Frame.Map = coords.MapId;
            resources.Frame.Bounds = new Box2Rotated(Box2.CenteredAround(coords.Position, new Vector2(10)), Angle.Zero);
            var drawing = new Mock<DrawingHandleWorld>(MockBehavior.Loose, Texture.White);
            drawing.Setup(h => h.RenderInRenderTarget(It.IsAny<IRenderTarget>(), It.IsAny<Action>(), It.IsAny<Color?>()))
                .Callback((IRenderTarget _, Action draw, Color? _) => draw());
            resources.Frame.Handle = drawing.Object;
            Draw();
            Assert.That(resources.Water!.LayerCount, Is.GreaterThan(0), "Real native water must receive material data.");
            Assert.That(resources.Water.ContainsReceiver(water), Is.True);
            sprites.SetDrawDepth((water, sprite), (int) Content.Shared.DrawDepth.DrawDepth.FloorTiles);
            Draw();
            Assert.That(resources.Water.LayerCount, Is.Zero, "The late pass must never paint over carpet/actor layers.");
            Assert.That(resources.Water.ContainsReceiver(water), Is.False);
            sprites.SetDrawDepth((water, sprite), (int) Content.Shared.DrawDepth.DrawDepth.BelowFloor);
            sprites.SetVisible((water, sprite), false);
            Draw();
            Assert.That(resources.Water.LayerCount, Is.Zero);
            sprites.SetVisible((water, sprite), true);
            sprites.SetContainerOccluded((water, sprite), true);
            Draw();
            Assert.That(resources.Water.LayerCount, Is.Zero);
            sprites.SetContainerOccluded((water, sprite), false);
            sprites.SetColor((water, sprite), Color.White.WithAlpha(0));
            Draw();
            Assert.That(resources.Water.LayerCount, Is.Zero);
            sprites.SetColor((water, sprite), Color.White);
            Draw();
            Assert.That(resources.Water.LayerCount, Is.GreaterThan(0));
            return;

            // Exercise the real water collector/draw callback. Moq cannot proxy the unrelated
            // tile batch's ReadOnlySpan argument; that is not part of this receiver contract.
            void Draw() => resources.Frame.Render(resources.Materials!, resources.Water!.DrawMask,
                CinematicRenderContext.ClearColor);
        });
        await Server.WaitPost(() =>
        {
            SEntMan.DeleteEntity(SEntMan.GetEntity(waterNet));
            Server.PlayerMan.SetAttachedEntity(ServerSession!, null);
        });
    }

    [TestCase(3)]
    [TestCase(4)]
    public async Task CrowdedFloorKeepsEveryLitSilhouetteAndGratingOverASeparateOpening(int quality)
    {
        const int count = 270;
        var map = await Pair.CreateTestMap();
        var items = new List<NetEntity>();
        await Server.WaitPost(() =>
        {
            Server.PlayerMan.SetAttachedEntity(ServerSession!, map.Grid.Owner);
            for (var i = 0; i < count; i++)
                items.Add(SEntMan.GetNetEntity(SEntMan.SpawnEntity("CMWeaponPistolM1984Empty", map.GridCoords)));
        });
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            var origin = CEntMan.System<SharedTransformSystem>().GetMapCoordinates(CEntMan.GetEntity(items[0]));
            var clyde = Client.ResolveDependency<IClyde>();
            using var viewport = clyde.CreateViewport(new Vector2i(256, 192));
            viewport.Eye = new ClientEye { Position = origin };
            using var resources = new CinematicViewportResources(clyde, CEntMan, CProtoMan,
                Client.ResolveDependency<IResourceCache>(), Client.ResolveDependency<ITileDefinitionManager>(),
                Client.ResolveDependency<IConfigurationManager>(), CinematicLightingQuality.For(quality));
            resources.EnsureSize(viewport.Size, origin.MapId);
            var frame = resources.Frame;
            frame.Viewport = viewport;
            frame.Map = origin.MapId;
            frame.Bounds = new Box2Rotated(Box2.CenteredAround(origin.Position, new Vector2(8)), Angle.Zero);
            frame.WorldX = Vector2.UnitX * 8;
            frame.WorldY = Vector2.UnitY * 6;
            var drawing = new Mock<DrawingHandleWorld>(MockBehavior.Loose, Texture.White);
            // Collect the live sprite tree without submitting a span to the mock GPU.
            drawing.Setup(h => h.RenderInRenderTarget(It.Is<IRenderTarget>(t => t != resources.Blockers), It.IsAny<Action>(), It.IsAny<Color?>()))
                .Callback((IRenderTarget _, Action draw, Color? _) => draw());
            frame.Handle = drawing.Object;
            var caster = CEntMan.GetComponent<TransformComponent>(CEntMan.GetEntity(items[0]));
            var at = origin.Position + Vector2.UnitX * 2;
            var profile = CProtoMan.Index<CMUCinematicLightProfilePrototype>("CMUFloodlight");
            frame.Sources.Add(new CinematicLightSource(caster.GridUid!.Value, at, at, 6, Color.White, 1,
                Angle.Zero, null, profile, 1, caster.GridUid, null, at, Angle.Zero, Color.White, 6, 1, 1, 1));
            var contacts = resources.Contact!;
            var initialBytes = resources.TargetBytes;
            contacts.Render(resources.Blockers, resources.Silhouettes!);
            Assert.That(contacts.CasterCount, Is.EqualTo(count));
            Assert.That(contacts.DetailedCount, Is.EqualTo(count));
            Assert.That(contacts.CastCount, Is.EqualTo(count), "Every item casts under the lamp.");
            Assert.That(contacts.ExtraPageCount, Is.EqualTo(2));
            Assert.That(resources.TargetBytes, Is.GreaterThan(initialBytes));
            contacts.Render(resources.Blockers, resources.Silhouettes!);
            Assert.That(contacts.AtlasUpdates, Is.Zero);
            Assert.That(contacts.ProjectionBuilds, Is.Zero);
            var first = CEntMan.GetEntity(items[0]);
            var sprites = CEntMan.System<SpriteSystem>();
            sprites.SetVisible((first, CEntMan.GetComponent<SpriteComponent>(first)), false);
            resources.Contact.Render(resources.Blockers, resources.Silhouettes!);
            Assert.That(contacts.DetailedCount, Is.EqualTo(count - 1));
            Assert.That(contacts.CastCount, Is.EqualTo(count - 1));
            Assert.That(contacts.AtlasUpdates, Is.Zero, "Removing one item must not repack the atlas.");

            foreach (var item in items.Skip(2))
            {
                var entity = CEntMan.GetEntity(item);
                sprites.SetVisible((entity, CEntMan.GetComponent<SpriteComponent>(entity)), false);
            }
            for (var i = 0; i < 180; i++)
                contacts.Render(resources.Blockers, resources.Silhouettes!);
            Assert.That(resources.TargetBytes, Is.EqualTo(initialBytes));
            Assert.That(contacts.DetailedCount, Is.EqualTo(1));
            Assert.That(contacts.CastCount, Is.EqualTo(1));

            var deck = CEntMan.SpawnEntity("CMCatwalk", new MapCoordinates(origin.Position + Vector2.UnitX * 3, origin.MapId));
            try
            {
                var transform = CEntMan.GetComponent<TransformComponent>(deck);
                var sprite = CEntMan.GetComponent<SpriteComponent>(deck);
                resources.Material!.CollectDeck(deck, sprite, transform);
                var layers = resources.Material.DeckLayerCount;
                Assert.That(layers, Is.Positive, "A grating above a gap needs its own alpha mask.");
                sprites.SetVisible((deck, sprite), false);
                resources.Material.CollectDeck(deck, sprite, transform);
                Assert.That(resources.Material.DeckLayerCount, Is.EqualTo(layers));
            }
            finally
            {
                CEntMan.DeleteEntity(deck);
            }
        });
        await Server.WaitPost(() =>
        {
            foreach (var item in items)
                SEntMan.DeleteEntity(SEntMan.GetEntity(item));
            Server.PlayerMan.SetAttachedEntity(ServerSession!, null);
        });
    }

    [Test]
    public Task OffsetTrafficLightCastsFromItsBaseUnderTwoLamps() =>
        CheckShadowGeometry("RMCTrafficLight", upright: true);

    [TestCase("CMTable")]
    [TestCase("CMChair")]
    [TestCase("RMCBarrelRed")]
    [TestCase("RMCTankReagentFuel")]
    [TestCase("RMCBarricadeHybrisaPlasticRoadBarrierBlue")]
    [TestCase("RuMCVehicleCLFTank")]
    [TestCase("CMMobRat")]
    [TestCase("MobHumanDummy")]
    [TestCase("CMWeaponPistolM1984Empty")]
    [TestCase("RMCWeaponRifleM54C")]
    public Task FloorShadowsStayAttachedToTheSprite(string prototype) =>
        CheckShadowGeometry(prototype, upright: false);

    [TestCase("CMMobHuman")]
    [TestCase("CMXenoLurker")]
    public Task InvisibilitySuppressesContactAndBothShadowsUntilRevealed(string prototype) =>
        CheckShadowGeometry(prototype, upright: false);

    private async Task CheckShadowGeometry(string prototype, bool upright)
    {
        var testMap = await Pair.CreateTestMap();
        NetEntity casterNet = default;
        await Server.WaitPost(() =>
        {
            Server.PlayerMan.SetAttachedEntity(ServerSession!, testMap.Grid.Owner);
            casterNet = SEntMan.GetNetEntity(SEntMan.SpawnEntity(prototype, testMap.GridCoords));
        });
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            var caster = CEntMan.GetEntity(casterNet);
            var sprite = CEntMan.GetComponent<SpriteComponent>(caster);
            var coords = CEntMan.System<SharedTransformSystem>().GetMapCoordinates(caster);
            var xform = CEntMan.GetComponent<TransformComponent>(caster);
            if (prototype == "RuMCVehicleCLFTank")
            {
                CEntMan.System<SharedTransformSystem>().SetWorldRotation(caster, Angle.FromDegrees(-90));
                CEntMan.System<VehicleExactCardinalDirectionSystem>().FrameUpdate(0f);
                Assert.That(sprite.DirectionOverride, Is.EqualTo(Direction.West));
            }
            else if (prototype == "RMCWeaponRifleM54C")
            {
                // Sleeping ground items on a grid are still visible after CollisionWake disables collision.
                CEntMan.System<SharedPhysicsSystem>().SetCanCollide(caster, false);
            }
            var clyde = Client.ResolveDependency<IClyde>();
            using var viewport = clyde.CreateViewport(new Vector2i(256, 192));
            viewport.Eye = new ClientEye { Position = coords };
            using var resources = new CinematicViewportResources(clyde, CEntMan, CProtoMan,
                Client.ResolveDependency<IResourceCache>(), Client.ResolveDependency<ITileDefinitionManager>(),
                Client.ResolveDependency<IConfigurationManager>(), CinematicLightingQuality.For(3));
            resources.EnsureSize(viewport.Size, coords.MapId);
            var frame = resources.Frame;
            frame.Viewport = viewport;
            frame.Map = coords.MapId;
            frame.Bounds = new Box2Rotated(Box2.CenteredAround(coords.Position, new Vector2(8)), Angle.Zero);
            frame.WorldX = Vector2.UnitX * 8f;
            frame.WorldY = Vector2.UnitY * 6f;
            var drawing = new Mock<DrawingHandleWorld>(MockBehavior.Loose, Texture.White);
            drawing.Setup(h => h.RenderInRenderTarget(It.IsAny<IRenderTarget>(), It.IsAny<Action>(), It.IsAny<Color?>()))
                .Callback((IRenderTarget _, Action draw, Color? _) => draw());
            var quads = new List<Box2>();
            drawing.Setup(h => h.DrawRect(It.IsAny<Box2>(), It.IsAny<Color>(), true))
                .Callback((Box2 box, Color _, bool _) => quads.Add(box));
            frame.Handle = drawing.Object;
            var profile = CProtoMan.Index<CMUCinematicLightProfilePrototype>("CMUFloodlight");
            frame.Sources.Add(Lamp(xform.GridUid!.Value, Vector2.UnitX * 2));
            frame.Sources.Add(Lamp(xform.MapUid!.Value, -Vector2.UnitX * 2));
            Draw();
            if (prototype is "CMMobHuman" or "CMXenoLurker")
            {
                var xeno = prototype == "CMXenoLurker";
                if (xeno)
                    Assert.That(CEntMan.HasComponent<XenoTurnInvisibleComponent>(caster), Is.True);
                else
                    CEntMan.EnsureComponent<EntityTurnInvisibleComponent>(caster);

                Draw();
                Assert.That(quads, Has.Count.EqualTo(3), "The ability alone must not hide a visible actor.");
                if (xeno)
                    CEntMan.AddComponent<XenoActiveInvisibleComponent>(caster);
                else
                    CEntMan.AddComponent<EntityActiveInvisibleComponent>(caster);

                Draw();
                Assert.That(resources.Contact!.CastCount, Is.Zero, "A cloak must drop both cached projections.");
                Assert.That(quads, Is.Empty, "No contact at the feet may reveal the cloaked actor.");

                if (xeno)
                    CEntMan.RemoveComponent<XenoActiveInvisibleComponent>(caster);
                else
                    CEntMan.RemoveComponent<EntityActiveInvisibleComponent>(caster);

                Draw();
                Assert.That(quads, Has.Count.EqualTo(3), "Revealing the actor restores contact and both shadows.");
                return;
            }
            if (prototype == "MobHumanDummy")
            {
                Assert.That(resources.Contact!.DetailedCount, Is.GreaterThan(0));
                Assert.That(resources.Contact.CastCount, Is.GreaterThanOrEqualTo(2),
                    "An outfittable world mannequin must cast from both sides without a mob state.");
                Assert.That(quads, Has.Count.EqualTo(3));
                var foot = quads[0].Center - (coords.Position + sprite.Offset);
                Assert.That(MathF.Abs(foot.X), Is.LessThan(0.01f));
                Assert.That(foot.Y, Is.InRange(-0.51f, -0.25f), "The contact belongs at the boots.");
                CEntMan.System<SpriteSystem>().SetVisible((caster, sprite), false);
                Draw();
                Assert.That(resources.Contact.CastCount, Is.Zero);
                Assert.That(quads, Is.Empty);
                return;
            }
            if (upright)
            {
                Assert.That(quads, Has.Count.EqualTo(3), "Contact plus two opposing projections.");
                Assert.That(Vector2.Distance(quads[0].Center, coords.Position), Is.LessThan(0.001f),
                    "The off-centre 64px art must not move the pole base.");
            }
            else if (prototype is "CMTable" or "CMChair" or "RMCBarrelRed" or "RMCTankReagentFuel"
                     or "RMCBarricadeHybrisaPlasticRoadBarrierBlue")
            {
                Assert.That(quads, Has.Count.EqualTo(3), "One contact and one union of parts per lamp.");
                var root = quads[0].Center;
                if (prototype == "RMCBarricadeHybrisaPlasticRoadBarrierBlue")
                    Assert.That(Vector2.Distance(root, coords.Position), Is.EqualTo(0.375f).Within(0.01f));
                else
                    Assert.That(Math.Abs(root.X - coords.Position.X), Is.LessThan(0.05f));
                Assert.That(quads[1].Width, Is.GreaterThan(quads[0].Width + 0.4f));
                Assert.That(quads[2].Width, Is.GreaterThan(quads[0].Width + 0.4f));
                Assert.That((quads[1].Center.X - root.X) * (quads[2].Center.X - root.X), Is.Negative);
                foreach (var projected in quads.Skip(1))
                    Assert.That(projected.Contains(root), Is.True, "The base must stay in the projected area.");
            }
            else
            {
                Assert.That(quads, Has.Count.EqualTo(3), "Ambient contour plus an independent sweep per lamp.");
                var bounds = CEntMan.System<SpriteSystem>().GetLocalBounds((caster, sprite));
                var centre = coords.Position + sprite.Offset;
                if (prototype == "RuMCVehicleCLFTank")
                {
                    // A west-facing hull already has horizontal art. The layer's counterrotation
                    // and the world rotation must cancel before writing it into the atlas.
                    var firstLayer = drawing.Invocations.First(c =>
                        c.Method.Name == nameof(DrawingHandleWorld.DrawTextureRectRegion));
                    var transform = (Matrix3x2) drawing.Invocations.TakeWhile(c => c != firstLayer)
                        .Last(c => c.Method.Name == nameof(DrawingHandleWorld.SetTransform)).Arguments[0];
                    var hull = sprite[0];
                    Assert.That(firstLayer.Arguments[0], Is.SameAs(hull.ActualRsi![hull.RsiState]
                        .GetFrame(RsiDirection.West, hull.AnimationFrame)));
                    Assert.That(transform.M11, Is.Positive);
                    Assert.That(transform.M12, Is.EqualTo(0f).Within(0.001f));
                }
                Assert.That(Vector2.Distance(quads[0].Center, centre), Is.LessThan(0.001f));
                var hullModel = prototype == "RuMCVehicleCLFTank";
                if (hullModel)
                {
                    Assert.That(quads[0].Width, Is.EqualTo(3.8f + 0.16f).Within(0.02f));
                    Assert.That(quads[0].Height, Is.EqualTo(2.6f + 0.16f).Within(0.02f));
                }
                foreach (var quad in quads.Skip(1))
                {
                    if (hullModel)
                    {
                        // The west-facing CLF railgun extends 50 sprite pixels plus its
                        // one-metre muzzle offset from the pivot (VehicleUPPTankRailgun).
                        // Its overhang shifts both swept boxes west by half that distance.
                        var muzzle = 50f / EyeManager.PixelsPerMeter + 1f;
                        var overhang = muzzle - 1.9f;
                        var travel = CinematicLightingGeometry.SolidLength(2f, 2.05f);
                        var direction = quad.Center.X < centre.X ? -1f : 1f;
                        var expectedX = centre.X + (direction * travel - overhang) * 0.5f;
                        Assert.That(quad.Center.X, Is.EqualTo(expectedX).Within(0.001f));
                        Assert.That(quad.Center.Y, Is.EqualTo(centre.Y).Within(0.001f));
                        // Both lights must cover the entire original chassis, including
                        // the rear edge, and the unprojected tip at the other end.
                        var halfHull = new Vector2(1.9f, 1.3f);
                        Assert.That(quad.Contains(centre - halfHull), Is.True);
                        Assert.That(quad.Contains(centre + halfHull), Is.True);
                        Assert.That(quad.Contains(centre - Vector2.UnitX * muzzle), Is.True);
                        var padding = CinematicLightingGeometry.ShadowPenumbra(Vector2.UnitX, Vector2.Zero,
                            0f, profile.EmissionSize, 2f, travel) + 0.035f;
                        Assert.That(quad.Width, Is.EqualTo(3.8f + overhang + travel + 2f * padding).Within(0.001f));
                        Assert.That(quad.Height, Is.EqualTo(2.6f + 2f * padding).Within(0.001f));
                        continue;
                    }

                    var maxShift = prototype is "CMMobRat" or "CMWeaponPistolM1984Empty" or "RMCWeaponRifleM54C"
                        ? 0.065f : 0.3f;
                    Assert.That(quad.Width, Is.GreaterThanOrEqualTo(bounds.Width));
                    Assert.That(quad.Height, Is.GreaterThanOrEqualTo(bounds.Height));
                    Assert.That(Vector2.Distance(quad.Center, centre), Is.InRange(0.01f, maxShift),
                        "A floor sprite's shadow must not move to a humanoid foot pivot.");
                }
                Assert.That((quads[1].Center.X - centre.X) * (quads[2].Center.X - centre.X), Is.Negative);
            }
            var contacts = resources.Contact!;
            Assert.That(contacts.AtlasUpdates, Is.EqualTo(1));
            Assert.That(contacts.ProjectionBuilds, Is.EqualTo(1));
            frame.Sources[0] = frame.Sources[0] with { Score = 2f };
            Draw();
            Assert.That(contacts.AtlasUpdates, Is.Zero, "A stationary sprite keeps its existing silhouette.");
            Assert.That(contacts.ProjectionBuilds, Is.Zero, "Camera score alone does not affect geometry.");
            Assert.That(quads, Has.Count.EqualTo(3));
            var far = Lamp(caster, Vector2.UnitY * 32f);
            frame.Sources.Add(far);
            Draw();
            Assert.That(contacts.ProjectionBuilds, Is.Zero, "A change outside lamp range is local.");
            frame.Sources.RemoveAt(2);
            frame.Sources.Reverse();
            Draw();
            Assert.That(contacts.ProjectionBuilds, Is.Zero, "Reorder remaps stable slots without a new ray test.");
            Assert.That(contacts.AtlasUpdates, Is.Zero);
            frame.Sources.RemoveAt(1);
            Draw();
            Assert.That(contacts.ProjectionBuilds, Is.EqualTo(1));
            Assert.That(quads, Has.Count.EqualTo(2));
            frame.Sources[0] = frame.Sources[0] with { Uid = caster };
            Draw();
            Assert.That(quads, Has.Count.EqualTo(1), "An emitter cannot cast a shadow of itself.");
            frame.Sources.Clear();
            Draw();
            Assert.That(quads, Has.Count.EqualTo(1), "Ambient contact stays even outside lamp range.");
            CEntMan.System<SpriteSystem>().SetVisible((caster, sprite), false);
            Draw();
            Assert.That(quads, Is.Empty, "A hidden sprite must leave no contact or projection.");
            CEntMan.System<SpriteSystem>().SetVisible((caster, sprite), true);
            frame.Sources.Add(Lamp(xform.GridUid!.Value, Vector2.UnitX * 2));
            Draw();
            Assert.That(contacts.AtlasUpdates, Is.EqualTo(1), "A released slot must be initialized again.");
            Assert.That(quads, Has.Count.EqualTo(2));
            resources.EnsureSize(new Vector2i(512, 384), coords.MapId);
            Draw();
            Assert.That(contacts.AtlasUpdates, Is.EqualTo(1), "Reallocated textures cannot reuse old pixels.");

            CinematicLightSource Lamp(EntityUid uid, Vector2 offset)
            {
                var at = coords.Position + offset;
                return new CinematicLightSource(uid, at, at, 6, Color.White, 1, Angle.Zero, null,
                    profile, 1, xform.GridUid, null, at, Angle.Zero, Color.White, 6, 1, 1, 1);
            }

            void Draw()
            {
                quads.Clear();
                resources.Contact!.Render(resources.Blockers, resources.Silhouettes!);
            }
        });
        await Server.WaitPost(() =>
        {
            SEntMan.DeleteEntity(SEntMan.GetEntity(casterNet));
            Server.PlayerMan.SetAttachedEntity(ServerSession!, null);
        });
    }

    [Test]
    public async Task MediumAllocatesNoSurfaceOrAtmosphereBuffers()
    {
        await Client.WaitAssertion(() =>
        {
            var clyde = Client.ResolveDependency<IClyde>();
            using var resources = new CinematicViewportResources(clyde, CEntMan, CProtoMan,
                Client.ResolveDependency<IResourceCache>(), Client.ResolveDependency<ITileDefinitionManager>(),
                Client.ResolveDependency<IConfigurationManager>(), CinematicLightingQuality.For(2));
            resources.EnsureSize(new Vector2i(65, 33), MapId.Nullspace);
            Assert.That(resources.Irradiance, Is.Not.Null);
            Assert.That(resources.NativeLightCopy, Is.Not.Null);
            Assert.That(resources.Materials, Is.Null);
            Assert.That(resources.Reflections, Is.Null);
            Assert.That(resources.AtmosphereTarget, Is.Null);
            Assert.That(resources.Density, Is.Null);
            Assert.That(resources.Water, Is.Null);
            Assert.That(resources.Silhouettes, Is.Null);
            Assert.That(resources.Bodies, Is.Null);
        });
    }

    [Test]
    public async Task FailedBloomAllocationReleasesTargetsAndBacksOffBeforeRecreation()
    {
        await Client.WaitAssertion(() =>
        {
            var allocated = new List<Mock<IRenderTexture>>();
            var attempts = 0;
            var clyde = new Mock<IClyde>();
            clyde.Setup(c => c.CreateRenderTarget(It.IsAny<Vector2i>(), It.IsAny<RenderTargetFormatParameters>(),
                It.IsAny<TextureSampleParameters?>(), It.IsAny<string>())).Returns(
                (Vector2i size, RenderTargetFormatParameters format, TextureSampleParameters? sample, string name) =>
                {
                    attempts++;
                    if (name == "cmu-cinematic-bloom-1")
                        throw new System.InvalidOperationException("Simulated render target failure");
                    var target = new Mock<IRenderTexture>();
                    target.SetupGet(t => t.Size).Returns(size);
                    allocated.Add(target);
                    return target.Object;
                });
            var config = Client.ResolveDependency<IConfigurationManager>();
            var saved = config.GetCVar(CCVars.CMUCinematicLighting);
            var warnings = 0;
            bool ExpectedWarning(string sawmill, LogEvent message)
            {
                if (sawmill != "cmu.lighting" || message.Level != LogEventLevel.Warning)
                    return false;
                var text = message.RenderMessage();
                if (!text.Contains("Failed to allocate bloom-1 (17x9)", System.StringComparison.Ordinal)
                    || !text.Contains("Simulated render target failure", System.StringComparison.Ordinal))
                    return false;
                warnings++;
                return true;
            }

            var handler = Pair.ClientLogHandler;
            var previousLevel = handler.FailureLevel;
            handler.JudgeLog += ExpectedWarning;
            try
            {
                // JudgeLog is only called for messages at the failure threshold or higher.
                if (previousLevel == null || previousLevel > Robust.Shared.Log.LogLevel.Warning)
                    handler.FailureLevel = Robust.Shared.Log.LogLevel.Warning;
                using var resources = new CinematicViewportResources(clyde.Object, CEntMan, CProtoMan,
                    Client.ResolveDependency<IResourceCache>(), Client.ResolveDependency<ITileDefinitionManager>(),
                    config, CinematicLightingQuality.For(3));
                Assert.That(resources.EnsureSize(new Vector2i(65, 33), MapId.Nullspace), Is.False);
                Assert.That(resources.AllocationFailed, Is.True);
                Assert.That(resources.TargetBytes, Is.Zero);
                Assert.That(resources.TargetCount, Is.Zero);
                Assert.That(allocated.Count, Is.GreaterThan(1));
                Assert.That(resources.CanRetry(System.Diagnostics.Stopwatch.GetTimestamp()), Is.False);
                Assert.That(resources.CanRetry(long.MaxValue), Is.True);
                var firstAttempts = attempts;
                Assert.That(resources.EnsureSize(new Vector2i(65, 33), MapId.Nullspace), Is.False);
                Assert.That(resources.EnsureSize(new Vector2i(320, 180), new MapId(1)), Is.False);
                Assert.That(attempts, Is.EqualTo(firstAttempts));
                Assert.That(config.GetCVar(CCVars.CMUCinematicLighting), Is.EqualTo(saved));
            }
            finally
            {
                handler.JudgeLog -= ExpectedWarning;
                handler.FailureLevel = previousLevel;
            }
            Assert.That(warnings, Is.EqualTo(1), "Report a failed viewport once, even across resizes.");
            foreach (var target in allocated)
                target.Verify(t => t.Dispose(), Times.Once);
        });
    }

    [Test]
    public async Task OddSizeResizeViewportPurgeAndDisableReleaseEveryOwnedTargetExactlyOnce()
    {
        await Client.WaitAssertion(() =>
        {
            var clyde = Client.ResolveDependency<IClyde>();
            var targets = new List<Mock<IRenderTexture>>();
            var counted = new Mock<IClyde>();
            counted.Setup(c => c.CreateRenderTarget(It.IsAny<Vector2i>(), It.IsAny<RenderTargetFormatParameters>(),
                It.IsAny<TextureSampleParameters?>(), It.IsAny<string>())).Returns(
                (Vector2i size, RenderTargetFormatParameters format, TextureSampleParameters? sample, string name) =>
                {
                    if (name is not ("cmu-cinematic-blockers" or "cmu-cinematic-materials" or "cmu-cinematic-silhouettes" or "cmu-cinematic-bodies"))
                        Assert.That(format.ColorFormat, Is.EqualTo(RenderTargetColorFormat.R11FG11FB10F),
                            "Clyde Add uses DstAlpha: radiance must use HDR RGB so overlapping sources cannot amplify alpha.");
                    if (name == "cmu-cinematic-bodies")
                    {
                        Assert.That(sample?.Filter, Is.False, "Blending adjacent IDs causes self-shadowing.");
                        Assert.That(format.ColorFormat, Is.EqualTo(RenderTargetColorFormat.Rgba8));
                    }
                    if (name == "cmu-cinematic-emission")
                        Assert.That(sample?.Filter, Is.False, "The reduced core retains the original RSI pixel edges.");
                    var real = clyde.CreateRenderTarget(size, format, sample, name);
                    var target = new Mock<IRenderTexture>();
                    target.SetupGet(t => t.Size).Returns(size);
                    target.SetupGet(t => t.Texture).Returns(real.Texture);
                    target.Setup(t => t.Dispose()).Callback(real.Dispose);
                    targets.Add(target);
                    return target.Object;
                });
            using var cache = new OverlayResourceCache<CinematicViewportResources>();
            using var viewport = clyde.CreateViewport(new Vector2i(65, 33));
            var resources = cache.GetForViewport(viewport, _ => new CinematicViewportResources(counted.Object,
                CEntMan, CProtoMan, Client.ResolveDependency<IResourceCache>(),
                Client.ResolveDependency<ITileDefinitionManager>(), Client.ResolveDependency<IConfigurationManager>(),
                CinematicLightingQuality.For(3)));
            resources.EnsureSize(new Vector2i(65, 33), new MapId(1));
            Assert.That(resources.Pyramid[0].Size, Is.EqualTo(new Vector2i(33, 17)));
            Assert.That(resources.Emission.Size, Is.EqualTo(new Vector2i(33, 17)));
            Assert.That(resources.OpticalSeeds.Size, Is.EqualTo(new Vector2i(66, 17)),
                "Odd viewport sizes must give both atlas fields exactly the same integer texel grid.");
            Assert.That(resources.Silhouettes!.Size, Is.EqualTo(resources.Contact!.AtlasSize));
            Assert.That(resources.Bodies!.Size, Is.EqualTo(resources.Blockers.Size));
            Assert.That(resources.Density!.Size, Is.EqualTo(new Vector2i(17, 9)));
            Assert.That(resources.TargetCount, Is.EqualTo(15));
            var clears = new List<Color?>();
            var drawing = new Mock<DrawingHandleWorld>(MockBehavior.Loose, Texture.White);
            drawing.Setup(h => h.RenderInRenderTarget(It.IsAny<IRenderTarget>(), It.IsAny<Action>(), It.IsAny<Color?>()))
                .Callback((IRenderTarget _, Action _, Color? clear) => clears.Add(clear));
            resources.Frame.Handle = drawing.Object;
            resources.Occlusion.RenderBlockers(resources.Blockers);
            resources.Bloom.Render(resources.Emission, resources.OpticalSeeds, resources.Pyramid, resources.Blockers.Texture);
            resources.Material!.Render(resources.Materials!);
            resources.Contact!.Render(resources.Blockers, resources.Silhouettes!);
            resources.Spill!.RenderIrradiance(resources.Irradiance!);
            resources.Spill.RenderReflections(resources.Reflections!, resources.Materials!.Texture);
            resources.Atmosphere!.Render(resources.AtmosphereTarget!, resources.Density!);
            Assert.That(clears.Count, Is.EqualTo(resources.Pyramid.Length + 9));
            Assert.That(clears.Count(clear => clear == null), Is.EqualTo(1),
                "The contact B contribution must preserve the blocker R and receiver G channels.");
            foreach (var clear in clears)
                Assert.That(clear, Is.AnyOf(null, CinematicRenderContext.ClearColor, CinematicRenderContext.RadianceClearColor),
                    "RGB data masks must not retain the white RGB channels of Color.Transparent.");
            Assert.That(clears.Count(clear => clear == CinematicRenderContext.RadianceClearColor), Is.EqualTo(5),
                "Core, packed optical seeds, irradiance, reflections and atmosphere use HDR RGB.");
            var count = targets.Count;
            resources.EnsureSize(new Vector2i(65, 33), new MapId(1));
            Assert.That(targets.Count, Is.EqualTo(count), "Steady rendering reuses its targets.");
            resources.EnsureSize(new Vector2i(37, 19), new MapId(2));
            for (var i = 0; i < count; i++)
                targets[i].Verify(t => t.Dispose(), Times.Once);
            viewport.Dispose();
            cache.Dispose();
            Assert.That(resources.TargetCount, Is.Zero);
            Assert.That(resources.TargetBytes, Is.Zero);
            foreach (var target in targets)
                target.Verify(t => t.Dispose(), Times.Once);
        });
    }
}

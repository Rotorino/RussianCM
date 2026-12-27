#nullable enable
using System.Reflection;
using Content.Client.Administration.Managers;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Server.Administration.Managers;
using Content.Server.CMU14.ZLevels.Core;
using Content.Server.CMU14.ThreeD;
using Content.Shared.CMU14.ZLevels.Core.Components;
using Content.Shared.Administration;
using Content.Shared.CMU14.ThreeD;
using Content.Shared._RMC14.Teleporter;
using Content.Shared.Physics;
using Content.Shared.Movement.Components;
using Content.Shared.Movement.Systems;
using Robust.Client.UserInterface;
using Robust.Shared.Containers;
using Robust.Shared.Map.Components;
using Robust.Shared.Physics.Components;
// CMU14: Exercise the normal player command on shipped map and grid saves.
using Content.Client.Gameplay;
using Content.Client.Audio;
using Content.Shared.Audio;
using Robust.Shared.Audio;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
[TestOf(typeof(CMU3DLiveSceneSystem))]
public sealed class CMU3DLiveSceneTest : GameTest
{
    // CMU14: A portable GLB cannot exercise the stock map loader, PVS and first-person viewport.
    [TestCase("/Maps/CMU14/Dropships/lasalle_remedy.yml", "RMCSeatWhite", true)]
    [TestCase("/Maps/CMU14/Dropships/lasalle_remedy_thirdparty.yml", "RMCSeatWhite", true)]
    [TestCase("/Maps/CMU14/Ships/Vigilance/vigilance.yml", "CMWallReinforcedHeavyAlmayer", false)]
    [TestCase("/Maps/CMU14/Ships/Vigilance/vigilance_lower.yml", "CMWallReinforcedHeavyAlmayer", false)]
    [TestCase("/Maps/CMU14/Ships/Vigilance/vigilance_upper.yml", "CMWallReinforcedHeavyAlmayer", false)]
    [TestCase("/Maps/CMU14/Vehicles/Interiors/MPhumvee.yml", "RMCSeatHumveePassenger", false)]
    [TestCase("/Maps/CMU14/Dropships/f84owl.yml", "CMNormandyWall16", true)]
    [TestCase("/Maps/CMU14/Dropships/Mohawk/midway.yml", "CMUMohawkMidwayOmahaPassenger7794d520d1", true)]
    [TestCase("/Maps/CMU14/Dropships/civshuttle.yml", "CMSeatPassenger", false)]
    [TestCase("/Maps/CMU14/Dropships/civshuttleextraseating.yml", "CMSeatPassenger", false)]
    [TestCase("/Maps/CMU14/Vehicles/Interiors/van_interior.yml", "CMChairComfy", false)]
    [TestCase("/Maps/CMU14/Planets/HopesRetreat/HopesRetreatMultiZ2.yml", "CMWallReinforcedHeavyAlmayerWhite", false)]
    [TestCase("/Maps/CMU14/Planets/Flight/flight.yml", "CMWallReinforcedHeavyAlmayerWhite", false)]
    [TestCase("/Maps/CMU14/Planets/FortMcNeil/FortMcNeilMultiZ0.yml", "CMRack", false)]
    [TestCase("/Maps/CMU14/Planets/PortNereid/portneroidmultiz0.yml", "Bonfire", false)]
    [TestCase("/Maps/CMU14/Test/water.yml", "CMWallMetal", false)]
    [TestCase("/Maps/CMU14/Planets/Legacy/Barkers/barkers-1.yml", "CMRack", false)]
    [TestCase("/Maps/CMU14/Planets/BarkersLament/BarkersLamentMultiZ-1.yml", "CMRack", false)]
    [TestCase("/Maps/CMU14/Ships/Legacy/station.yml", "CMRack", false)]
    [TestCase("/Maps/CMU14/Ships/Legacy/almayer_rucm.yml", "CMWallMetalAlmayer", false)]
    [TestCase("/Maps/CMU14/Ships/Legacy/USSBush_2025.yml", "CMWallMetalAlmayer", false)]
    [TestCase("/Maps/CMU14/Ships/USSBush/USSBushMultiZ2.yml", "CMTableReinforcedRequisition", false)]
    public Task PlayerSeesSavedFixtureInFirstPerson(string path, string fixture, bool standaloneGrid)
        => PlayerSeesSavedFixtureInFirstPerson(path, fixture, null, standaloneGrid);

    [TestCase("/Maps/CMU14/HuntingGrounds/desert_moon.yml", "CMUYautjaPreserveRock", "CMUYautjaHuntingGroundCaves", false)]
    [TestCase("/Maps/CMU14/HuntingGrounds/desert_moon_caves.yml", "CMUYautjaPreserveRock", "CMUYautjaHuntingGroundDesert", false)]
    [TestCase("/Maps/CMU14/HuntingGrounds/jungle_moon.yml", "RMCWallStrataIce", "CMUYautjaHuntingGroundJungle", false)]
    public Task PlayerSeesSavedFixtureInFirstPerson(string path, string fixture, string? ambience, bool standaloneGrid)
        => ObserveSavedFixture(path, fixture, ambience, standaloneGrid);

    // CMU14: These three instances of the same sign stand on the floor, a platform and a counter.
    [TestCase(158.95921f, 192.9656f, 0f)]
    [TestCase(49.980034f, 50.958157f, .39f)]
    [TestCase(142.5f, 41.5f, .86f)]
    public Task BosenmoriLandingSignRestsOnSavedSupport(float x, float y, float supportHeight)
        => ObserveSavedFixture("/Maps/CMU14/Planets/BosenmoriBasho/BosenmoriBashoMultiZ0.yml",
            "RMCLazarusLandingSignFixed", null, false, new Vector2(x, y), supportHeight);

    [TestCase("CMUHunterShipPlacedCMUYautjaStructureN32x32HunterPropsPredTrophyVendorBottomLeftSouth", 35.5f, 67.5f, .049f)]
    [TestCase("CMUHunterShipPlacedCMUYautjaStructureN32x32HunterPropsPredTrophyVendorBottomLeftSouth", 52.5f, 67.5f, .049f)]
    [TestCase("CMUHunterShipPlacedCMUYautjaStructureN32x32HunterPropsPredTrophyVendorBottomRightSouth", 37.5f, 67.5f, .049f)]
    [TestCase("CMUHunterShipPlacedCMUYautjaStructureN32x32HunterPropsPredTrophyVendorBottomRightSouth", 54.5f, 67.5f, .049f)]
    [TestCase("CMUHunterShipPlacedCMUYautjaStructureN32x32HunterPropsPredTrophyVendorBottomLeftSouth", 36.5f, 52.5f, 0f)]
    public Task HunterRackFootMeetsSavedDeck(string prototype, float x, float y, float height)
        => ObserveSavedFixture("/Maps/CMU14/Ships/HunterShip/huntership_upper.yml", prototype,
            null, false, new Vector2(x, y), rackFootHeight: height);

    [TestCase("CMUHunterShipPlacedObjItemWeaponShieldRiotYautjaAncientAncientShieldSouthOffset0x31", 46.5f, 17.5f)]
    [TestCase("CMUHunterShipPlacedObjItemSkullCorroderCorroderSkullSouthOffset0x46", 40.5f, 47.5f)]
    public Task HunterGalleryPropIsVisible(string prototype, float x, float y)
        => ObserveSavedFixture(prototype.Contains("Corroder") ? "/Maps/CMU14/Ships/HunterShip/huntership.yml"
            : "/Maps/CMU14/Ships/HunterShip/huntership_upper.yml", prototype, null, false, new Vector2(x, y));

    [Test]
    public Task HunterCommunicatorsStackOnTheirSavedRack()
        => ObserveSavedFixture("/Maps/CMU14/Ships/HunterShip/huntership.yml",
            "CMUHunterShipPlacedCMUYautjaCommunicatorCommunicatorSouthOffset4xNeg2", null, false,
            new Vector2(36.5f, 67.5f), displayedCount: 10);

    private async Task ObserveSavedFixture(string path, string fixture, string? ambience, bool standaloneGrid,
        Vector2? savedPosition = null, float? supportHeight = null, float? rackFootHeight = null, int? displayedCount = null)
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid mapRoot = default;
        EntityUid target = default;
        NetEntity ambientNet = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                var loader = Server.System<MapLoaderSystem>();
                if (standaloneGrid)
                {
                    mapRoot = Server.System<SharedMapSystem>().CreateMap(out var mapId);
                    Assert.That(loader.TryLoadGrid(mapId, new ResPath(path), out _), Is.True);
                }
                else
                {
                    Assert.That(loader.TryLoadMap(new ResPath(path), out var loaded, out _,
                        DeserializationOptions.Default with { InitializeMaps = true }), Is.True);
                    mapRoot = loaded!.Value.Owner;
                }

                var query = SEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                while (query.MoveNext(out var uid, out var metadata, out var transform))
                {
                    if (transform.MapUid != mapRoot || metadata.EntityPrototype?.ID != fixture)
                        continue;
                    if (savedPosition is { } location && Vector2.DistanceSquared(transform.LocalPosition, location) > .000001f)
                        continue;
                    target = uid;
                    break;
                }
                Assert.That(target.IsValid(), Is.True, $"Could not find the saved {fixture} in {path}");
                if (ambience != null)
                {
                    var sounds = SEntMan.AllEntityQueryEnumerator<AmbientSoundComponent, TransformComponent>();
                    var sources = new List<EntityUid>();
                    while (sounds.MoveNext(out var uid, out var sound, out var transform))
                    {
                        if (transform.MapUid == mapRoot && sound.Sound is SoundCollectionSpecifier spec &&
                            spec.Collection == ambience)
                            sources.Add(uid);
                    }
                    Assert.That(sources, Has.Count.EqualTo(1), $"Expected one saved {ambience} source on {path}");
                    ambientNet = SEntMan.GetNetEntity(sources[0]);
                }
                var adjacent = FindObserverPosition(target);
                var actor = SSpawnAtPosition("MobHuman", adjacent);
                Server.PlayerMan.SetAttachedEntity(session, actor);
                Server.ResolveDependency<IAdminManager>().DeAdmin(session);
            });

            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await RunTicksSync(30);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                scene.FrameUpdate(1);
                Assert.That(scene.IsOpen, Is.True);
                var viewport = Client.ResolveDependency<IEyeManager>().MainViewport;
                Assert.That(viewport, Is.TypeOf<CMU3DSceneControl>());
                var clientTarget = ToClientUid(target);
                // CMU14: Record the observed wall and camera positions when a saved fixture is absent.
                var snapshot = Snapshot((CMU3DSceneControl) viewport!);
                var origin = GetPrivate<Vector2>(scene, "_sceneOrigin");
                var worldPosition = Client.System<SharedTransformSystem>().GetWorldPosition(clientTarget);
                Assert.That(snapshot.Count(box => box.Source == clientTarget), Is.GreaterThan(1),
                    $"Expected {fixture} at {worldPosition} in {path}, scene origin {origin}, {snapshot.Count} solids");
                if (displayedCount is { } count)
                {
                    var transform = CEntMan.GetComponent<TransformComponent>(clientTarget);
                    var query = CEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                    var heights = new List<float>();
                    while (query.MoveNext(out var uid, out var meta, out var peer))
                    {
                        if (meta.EntityPrototype?.ID != fixture || peer.Coordinates != transform.Coordinates)
                            continue;
                        var boxes = snapshot.Where(box => box.Source == uid).ToArray();
                        Assert.That(boxes, Is.Not.Empty);
                        heights.Add(boxes.Min(box => box.Center.Z - box.HalfSize.Z));
                    }
                    Assert.That(heights, Has.Count.EqualTo(count));
                    heights.Sort();
                    Assert.That(heights[0], Is.GreaterThan(.5f));
                    for (var i = 1; i < heights.Count; i++)
                        Assert.That(heights[i] - heights[i - 1], Is.GreaterThan(.03f));
                }
                if (rackFootHeight is { } foot)
                {
                    var lower = snapshot.Where(box => box.Source == clientTarget).ToArray();
                    Assert.That(lower.Min(box => box.Center.Z - box.HalfSize.Z), Is.EqualTo(foot).Within(.0001f));
                    Assert.That(lower.Max(box => box.Center.Z + box.HalfSize.Z), Is.EqualTo(1f).Within(.0001f));
                }
                if (supportHeight is { } height)
                {
                    var sign = snapshot.Where(box => box.Source == clientTarget).ToArray();
                    if (height == 0)
                        Assert.That(sign.Min(box => box.Center.Z - box.HalfSize.Z), Is.EqualTo(0).Within(.0001f));
                    else
                        Assert.That(sign.Count(box => MathF.Abs(box.Center.Z - box.HalfSize.Z - height) < .0001f &&
                            Vector3.DistanceSquared(box.HalfSize, new Vector3(1f/32, 1f/64, 1f/128)) < .00000001f),
                            Is.EqualTo(2), $"Expected both mounting shoes on the support at {savedPosition}");
                }
                if (ambience != null)
                {
                    var clientMap = ToClientUid(mapRoot);
                    var mapId = CEntMan.GetComponent<TransformComponent>(clientMap).MapID;
                    Assert.That(CEntMan.TryGetEntity(ambientNet, out var source), Is.True,
                        $"The client did not receive the saved {ambience} source {ambientNet} on {path}");
                    var sound = CEntMan.GetComponent<AmbientSoundComponent>(source!.Value);
                    var transform = CEntMan.GetComponent<TransformComponent>(source.Value);
                    Assert.That(transform.MapUid, Is.EqualTo(clientMap), $"Ambient map on {path}");
                    Assert.That(sound.Sound, Is.TypeOf<SoundCollectionSpecifier>());
                    Assert.That(((SoundCollectionSpecifier)sound.Sound).Collection, Is.EqualTo(ambience));
                    Assert.That(sound.Range, Is.EqualTo(512));
                    Assert.That(sound.Enabled, Is.True);
                    var tree = Client.System<AmbientSoundTreeSystem>();
                    var emitters = tree.QueryAabb(mapId, new Box2(127, -1, 129, 1), approx: false)
                        .Where(entry => entry.Component.Sound is SoundCollectionSpecifier spec && spec.Collection == ambience)
                        .ToArray();
                    Assert.That(emitters, Has.Length.EqualTo(1),
                        $"Expected {ambience} at 128 tiles from the origin, tree {sound.TreeUid}, map {clientMap}, position {transform.LocalPosition}");
                    var emitter = emitters[0];
                    // CMU14: The loader can attach an emitter at the map origin to the grid beneath it.
                    Assert.That(emitter.Uid, Is.EqualTo(source.Value));
                    Assert.That(Client.System<SharedTransformSystem>().GetWorldPosition(source.Value),
                        Is.EqualTo(Vector2.Zero));
                    Assert.That(emitter.Component.Range, Is.EqualTo(512));
                    Assert.That(emitter.Component.Volume, Is.EqualTo(-8));
                }
            });
        }
        finally
        {
            await Client.WaitPost(() => Client.System<CMU3DLiveSceneSystem>().Close());
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, previous));
            if (mapRoot.IsValid())
                // CMU14: terminate owners together with their actions and ammunition.
                // await Pair.DeleteEntityTreeLeafFirst(mapRoot);
                await Server.WaitPost(() => SEntMan.DeleteEntity(mapRoot));
        }
    }

    private EntityCoordinates FindObserverPosition(EntityUid fixture)
    {
        var transform = SEntMan.GetComponent<TransformComponent>(fixture);
        var position = transform.Coordinates;
        var east = position.Offset(Vector2.UnitX);
        if (transform.GridUid is not { } grid || !SEntMan.TryGetComponent<MapGridComponent>(grid, out var mapGrid))
            return east;

        var maps = Server.System<SharedMapSystem>();
        // CMU14: Spawn on a walkable tile. On Flight, spawning inside the neighboring wall
        // pushes the observer onto a teleporter that takes them 70 tiles away.
        foreach (var direction in new[] { Vector2.UnitX, Vector2.UnitY, -Vector2.UnitX, -Vector2.UnitY })
        {
            var candidate = position.Offset(direction);
            if (maps.GetTileRef(grid, mapGrid, candidate).Tile.IsEmpty)
                continue;
            var anchored = maps.GetAnchoredEntities(grid, mapGrid, candidate);
            if (!anchored.Any(uid => SEntMan.HasComponent<RMCTeleporterComponent>(uid) ||
                SEntMan.TryGetComponent<PhysicsComponent>(uid, out var body) && body.CanCollide &&
                (body.CollisionLayer & (int) CollisionGroup.MobMask) != 0))
                return candidate;
        }

        return east;
    }

    public override PoolSettings PoolSettings => new()
    {
        Connected = true,
        Dirty = true,
    };

    [TestCase(false)]
    [TestCase(true)]
    public async Task MohawkPassengerCameraFollowsTheCabinMountUntilUnbuckled(bool savedCabin)
    {
        var map = await Pair.CreateTestMap();
        var session = ServerSession!;
        var original = session.AttachedEntity;
        EntityUid seat = default;
        EntityUid rider = default;
        EntityUid hull = default;
        var prototype = savedCabin ? "CMUMohawkOmahaOmahaPassenger735764f85c" : "CMUMohawkOmahaNavyOmahaPassenger735764f85c";
        try
        {
            await Server.WaitAssertion(() =>
            {
                if (savedCabin)
                {
                    var mapRoot = Server.System<SharedMapSystem>().CreateMap(out var mapId);
                    var path = new ResPath("/Maps/CMU14/Dropships/Mohawk/omaha.yml");
                    Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(mapId, path, out _), Is.True);
                    var entities = SEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                    while (entities.MoveNext(out var uid, out var meta, out var transform))
                    {
                        if (transform.MapUid != mapRoot)
                            continue;
                        if (meta.EntityPrototype?.ID == prototype && transform.LocalPosition == new Vector2(-.5f, -7.5f))
                            seat = uid;
                        if (meta.EntityPrototype?.ID == "CMUMohawkOmahaDropshipOmahacc59123a16" &&
                            transform.LocalPosition == new Vector2(-.5f, -6.5f))
                            hull = uid;
                    }
                    Assert.That(seat.IsValid() && hull.IsValid(), Is.True, "Expected the saved passenger seat and its adjacent bulkhead.");
                }
                else
                {
                    seat = SSpawnAtPosition(prototype, map.GridCoords);
                    Server.System<SharedTransformSystem>().SetLocalRotation(seat, Angle.FromDegrees(90));
                }
                rider = SSpawnAtPosition("CMMobHuman", SEntMan.GetComponent<TransformComponent>(seat).Coordinates);
                Server.PlayerMan.SetAttachedEntity(session, rider);
                Assert.That(Server.System<Content.Shared.Buckle.SharedBuckleSystem>().TryBuckle(rider, rider, seat), Is.True);
                Server.ResolveDependency<IAdminManager>().DeAdmin(session);
            });
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await RunTicksSync(30);
            await Pair.RunUntilSynced();
            await CheckEye(true);

            await Server.WaitPost(() => Server.System<Content.Shared.Buckle.SharedBuckleSystem>().Unbuckle(rider, null));
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await CheckEye(false);
            if (savedCabin)
            {
                var start = Vector2.Zero;
                await Server.WaitPost(() =>
                {
                    start = Server.System<SharedTransformSystem>().GetWorldPosition(rider);
                    Server.System<SharedMoverController>().SetVelocityDirection(
                        (rider, SEntMan.GetComponent<InputMoverComponent>(rider)), Direction.West, ushort.MaxValue, true);
                });
                await RunTicksSync(20);
                await Server.WaitAssertion(() =>
                {
                    Server.System<SharedMoverController>().SetVelocityDirection(
                        (rider, SEntMan.GetComponent<InputMoverComponent>(rider)), Direction.West, ushort.MaxValue, false);
                    var position = Server.System<SharedTransformSystem>().GetWorldPosition(rider);
                    Assert.That(start.X - position.X, Is.GreaterThan(.15f), "The unbuckled passenger should be able to walk into the aisle.");
                });
            }
        }
        finally
        {
            await Client.WaitPost(() => Client.System<CMU3DLiveSceneSystem>().Close());
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, original));
        }

        async Task CheckEye(bool buckled)
        {
            await Client.WaitAssertion(() =>
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                scene.FrameUpdate(1);
                var view = Client.ResolveDependency<IEyeManager>().MainViewport;
                Assert.That(view, Is.TypeOf<CMU3DSceneControl>());
                var frame = GetPrivate<CMU3DCameraFrame?>((CMU3DSceneControl) view!, "_cameraOverride");
                Assert.That(frame, Is.Not.Null);
                var eye = frame!.Value.Origin;
                var worldEye = GetPrivate<Vector2>(scene, "_sceneOrigin") + new Vector2(eye.X, eye.Y);
                var transforms = Client.System<SharedTransformSystem>();
                var clientSeat = ToClientUid(seat);
                var actorPosition = transforms.GetWorldPosition(ToClientUid(rider));
                if (!buckled)
                {
                    Assert.That(Vector2.Distance(worldEye, actorPosition), Is.LessThan(.001f));
                    return;
                }

                var catalog = GetPrivate<CMU3DSceneCatalog>(scene, "_catalog");
                var model = catalog.Resolve(prototype);
                Assert.That(model, Is.Not.Null);
                var expected = transforms.GetWorldPosition(clientSeat) +
                    transforms.GetWorldRotation(clientSeat).RotateVec(model!.Value.Model.GroundOffset);
                Assert.That(Vector2.Distance(worldEye, expected), Is.LessThan(.001f));
                Assert.That(Vector2.Distance(worldEye, actorPosition), Is.GreaterThan(.1f));

                if (savedCabin)
                {
                    var control = (CMU3DSceneControl) view!;
                    var clientHull = ToClientUid(hull);
                    Assert.That(Snapshot(control).Any(box => box.Source == clientHull), Is.True);
                    var towardCabin = new Vector3(actorPosition - worldEye, 0);
                    var encoding = GetPrivate<CMU3DSceneEncoding>(control, "_encoding");
                    var surfaces = GetPrivate<CMU3DSceneSurfaces?>(control, "_surfaces");
                    if (encoding.TryPick(eye, Vector3.Normalize(towardCabin), out var hit, surfaces))
                        Assert.That(hit.Distance, Is.GreaterThanOrEqualTo(towardCabin.Length() - .001f),
                            "The rendered bulkhead or another fixture blocks the view back into the cabin.");
                }

                var eyeXY = new Vector2(eye.X, eye.Y);
                Assert.That(Snapshot((CMU3DSceneControl) view!).Any(box =>
                {
                    if (box.Source != clientSeat || box.Center.Z >= eye.Z)
                        return false;

                    var local = new Angle(-box.Yaw).RotateVec(eyeXY - new Vector2(box.Center.X, box.Center.Y));
                    return MathF.Abs(local.X) <= box.HalfSize.X + .001f &&
                        MathF.Abs(local.Y) <= box.HalfSize.Y + .001f;
                }), Is.True, "The buckled player's eye must lie above the rendered seat.");
            });
        }
    }

    [Test]
    public async Task FirstPersonLookRemainsLocalUntilPredictionTick()
    {
        var map = await Pair.CreateTestMap();
        var session = ServerSession!;
        var original = session.AttachedEntity;
        EntityUid actor = default;
        try
        {
            await Server.WaitPost(() =>
            {
                actor = SSpawnAtPosition("MobHuman", map.GridCoords);
                Server.PlayerMan.SetAttachedEntity(session, actor);
            });
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                var local = ToClientUid(actor);
                var mover = CComp<Content.Shared.Movement.Components.InputMoverComponent>(local);
                var look = Client.System<Content.Client.Movement.Systems.CameraMouseRotationSystem>();
                // Supply an already captured relative gesture without requiring an OS window.
                typeof(Content.Client.Movement.Systems.CameraMouseRotationSystem)
                    .GetField("_rotating", BindingFlags.Instance | BindingFlags.NonPublic)!.SetValue(look, true);
                typeof(Content.Client.Movement.Systems.CameraMouseRotationSystem)
                    .GetField("_externalMouse", BindingFlags.Instance | BindingFlags.NonPublic)!.SetValue(look, true);
                typeof(Content.Client.Movement.Systems.CameraMouseRotationSystem)
                    .GetField("_targetRotation", BindingFlags.Instance | BindingFlags.NonPublic)!.SetValue(look, mover.RelativeRotation);
                var previous = mover.RelativeRotation;
                look.RelativeLook(120);
                Assert.That(mover.RelativeRotation, Is.EqualTo(previous),
                    "A render-frame mouse sample must not dirty/rewrite a networked prediction component; only its sequenced prediction event may do that.");
                Assert.That(look.TryGetRelativeLookRotation(local, out var presented), Is.True);
                Assert.That(Angle.ShortestDistance(previous, presented).Degrees, Is.EqualTo(-18).Within(.001),
                    "The view must consume the new mouse angle before any server tick or acknowledgement.");
                look.StopRotating();
                Assert.That(look.TryGetRelativeLookRotation(local, out var released), Is.True);
                Assert.That(released, Is.EqualTo(presented), "Releasing capture must not snap to an older replicated angle.");
                look.FrameUpdate(1f / 60);
                Assert.That(mover.RelativeRotation, Is.EqualTo(previous),
                    "Waiting for acknowledgement must not reapply presentation angles to simulation state on render frames.");
            });
            await RunTicksSync(12);
            await Server.WaitAssertion(() =>
                Assert.That(Angle.ShortestDistance(Angle.Zero,
                    SComp<Content.Shared.Movement.Components.InputMoverComponent>(actor).RelativeRotation).Degrees,
                    Is.EqualTo(-18).Within(.001), "The sequenced look event must still reach server movement."));
        }
        finally
        {
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, original));
        }
    }

    [Test]
    public async Task SceneSubscribesToDistantFloorsAndFollowsActor()
    {
        var map = await Pair.CreateTestMap();
        var session = ServerSession!;
        var originalActor = session.AttachedEntity;
        EntityUid upper = default;
        EntityUid lower = default;
        EntityUid network = default;
        EntityUid actor = default;
        EntityUid chair = default;
        EntityUid distantChair = default;
        EntityUid lowerChair = default;
        var originalPvs = false;
        try
        {
            await Server.WaitAssertion(() =>
            {
                var maps = Server.System<SharedMapSystem>();
                var zLevels = Server.System<CMUZLevelsSystem>();
                // The shared integration pool normally disables PVS, which would hide this regression.
                originalPvs = Server.CfgMan.GetCVar(Robust.Shared.CVars.NetPVS);
                Server.CfgMan.SetCVar(Robust.Shared.CVars.NetPVS, true);
                upper = maps.CreateMap(runMapInit: true);
                lower = maps.CreateMap(runMapInit: true);
                var zNetwork = zLevels.CreateZNetwork();
                network = zNetwork.Owner;
                Assert.That(zLevels.TryAddMapsIntoZNetwork(zNetwork,
                    new() { [SComp<TransformComponent>(map.GridCoords.EntityId).MapUid!.Value] = 0, [upper] = 2, [lower] = -2 }), Is.True);
                actor = SSpawnAtPosition("MobHuman", map.GridCoords);
                var position = Server.System<SharedTransformSystem>().GetWorldPosition(actor);
                // This test measures replicated floor height, so support the chairs instead of letting
                // Z physics drop them through empty maps while the subscription is being established.
                var floor = new Tile(Server.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                foreach (var level in new[] { upper, lower })
                {
                    var grid = SEntMan.EnsureComponent<MapGridComponent>(level);
                    foreach (var offset in new[] { 1, 65 })
                        maps.SetTile(level, grid, maps.WorldToTile(level, grid, position + new Vector2(offset, 0)), floor);
                }
                maps.SetTile(map.Grid, map.Grid.Comp,
                    maps.WorldToTile(map.Grid, map.Grid.Comp, position + new Vector2(64, 0)), floor);
                chair = SSpawnAtPosition("CMChair", new EntityCoordinates(upper, position + Vector2.UnitX));
                lowerChair = SSpawnAtPosition("CMChair", new EntityCoordinates(lower, position + Vector2.UnitX));
                distantChair = SSpawnAtPosition("CMChair", new EntityCoordinates(upper, position + new Vector2(65, 0)));
                Server.PlayerMan.SetAttachedEntity(session, actor);
                Server.ResolveDependency<IAdminManager>().PromoteHost(session);
            });
            await WaitForDebugFlag(true);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() => Assert.That(Client.System<CMU3DLiveSceneSystem>().Open(), Is.True));
            await RunTicksSync(30);
            await Pair.RunUntilSynced();
            await Server.WaitAssertion(() =>
            {
                var probes = session.ViewSubscriptions.Where(SEntMan.HasComponent<CMU3DViewProbeComponent>).ToArray();
                Assert.That(probes, Has.Length.EqualTo(3), "Exactly one origin per rendered map, including the actor's map.");
                Assert.That(probes.All(probe => !SEntMan.HasComponent<CMUZLevelViewerComponent>(probe)), Is.True,
                    "3D origins must not recursively spawn ordinary Z probes.");
            });
            await Client.WaitAssertion(() =>
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                scene.FrameUpdate(1);
                var boxes = Snapshot(View(scene)).Where(box => box.Source == ToClientUid(chair)).ToArray();
                Assert.That(boxes, Is.Not.Empty, "The 3D view needs geometry beyond the adjacent 2D stair preview.");
                Assert.That(boxes.All(box => box.Center.Z > 5), Is.True, "The replicated floor must retain its height.");
                var lowerBoxes = Snapshot(View(scene)).Where(box => box.Source == ToClientUid(lowerChair)).ToArray();
                Assert.That(lowerBoxes, Is.Not.Empty);
                Assert.That(lowerBoxes.All(box => box.Center.Z < -4), Is.True);
            });

            await Server.WaitPost(() => Server.System<SharedTransformSystem>()
                .SetCoordinates(actor, map.GridCoords.Offset(new Vector2(64, 0))));
            await RunTicksSync(30);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                scene.FrameUpdate(1);
                var snapshot = Snapshot(View(scene));
                Assert.That(snapshot.Any(box => box.Source == ToClientUid(distantChair)), Is.True,
                    "Moving the actor must move the remote-floor PVS origins too.");
                Assert.That(snapshot.Any(box => box.Source == ToClientUid(chair)), Is.False);
            });
            await Client.WaitPost(() => Client.System<CMU3DLiveSceneSystem>().Close());
            await RunTicksSync(5);
            await Server.WaitAssertion(() => Assert.That(
                session.ViewSubscriptions.Any(SEntMan.HasComponent<CMU3DViewProbeComponent>), Is.False));
            await Client.WaitAssertion(() => Assert.That(Client.System<CMU3DLiveSceneSystem>().Open(), Is.True));
            await RunTicksSync(5);
            await Server.WaitAssertion(() =>
            {
                Assert.That(session.ViewSubscriptions.Any(SEntMan.HasComponent<CMU3DViewProbeComponent>), Is.True);
                Server.ResolveDependency<IAdminManager>().DeAdmin(session);
                Assert.That(session.ViewSubscriptions.Any(SEntMan.HasComponent<CMU3DViewProbeComponent>), Is.False,
                    "The server must revoke expanded replication without trusting the client to close its view.");
            });
        }
        finally
        {
            await Client.WaitPost(() => Client.System<CMU3DLiveSceneSystem>().Close());
            await Server.WaitPost(() =>
            {
                Server.PlayerMan.SetAttachedEntity(session, originalActor);
                Server.CfgMan.SetCVar(Robust.Shared.CVars.NetPVS, originalPvs);
            });
            if (upper.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(upper);
            if (lower.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(lower);
            if (network.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(network);
        }
    }

    [Test]
    public async Task DeadminClearsRetainedSceneAndDeniesDirectReopen()
    {
        var map = await Pair.CreateTestMap();
        var session = ServerSession!;
        var originalActor = session.AttachedEntity;
        var admins = Server.ResolveDependency<IAdminManager>();
        EntityUid chair = default;
        CMU3DSceneControl? oldView = null;
        try
        {
            await Server.WaitPost(() =>
            {
                var actor = SSpawnAtPosition("MobHuman", map.GridCoords);
                chair = SSpawnAtPosition("CMChair", map.GridCoords.Offset(new Vector2(1, 0)));
                Server.PlayerMan.SetAttachedEntity(session, actor);
                admins.PromoteHost(session);
            });
            await WaitForDebugFlag(true);
            await Pair.RunUntilSynced();

            await Client.WaitAssertion(() =>
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                Assert.That(scene.Open(), Is.True);
                oldView = View(scene);
                Assert.That(Snapshot(oldView).Any(box => box.Source == ToClientUid(chair)), Is.True,
                    "The permission test must begin with real replicated scene content.");
            });

            await Server.WaitPost(() => admins.DeAdmin(session));
            await WaitForDebugFlag(false);
            await Client.WaitAssertion(() =>
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                Assert.Multiple(() =>
                {
                    Assert.That(scene.IsOpen, Is.False,
                        "AdminStatusUpdated must revoke the window without waiting for the next scene refresh.");
                    Assert.That(Snapshot(oldView!), Is.Empty,
                        "A retained reference to the old control must not retain the revoked scene.");
                    Assert.That(oldView!.RenderedBoxes, Is.Zero);
                    Assert.That(scene.Open(), Is.False, "Direct callers must obey the same gate as the command.");
                });
                scene.FrameUpdate(1);
                Assert.That(scene.IsOpen, Is.False);
                Assert.That(Snapshot(oldView!), Is.Empty);
            });

            await Server.WaitPost(() => admins.ReAdmin(session));
            await WaitForDebugFlag(true);
            await Client.WaitAssertion(() =>
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                Assert.That(scene.Open(), Is.True);
                Assert.That(View(scene), Is.Not.SameAs(oldView),
                    "Reopening must create a usable control instead of reusing released GPU resources.");
                Assert.That(Snapshot(View(scene)).Any(box => box.Source == ToClientUid(chair)), Is.True);
            });
        }
        finally
        {
            await Client.WaitPost(() => Client.System<CMU3DLiveSceneSystem>().Close());
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, originalActor));
        }
    }

    [Test]
    public async Task MapChangeReplacesGeometryAndActorLossClosesScene()
    {
        var map = await Pair.CreateTestMap();
        var session = ServerSession!;
        var originalActor = session.AttachedEntity;
        EntityUid otherMap = default;
        EntityUid actor = default;
        EntityUid oldChair = default;
        EntityUid newChair = default;
        EntityUid contained = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                actor = SSpawnAtPosition("MobHuman", map.GridCoords);
                oldChair = SSpawnAtPosition("CMChair", map.GridCoords.Offset(new Vector2(1, 0)));
                var containerHost = SSpawnAtPosition(null, map.GridCoords);
                contained = SSpawnAtPosition("Wrench", map.GridCoords);
                var containers = Server.System<SharedContainerSystem>();
                var container = containers.EnsureContainer<ContainerSlot>(containerHost, "live-scene-test");
                Assert.That(containers.Insert(contained, container), Is.True);

                var maps = Server.System<SharedMapSystem>();
                otherMap = maps.CreateMap(runMapInit: true);
                var grid = SEntMan.EnsureComponent<MapGridComponent>(otherMap);
                var tile = new Tile(Server.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                maps.SetTile(otherMap, grid, Vector2i.Zero, tile);
                maps.SetTile(otherMap, grid, new Vector2i(1, 0), tile);
                newChair = SSpawnAtPosition("CMChair", new EntityCoordinates(otherMap, new Vector2(1, 0)));
                Server.PlayerMan.SetAttachedEntity(session, actor);
                Server.ResolveDependency<IAdminManager>().PromoteHost(session);
            });
            await WaitForDebugFlag(true);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                Assert.That(scene.Open(), Is.True);
                var snapshot = Snapshot(View(scene));
                Assert.That(snapshot.Any(box => box.Source == ToClientUid(oldChair)), Is.True);
                Assert.That(snapshot.Any(box => box.Source == ToClientUid(contained)), Is.False,
                    "Replicated container contents are excluded from the inspectable world scene.");
            });

            await Server.WaitPost(() => Server.System<SharedTransformSystem>()
                .SetCoordinates(actor, new EntityCoordinates(otherMap, Vector2.Zero)));
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                scene.FrameUpdate(1);
                Assert.That(scene.IsOpen, Is.True);
                var snapshot = Snapshot(View(scene));
                Assert.Multiple(() =>
                {
                    Assert.That(snapshot.Any(box => box.Source == ToClientUid(newChair)), Is.True);
                    Assert.That(snapshot.Any(box => box.Source == ToClientUid(oldChair)), Is.False,
                        "Changing maps must replace the old map geometry in the same refresh.");
                });
            });

            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, null));
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                scene.FrameUpdate(1);
                Assert.That(scene.IsOpen, Is.False);
                Assert.That(scene.Open(), Is.False, "Debug permission alone does not supply an attached map actor.");
            });
        }
        finally
        {
            await Client.WaitPost(() => Client.System<CMU3DLiveSceneSystem>().Close());
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, originalActor));
            if (otherMap.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(otherMap);
        }
    }

    private async Task WaitForDebugFlag(bool expected)
    {
        for (var i = 0; i < 30; i++)
        {
            await RunTicksSync(1);
            var matches = false;
            await Client.WaitPost(() => matches = Client.ResolveDependency<IClientAdminManager>()
                .HasFlag(AdminFlags.Debug) == expected);
            if (matches)
                return;
        }
        await Client.WaitAssertion(() => Assert.That(Client.ResolveDependency<IClientAdminManager>()
            .HasFlag(AdminFlags.Debug), Is.EqualTo(expected), "The server permission change did not reach the client."));
    }

    private static CMU3DSceneControl View(CMU3DLiveSceneSystem scene) =>
        GetPrivate<CMU3DLiveSceneWindow>(scene, "_window").FindControl<CMU3DSceneControl>("View");

    internal static IReadOnlyList<CMU3DSceneBox> Snapshot(CMU3DSceneControl view) =>
        GetPrivate<List<CMU3DSceneBox>>(view, "_snapshot");

    private static T GetPrivate<T>(object instance, string field) =>
        (T) instance.GetType().GetField(field, BindingFlags.Instance | BindingFlags.NonPublic)!.GetValue(instance)!;
}

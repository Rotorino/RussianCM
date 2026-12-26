using Content.Shared.Mobs.Systems;
using System.Numerics;
using Content.Shared.CMU14.ZLevels.Core.EntitySystems;
using System.Linq;
using Content.Client.Administration.Managers;
using Content.Client.IconSmoothing;
using Content.Client.Power;
using Content.Client.UserInterface.Controls;
using Content.Shared._RMC14.Doors;
using Content.Shared._RMC14.Damage;
using Content.Shared._RMC14.Entrenching;
using Content.Shared.Administration;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Doors.Components;
using Content.Shared.Foldable;
using Content.Shared.Mobs.Components;
using Content.Shared.Maps;
using Content.Shared.Light.Components;
using Content.Shared.Light.EntitySystems;
using Content.Shared.Sprite;
using Robust.Client.GameObjects;
using Robust.Client.Player;
using Robust.Shared.Containers;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;
using Robust.Shared.Prototypes;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>
/// First-person presentation on supported maps, with a separate administrator scene workbench.
/// </summary>
public sealed partial class CMU3DLiveSceneSystem : EntitySystem
{
    private readonly CMU3DFloorRugs _floorRugs = new();

    [Dependency] private MobStateSystem _mobState = default!;
    [Dependency] private IClientAdminManager _admins = default!;
    [Dependency] private Robust.Shared.Network.IClientNetManager _network = default!;
    [Dependency] private CMUSharedZLevelsSystem _zLevels = default!;
    [Dependency] private CMU3DElevationSystem _elevation = default!;
    [Dependency] private IPlayerManager _players = default!;
    [Dependency] private IPrototypeManager _prototypes = default!;
    [Dependency] private CMU3DModelLibrary _modelLibrary = default!;
    [Dependency] private ITileDefinitionManager _tiles = default!;
    [Dependency] private EntityLookupSystem _lookup = default!;
    [Dependency] private SharedTransformSystem _transform = default!;
    [Dependency] private SharedMapSystem _map = default!;
    [Dependency] private SharedContainerSystem _containers = default!;
    [Dependency] private SpriteSystem _sprites = default!;
    [Dependency] private SharedRoofSystem _roofs = default!;
    [Dependency] private Content.Shared.Tag.TagSystem _tags = default!;
    private static readonly ProtoId<Content.Shared.Tag.TagPrototype> WallTag = "Wall";
    private readonly List<CMU3DSceneBox> _combined = [];
    private readonly HashSet<Vector2i> _roofTiles = [];
    private readonly List<EntityUid> _spriteEntities = [];
    private readonly List<EntityUid> _fallbackSprites = [];

    public const float Radius = 6;
    public const int EntityLimit = 256;
    private const int PartLimit = 8192;
    private const float RefreshPeriod = 0.1f;
    private static readonly Vector2i[] FloorNeighbours = [new(0, -1), new(1, 0), new(0, 1), new(-1, 0)];
    private readonly ushort[] _floorEdgeScratch = new ushort[8];

    private CMU3DLiveSceneWindow? _window;
    private CMU3DModelLibrary.Lease? _modelLease;
    private CMU3DSceneCatalog? _catalog;
    private readonly Dictionary<string, Color[]> _tileColors = new(StringComparer.Ordinal);
    private readonly HashSet<Entity<SpriteComponent>> _candidates = [];
    private readonly HashSet<Entity<SpriteComponent>> _wallTargets = [];
    private readonly List<(EntityUid Uid, SpriteComponent Sprite, MetaDataComponent Meta, Vector2 Position, float Yaw, bool Structural)> _ordered = [];
    private List<Entity<MapGridComponent>> _grids = [];
    private readonly List<CMU3DSceneBox> _boxes = [];
    private readonly List<CMU3DSceneBox> _entityBoxes = [];
    private readonly List<EntityUid> _animatedSprites = [];
    private readonly List<EntityUid> _activeAnimatedSprites = [];
    private readonly List<CMU3DSceneSurface> _surfaces = [];
    private readonly Dictionary<(string Model, int Mask), CMU3DModelPart[]> _connectedParts = [];
    private readonly Dictionary<string, CMU3DModelPart[]> _insideWallParts = [];
    private readonly Dictionary<EntityUid, Vector3> _surfaceOffsets = [];
    private readonly Dictionary<EntityUid, float> _elevationOffsets = [];
    private readonly List<(EntityUid Uid, CMU3DModelPrototype Model, Vector2 Position, float Yaw, bool Exact,
        IReadOnlyList<CMU3DModelPart>? GlassParts)> _surfaceProps = [];
    private readonly List<CMU3DSceneRearWall> _surfaceRearWalls = [];
    private readonly HashSet<EntityUid> _surfaceMountFallbacks = [];
    private EntityUid? _actor;
    private MapId _actorMap;
    private EntityUid? _selected;
    private string? _selectedModel;
    private float _untilRefresh;
    private float _subscribedRadius;

    private void UpdateSubscription(float radius, bool force = false)
    {
        if (!force && _subscribedRadius == radius)
            return;
        _subscribedRadius = radius;
        if (_network.IsConnected)
            RaiseNetworkEvent(new CMU3DViewRequest(radius > 0, radius));
    }

    public bool IsOpen => View != null;

    public override void Initialize()
    {
        base.Initialize();
        UpdatesAfter.Add(typeof(TransformSystem));
        UpdatesAfter.Add(typeof(AppearanceSystem));
        UpdatesAfter.Add(typeof(SpriteSystem));
        InitializeCaptureBinding();
        _admins.AdminStatusUpdated += OnAdminStatusUpdated;
        SubscribeLocalEvent<PrototypesReloadedEventArgs>(OnPrototypesReloaded);
    }

    public bool Open()
    {
        if (!_admins.HasFlag(AdminFlags.Debug) || !TryContext(out _, out _))
            return false;
        CancelFirstPersonRequest();
        CloseFirstPerson();
        _modelLease ??= _modelLibrary.AcquireWorld();
        if (_window == null)
        {
            var window = new CMU3DLiveSceneWindow();
            _window = window;
            window.OnClose += () => ReleaseWindow(window);
            window.SettingsChanged += () =>
            {
                SelectEntity(null);
                _untilRefresh = 0;
            };
            window.View.EntitySelected += SelectEntity;
            window.Inspect.OnPressed += _ =>
            {
                if (_selectedModel != null && _admins.HasFlag(AdminFlags.Debug))
                    EntityManager.System<CMU3DPreviewSystem>().Open(_selectedModel);
            };
        }
        _window.OpenCentered();
        _untilRefresh = 0;
        try
        {
            Refresh();
        }
        catch
        {
            Close();
            throw;
        }
        return true;
    }

    private void CancelFirstPersonRequest()
    {
        _resumeFirstPerson = false;
        if (_viewConfig.GetCVar(CMU3DViewSettings.Enabled))
            _viewConfig.SetCVar(CMU3DViewSettings.Enabled, false);
    }

    public void Close()
    {
        CancelFirstPersonRequest();
        ClearGeometryCache();
        CloseFirstPerson();
        var window = _window;
        if (window == null)
            return;
        ReleaseWindow(window);
        window.Close();
    }

    private void ReleaseWindow(CMU3DLiveSceneWindow window)
    {
        ClearGeometryCache();
        window.View.ReleaseResources();
        if (_window != window)
            return;
        _window = null;
        UpdateSubscription(0);
        ReleaseSceneData();
    }

    private void OnAdminStatusUpdated()
    {
        if (_window != null && !_admins.HasFlag(AdminFlags.Debug))
            Close();
        else if (_firstPersonView != null && TryContext(out _, out _))
            UpdateSubscription(ViewRadius, force: true);
    }

    private void OnPrototypesReloaded(PrototypesReloadedEventArgs args)
    {
        _surfaceFrameCache.Clear();
        _surfaceFrames.Clear();
        ClearGeometryCache();
        _catalog = null;
        View?.InvalidateSurfaces();
        _connectedParts.Clear();
        _prisonWindowParts.Clear();
        _prisonWallReliefParts.Clear();
        _insideWallParts.Clear();
        _tileColors.Clear();
        SelectEntity(null);
        _untilRefresh = 0;
    }

    private bool TryContext(out EntityUid actor, out TransformComponent xform, bool firstPerson = false)
    {
        actor = default;
        xform = default!;
        if (_players.LocalEntity is not { } controlled ||
            TerminatingOrDeleted(controlled) || !TryComp(controlled, out TransformComponent? transform) ||
            transform.MapID == MapId.Nullspace ||
            !TryComp(controlled, out MetaDataComponent? meta) ||
            (meta.Flags & MetaDataFlags.Detached) != 0)
            return false;
        if (firstPerson || _firstPersonView != null)
        {
            // Use the normal unconscious/dead view, including its visibility restrictions.
            if (_mobState.IsIncapacitated(controlled) || transform.MapUid == null)
                return false;
        }
        else if (!_admins.HasFlag(AdminFlags.Debug))
            return false;
        actor = controlled;
        xform = transform;
        return true;
    }

    public override void FrameUpdate(float frameTime)
    {
        base.FrameUpdate(frameTime);
        if (IsLoading)
        {
            if (!_network.IsConnected || !TryContext(out _, out _, firstPerson: true) ||
                _ui.ActiveScreen?.GetWidget<MainViewport>() != _firstPersonHost)
                SuspendView();
            else
                AdvanceOpening();
            return;
        }
        if (_resumeFirstPerson && !_network.IsConnected)
            CancelFirstPersonRequest();
        if (!IsOpen && (_resumeFirstPerson || _viewConfig.GetCVar(CMU3DViewSettings.Enabled)))
            OpenFirstPerson();
        if (!IsOpen)
            return;
        // Revoke immediately, including while waiting for the next sample.
        if (!TryContext(out var actor, out var xform))
        {
            SuspendView();
            return;
        }
        _untilRefresh -= frameTime;
        if (UtilityMountChanged(_publishedEmptyMounts) || UtilityMountChanged(_pendingEmptyMounts))
            Refresh();
        else if (_firstPersonView != null)
            AdvanceRefresh(actor, xform);
        else if (_untilRefresh <= 0 || _actor != actor || _actorMap != xform.MapID)
            Refresh();
        // Replacing the 2D world draw must not freeze its existing RSI clock.
        // SpriteSystem deduplicates this with its ordinary render update queue.
        foreach (var uid in _activeAnimatedSprites)
        {
            if (!TerminatingOrDeleted(uid))
                _sprites.ForceUpdate(uid);
        }
        UpdateSurfaceFrames();
        UpdateFirstPersonCamera();
    }

    private void EnsureCatalog()
    {
        if (_catalog != null)
            return;
        _modelLease!.EnsureLoaded();
        _catalog = new CMU3DSceneCatalog(_prototypes.EnumeratePrototypes<CMU3DModelPrototype>(), id =>
            _prototypes.TryIndex<EntityPrototype>(id, out var prototype) ? prototype.Parents : null);
        foreach (var material in _prototypes.EnumeratePrototypes<CMU3DTileMaterialPrototype>())
            _tileColors[material.Tile] = material.Colors;
    }

    private void Refresh()
    {
        CancelRefresh();
        using var steps = GatherScene().GetEnumerator();
        while (steps.MoveNext()) { }
    }

    // CMU14 - keep the same entry point for both synchronous and staged refreshes.
    private IEnumerable<bool> GatherScene() => GatherScenePass(true);

    private IEnumerable<bool> GatherScenePass(bool allowRedistribution)
    {
        if (View is not { } view || !TryContext(out var actor, out var actorXform))
        {
            SuspendView();
            yield break;
        }
        EnsureCatalog();
        UpdateSubscription(ViewRadius, force: _actor != actor || _actorMap != actorXform.MapID);
        if (_actor != actor || !_zLevels.IsSameZNetwork(_actorMap, actorXform.MapID))
        {
            _surfaceFrames.Clear();
            view.ClearScene();
            view.ResetCamera();
            SelectEntity(null);
        }
        // Prefetch geometry around the stable origin while the camera moves independently.
        var origin = SampleOrigin(_transform.GetWorldPosition(actorXform));
        var bounds = new Box2(origin - new Vector2(SampleRadius), origin + new Vector2(SampleRadius));
        var maps = _zLevels.GetAllNetworkMaps(actorXform.MapUid!.Value)
            .Where(uid => Math.Abs((long) _elevation.Depth(uid) - _elevation.Depth(actorXform.MapUid)) <= CMU3DViewRequest.MaximumDepth)
            .OrderBy(uid => Math.Abs((long) _elevation.Depth(uid) - _elevation.Depth(actorXform.MapUid))).ToArray();
        var combined = _combined;
        _pendingEmptyMounts.Clear();
        combined.Clear();
        _geometryUsed.Clear();
        _nextNearSources.Clear();
        _nextDetailedWalls.Clear();
        var sceneDepth = _elevation.Depth(actorXform.MapUid);
        _animatedSprites.Clear();
        _pendingSurfaceFrames.Clear();
        _spriteEntities.Clear();
        _fountainShadows.Clear();
        _landingSignDetails.Clear();
        _glowRanks.Clear();
        _deckGlowThresholds.Clear();
        _boardCovers.Clear();
        _coveredBoards.Clear();
        var floorCount = 0;
        var exact = 0;
        var inherited = 0;
        var fallback = 0;
        var states = 0;
        var omitted = 0;
        // CMU14 - new and previously fitting views may use all remaining space.
        var estimates = maps.Select(uid => _mapDemand.GetValueOrDefault(uid, ScenePartLimit)).ToArray();
        var budgets = CMU3DSceneBudget.Allocate(ScenePartLimit, estimates);
        var linked = allowRedistribution && _firstPersonView != null && maps.Length > 1;
        var probe = linked && (estimates.Sum(value => (long) value) <= ScenePartLimit ||
                               maps.Any(uid => !_mapDemand.ContainsKey(uid)));
        var constrained = false;
        for (var mapIndex = 0; mapIndex < maps.Length; mapIndex++)
        {
            var mapUid = maps[mapIndex];
            if (TerminatingOrDeleted(mapUid)) continue;
            var mapId = _transform.GetMapId(mapUid);
            var remaining = ScenePartLimit - combined.Count;
            // Last sample's admitted and rejected parts reveal each floor's demand.
            // Return sparse upper floors' spare capacity to the occupied floor too.
            _mapPartLimit = _firstPersonView != null ? (probe ? remaining : Math.Min(remaining, budgets[mapIndex]))
                : remaining / (maps.Length - mapIndex);
            _mapRejectedParts = 0;
            _zStairEntities.Clear();
            CollectTerrainCutouts(origin, bounds, mapId);
            if (ShouldYieldRefresh()) yield return true;
            if (TerminatingOrDeleted(mapUid)) continue;
            _boxes.Clear();
            var planterContacts = new CMU3DPlanterContact();
            CMU3DPotStack? potStack = null;
            CMU3DRegisterContact? registerContacts = null;
            var vineWalls = new CMU3DVineWalls();
            CMU3DDeckGrates? deckGrates = null;
            CMU3DLavaJoints? lavaJoints = null;
            var hasCharonGrass = false;
            Dictionary<EntityUid, Vector2>? treeRoots = null;
            _surfaces.Clear();
            _surfaceProps.Clear();
            BeginCrateContacts();
            BeginSheetContacts();
            _hatSites.Clear();
            _fieldTents.Clear();
            _visiblePileup = false;
            _hasHeadwear = false;
            _hasFullPlanks = false;
            _wallCrowns.Clear();
            _statuePedestals.Clear();
            _pedestalStatues.Clear();
            _vaseHosts.Clear();
            _groundRemainsHosts.Clear();
            _frameHullYaws.Clear();
            _shuttleFrames.Clear();
            _shopCounters.Clear();
            _cashSnackVendors.Clear();
            _shopSideWalls.Clear();
            _surfaceOffsets.Clear();
            _loaderWrecks.Clear();
            _slabTiles.Clear();
            _paperOffsets.Clear();
            _slabPlans.Clear();
            _slabAdmitted.Clear();
            _slabCladdings.Clear();
            foreach (var step in AddFloors(origin, bounds, mapId))
                yield return step;
            floorCount += _floorsAdded;
            if (TerminatingOrDeleted(mapUid)) continue;
            _candidates.Clear();
            _ordered.Clear();
            _riserLayers.Clear();
            var lightReplacerCounts = new Dictionary<(EntityUid, Vector2), int>();
            var radioCounts = new Dictionary<(EntityUid, Vector2), int>();
            // We select model pivots below, so physics narrow-phase intersections add
            // work without deciding which authored geometry belongs in the scene.
            _lookup.GetEntitiesIntersecting(mapId, bounds, _candidates, LookupFlags.Uncontained | LookupFlags.Approximate);
            foreach (var (uid, sprite) in _candidates)
            {
                if (_firstPersonView != null && uid == actor)
                    continue;
                if (TerminatingOrDeleted(uid) || !CMU3DOutdoorAppearance.SpriteVisible(sprite) ||
                    !TryComp(uid, out TransformComponent? xform) || xform.MapID != mapId ||
                    !TryComp(uid, out MetaDataComponent? meta) ||
                    (meta.Flags & (MetaDataFlags.Detached | MetaDataFlags.InContainer)) != 0 ||
                    _containers.IsEntityOrParentInContainer(uid, meta, xform))
                    continue;
                var (position, rotation) = _transform.GetWorldPositionRotation(xform);
                if (!bounds.Contains(position))
                    continue;
                CountLightReplacer(meta.EntityPrototype?.ID, xform, lightReplacerCounts);
                if (meta.EntityPrototype?.ID is ("RMCRadioHandheldColony" or "RMCRadioHandheldColonyOff") &&
                    _catalog?.Resolve(meta.EntityPrototype.ID) is { Exact: true } radioMatch &&
                    TrySpriteParts(sprite, radioMatch.Model, out _, out _))
                {
                    var pivot = (xform.ParentUid, xform.LocalPosition);
                    radioCounts[pivot] = radioCounts.GetValueOrDefault(pivot) + 1;
                }
                _ordered.Add((uid, sprite, meta, position, (float) rotation.Theta,
                    HasComp<OccluderComponent>(uid) || HasComp<DoorComponent>(uid)));
            }
            CMU3DFactoryBelts? factoryBelts = null;
            HashSet<EntityUid>? treadmillParts = null;
            CMU3DCemetery? cemetery = null;
            CMU3DDisposalContact? disposalContact = null;
            CMU3DTempleLedges? templeLedges = null;
            _floorRugs.Clear();
            foreach (var mat in _ordered)
            {
                if (mat.Meta.EntityPrototype?.ID == "RMCColourableRugGrey")
                    _floorRugs.Add(mat.Uid, mat.Sprite, mat.Position, mat.Yaw);
            }
            _floorRugs.Rank();
            RankHunterGlows();
            RankRails();
            RankGasPipes(_catalog!,_ordered.Select(c=>c.Uid));
            FindBargeLandings(_catalog!, _ordered.Select(c => c.Uid));
            if (_firstPersonView != null)
                FindCaveBoardContacts();
            CMU3DBoulderContact? boulderContact = null;
            CMU3DJoeBays? joeBays = null;
            CMU3DRockJoints? rockJoints = null;
            _ordered.Sort((a, b) =>
            {
                // Keep the local room complete before spending its budget on distant
                // terrain. Within each band walls/doors still precede furniture.
                if (_firstPersonView != null)
                {
                    var nearby = NearSource(b.Uid, b.Position, origin).CompareTo(NearSource(a.Uid, a.Position, origin));
                    if (nearby != 0) return nearby;
                }
                var structure = b.Structural.CompareTo(a.Structural);
                if (structure != 0)
                    return structure;
                if (_firstPersonView != null)
                {
                    var retained = _publishedSources.Contains(b.Uid).CompareTo(_publishedSources.Contains(a.Uid));
                    if (retained != 0) return retained;
                    if (_publishedSources.Contains(a.Uid)) return a.Uid.CompareTo(b.Uid);
                }
                var order = Vector2.DistanceSquared(a.Position, origin).CompareTo(Vector2.DistanceSquared(b.Position, origin));
                return order != 0 ? order : a.Uid.CompareTo(b.Uid);
            });

            var entities = 0;
            _fallbackSprites.Clear();
            var examined = 0;
            _roofSupports.Clear();
            _roofFeet.Clear();
            ClearDisplayContacts();
            _cabinFeet.Clear();
            _cabinDecks.Clear();
            var hasCabinSeats = _ordered.Any(o => HasComp<Content.Shared.CMU14.Dropship.MultiDeck.MohawkSeatComponent>(o.Uid));
            if (hasCabinSeats)
                PrepareCabinAssemblies(origin);
            _cryoTankYaws.Clear();
            _cryoWindows.Clear();
            var hasCargoPad = false;
            var hasBlueLoader = false;
            var hasLoaderWreck = _ordered.Any(o =>
                o.Meta.EntityPrototype?.ID?.StartsWith("RMCMechPowerLoaderWreckage", StringComparison.Ordinal) == true);
            var hasDisplayTargets = _ordered.Any(o => IsDisplayTarget(o.Meta.EntityPrototype?.ID));
            var hasKevlonRoll = _ordered.Any(o => o.Meta.EntityPrototype?.ID == "CMSheetPlasteel1" &&
                CMU3DSourceReference.Matches(o.Sprite.BaseRSI?.Path.ToString(), CMU3DSceneCatalog.RollRsi));
            var hasHides = _ordered.Any(o => o.Meta.EntityPrototype?.ID is "MaterialHideBear" or "MaterialHideCorgi");
            var hasBlackVest = _ordered.Any(o => o.Meta.EntityPrototype?.ID == "RMCHazardVestBlack");
            var hasDeskEquipment = _ordered.Any(o => o.Meta.EntityPrototype?.ID is "RMCRotaryPhone" or "RMCRotaryPhoneAdmin" ||
                o.Meta.EntityPrototype?.ID.StartsWith("CMFax", StringComparison.Ordinal) == true);
            var hasMachineFrame = _ordered.Any(o => o.Meta.EntityPrototype?.ID is "RMCComputerFrameUnfinished" or
                "RMCCrateMini" or "CMMachineFrameDestroyed" or "CMLockerHydroResearch" or "RMCAirScrubberPortable" or "RMCSecureCaseMedicalSmall" or
                "AU14BuildBarrelRed" or "AU14BuildBarrelBlue" or "AU14BuildBarrelGreen" or "AU14BuildBarrelWhite" or
                "AU14BuildBarrelYellow" or "RMCBarrelYellow" or "RMCMonitorCameraAlmayer" or "RMCTelevision" ||
                o.Meta.EntityPrototype?.ID.StartsWith("CMUMonitorCameraColony", StringComparison.Ordinal) == true);
            var hasPlantBag = _ordered.Any(o => o.Meta.EntityPrototype?.ID == "RMCStoragePlantBag");
            var hasBakingFood = _ordered.Any(o => o.Meta.EntityPrototype?.ID is "FoodDough" or
                "FoodDoughSlice" or "FoodCheese" or "FoodCheeseSlice");
            var hasVehicleProp = _ordered.Any(o =>
                o.Meta.EntityPrototype?.ID.StartsWith("RMCPropVehicle", StringComparison.Ordinal) == true);
            var hasGamingDice = _ordered.Any(o => o.Meta.EntityPrototype?.ID is
                "d4Dice" or "d6Dice" or "d8Dice" or "d10Dice" or "d12Dice" or "d20Dice" or "DiceBag" or "CheckerBoard");
            var hasWorkwear = _ordered.Any(o => o.Meta.EntityPrototype?.ID is
                "AU14LACNBoots" or "CMBootsThigh" or "CMBootsJungleFilled" or
                "AU14JungleM10Helmet" or "RMCArmorHelmetPMCCorporateHybrisa" or "RMCArmorSecurity" or
                "RMCHelmetWelding" or "RMCHoodBioWeYaAlt" or "RMCWeldingGoggles" or
                "CMArmorM3VLBallistics" or "CMWebbingBlack" or "RMCArmorHelmetM10CMBVisorSWAT" or "RMCArmorHelmetPMCBlack" or "RMCArmorTMCCAlt" or "RMCArmorVest" or "RMCHandsVeteranPMC");
            var hasMedicalBag = _ordered.Any(o => o.Meta.EntityPrototype?.ID is "CMBodyBag" or "CMBodyBagFolded" or
                "RMCBodyBagOpen" or "RMCThermalTarpV2Folded");
            var hasPocketPacks = _ordered.Any(o => o.Meta.EntityPrototype?.ID is { } packId &&
                (packId.StartsWith("RMCCigarettePack", StringComparison.Ordinal) ||
                 packId is "RMCCigaretteSpent" or "CMTarbackCigarSpent" or "RMCTarbackCase" or "RMCTarbackTube" or "RMCMatchboxFull" or
                    "CMBrownMatchBook" or "CMExecutiveSelectMatchbook" or "CMExecutiveWEYAMatchbook"));
            var hasNeon = _ordered.Any(o =>
                o.Meta.EntityPrototype?.ID.StartsWith("RMCOverheadSignNeon", StringComparison.Ordinal) == true);
            var hasCurtains = _ordered.Any(o => o.Meta.EntityPrototype?.ID is
                "PlasticFlapsClear" or "PlasticFlapsAirtightClear" or "PlasticFlapsAirtightOpaque");
            var hasLighter = _ordered.Any(o => o.Meta.EntityPrototype?.ID is "RMCLighter" or "RMCZippo" or "RMCZippoGold");
            var hasCandle = _ordered.Any(o => o.Meta.EntityPrototype?.ID is "CandleInfinite" or
                "CandleBlackInfinite" or "CandleBlueInfinite" or "CandleBlueSmallInfinite" or "RMCCandle" or "RMCCandle4");
            var hasMealTray = _ordered.Any(o => o.Meta.EntityPrototype?.ID is { } id &&
                (id is "RMCTrayEmpty" or "RMCFoodSnackHotdog" or "RMCFoodSnackBurrito" || id.StartsWith("CMMarinePreparedMeal", StringComparison.Ordinal) ||
                 id.StartsWith("RMCMarinePreparedMeal", StringComparison.Ordinal)));
            var hasStockCarton = _ordered.Any(o => o.Meta.EntityPrototype?.ID is
                // CMU14 - use the carton fitter for field rations.
                "RMCMREWeYa" or "RMCMREWeYaPMC" or "CMUMREFSR" or "AU14MREUPP" or
                "RMCBoxCardboard" or "RMCBoxRegulationTapesFull" or "RMCBoxMousetraps" or "RMCBoxPaperCups" or
                "RMCBoxIngredients" or "RMCBoxDonkpockets" or "RMCBoxBeaker" or "CMUExoticCubeBox");
            var hasPantryPackage = _ordered.Any(o => o.Meta.EntityPrototype?.ID is "ReagentContainerMayo" or
                "ReagentContainerOliveoil" or "ReagentContainerCornmeal" or "ReagentContainerRice");
            var hasHandScanner = _ordered.Any(o => o.Meta.EntityPrototype?.ID is "CMHealthAnalyzer" or
                "RMCIntelRetrieveHealthAnalyzer" or "ForensicScanner" or "CMTRayScanner" or "trayScanner");
            var hasSpecialistKit = _ordered.Any(o => o.Meta.EntityPrototype?.ID is "CMBurnAidKitFilled" or
                "CMToxinAidKit" or "CMToxinAidKitFilled" or "RMCRadiationAidKitFilled");
            var hasLightReplacer = lightReplacerCounts.Count > 0;
            var hasStasisBag = _ordered.Any(o => o.Meta.EntityPrototype?.ID is "CMStasisBag" or "CMStasisBagFolded");
            var hasRawFood = _ordered.Any(o => o.Meta.EntityPrototype?.ID.StartsWith("FoodMeat", StringComparison.Ordinal) == true);
            var hasRamen = _ordered.Any(o => o.Meta.EntityPrototype?.ID is "DrinkRamen" or "DrinkHellRamen" or "FoodPacketCupRamenTrash");
            var hasCorporateCap = _ordered.Any(o => o.Meta.EntityPrototype?.ID == "RMCHeadCapWestonYamadaDark");
            var hasDesertHat = _ordered.Any(o => o.Meta.EntityPrototype?.ID is "AU14DesertPatrolCap" or "AU14DesertFlapCap" or "AU14DesertBoonieHat");
            var hasMarineMask = _ordered.Any(o => o.Meta.EntityPrototype?.ID == "CMMaskGas");
            var hasSupplyCase = _ordered.Any(o => HasComp<Content.Shared._RMC14.Crate.CrateOpenableComponent>(o.Uid));
            var hasSequoia = _ordered.Any(o => o.Meta.EntityPrototype?.ID == "RMCDrinkCanSequoiaBeer");
            var hasLooseRods = _ordered.Any(o => o.Meta.EntityPrototype?.ID is "CMRodMetal" or "CMRodMetal10" or
                "CMRodMetal1" or "CMRodPlasteel1");
            var hasTabletopProp = hasLightReplacer || hasDeskEquipment || _ordered.Any(o =>
                o.Meta.EntityPrototype?.ID is "RMCCoffeeMachine" or "RMCGroundsideOperationsConsole" or "RMCWarshipControlConsole" ||
                o.Meta.EntityPrototype?.ID.StartsWith("RMCBriefcase", StringComparison.Ordinal) == true ||
                o.Meta.EntityPrototype?.ID.StartsWith("RMCBoxPizza", StringComparison.Ordinal) == true ||
                o.Meta.EntityPrototype?.ID is "RMCBinoculars" or "RMCBinocularsCiv" or "RMCBinocularsCivPVE" or "RMCBinocularsPVE"
                    or "RMCCoatSnow" or "RMCCoatSnowSurvivor");
            var hasRoofFittings = _ordered.Any(o=>o.Meta.EntityPrototype?.ID.StartsWith("RMCPrefabGreeble",StringComparison.Ordinal)==true);
            foreach (var candidate in _ordered)
            {
                if (++examined % 32 == 0 && ShouldYieldRefresh()) yield return true;
                // Discovery may resume after another frame has deleted a replicated source.
                if (TerminatingOrDeleted(candidate.Uid)) continue;
                if (_firstPersonView != null && HasComp<MobStateComponent>(candidate.Uid))
                {
                    _spriteEntities.Add(candidate.Uid);
                    continue;
                }
                if (_firstPersonView == null && entities >= EntityLimit)
                {
                    omitted++;
                    continue;
                }
                if (_elevation.SuppressStair(candidate.Uid))
                    continue;
                if (TryAddZStair(candidate.Uid, origin, out var stairAdmitted))
                {
                    if (stairAdmitted)
                    {
                        entities++;
                        exact++;
                    }
                    else
                        omitted++;
                    continue;
                }
                var id = candidate.Meta.EntityPrototype?.ID;
                if (_firstPersonView != null && (_boardCovers.Contains(candidate.Uid) ||
                    CMU3DOutdoorAppearance.Resolve(id, candidate.Sprite) != CMU3DOutdoorSprite.None))
                {
                    _spriteEntities.Add(candidate.Uid);
                    continue;
                }
                var match = id == null ? null : _catalog!.Resolve(id);
                if (id is "MaterialHideBear" or "MaterialHideCorgi")
                    match = _catalog!.DroppedHide(id, candidate.Sprite) ?? match;
                if (match is { Exact: true } rock &&
                    CMU3DRockColor.Pose(rock.Model.ID, candidate.Sprite.Color) is { } rockPose &&
                    _prototypes.TryIndex<CMU3DModelPrototype>(rockPose, out var coloredRock) &&
                    coloredRock.BakedSpriteTint == candidate.Sprite.Color)
                    match = rock with { Model = coloredRock };
                if (id != null && HasComp<Content.Shared.CMU14.Yautja.YautjaGearRackComponent>(candidate.Uid))
                    match = HunterLoadoutBank(candidate.Uid, candidate.Sprite, id);
                if (match is { Exact: true, Model.ID: "CMU3DHunterGroupMonitor7x23" } windowScreen)
                    match = FitHunterWindowScreen(candidate.Uid, windowScreen);
                if (match is { Exact: true, Model.HunterDeckLight: true } arrow && arrow.Model.ReferenceState == "stripes_arrow")
                    match = FitHunterPowerArrow(candidate.Uid, arrow);
                if (match is { Exact: true, Model.ID: "CMU3DHunterRedGlassSouth" or "CMU3DHunterRedGlassEast" or
                    "CMU3DHunterRedGlassWest" } bayPane)
                    match = FitHunterBayGlass(candidate.Uid, bayPane);
                if (match is { Exact: true, Model.ID: "CMU3DHunterExhibitGlobeSouth" } globe)
                    match = FitHunterGlobe(candidate.Uid, globe);
                if (match is { Exact: true, Model.ID: "CMU3DHunterTrophyRackBottomLeft" or "CMU3DHunterTrophyRackBottomRight"
                    or "CMU3DHunterShuttleDesk" or "CMU3DHunterOffsetBedEast" or "CMU3DHunterOffsetBedWest"
                    or "CMU3DHunterRefrigerator" or "CMU3DHunterStorageClosetDouble0x0" or "CMU3DHunterBurialCase" or "CMU3DHunterBookcase" or
                    "CMU3DHunterOxygenOffset" or
                    "CMU3DShipColMarTechMedical" or "CMU3DShipColMarTechWardrobe" or
                    "CMU3DHunterApplianceCMAutolatheAutolatheSouth" or "CMU3DHunterApplianceRecyclerGrinderSouthOffsetNeg2x3" or
                    "CMU3DHunterExhibitVatSouth" or "CMU3DHunterTankWater" } furniture)
                    match = FitHunterFurnitureFeet(candidate.Uid, furniture);
                if (match is { Exact: true } kitchen && kitchen.Model.ID.StartsWith("CMU3DHunterKitchen", StringComparison.Ordinal))
                    match = FitHunterFurnitureFeet(candidate.Uid, kitchen);
                if (match is { Exact: true, Model.ID: "CMU3DHunterTankFuel" } fuelCart &&
                    HunterMachineAt(candidate.Uid, "CMUHunterShipObjStructureWindowReinforcedToughenedRwindowSouth", Vector2.Zero) != null &&
                    _prototypes.TryIndex<CMU3DModelPrototype>(fuelCart.Model.ID + "Window", out var windowCart))
                    match = fuelCart with { Model = windowCart };
                if (match is { Exact: true, Model.ID: HunterCornerPlinth } plinth)
                    match = FitHunterPlinthCorner(candidate.Uid, plinth);
                // CMU14 - the darkness sprite is uniform. Only its supporting stair determines the tread direction.
                float? shadeYaw = null;
                if (match is { Exact: true, Model.ID: "CMU3DPlanetPerspectiveDarkness" } shade &&
                    _prototypes.TryIndex<CMU3DModelPrototype>(shade.Model.ID + "Stairs", out var steppedShade))
                {
                    foreach (var host in _ordered)
                    {
                        if (host.Meta.EntityPrototype?.ID != "RMCAlmayerStairs" || !host.Sprite.Visible ||
                            Vector2.DistanceSquared(candidate.Position, host.Position) > .000001f ||
                            TerminatingOrDeleted(host.Uid) || Transform(host.Uid).ParentUid != Transform(candidate.Uid).ParentUid)
                            continue;
                        if (_catalog!.Resolve("RMCAlmayerStairs") is not { Exact: true, Model.ID: "CMU3DInheritedStructureRMCAlmayerStairsCloud" } stair)
                            break;
                        shadeYaw = CMU3DSceneLayout.RenderYaw(stair.Model, host.Yaw, host.Sprite.NoRotation,
                            host.Sprite.SnapCardinals) + (float) host.Sprite.Rotation.Theta;
                        match = shade with { Model = steppedShade };
                        break;
                    }
                }
                if (match is { Model.ID: "CMU3DPlanetRMCLazarusLandingSignFixed" } fixedSign)
                    match = MountedLandingSign(candidate.Uid, fixedSign);
                if (match is { Exact: true, Model.ID: "CMU3DPlanetAsh" } ash)
                    match = AshOnStoneLip(candidate.Uid, ash);
                if (match is { Exact: true, Model.ID: "CMU3DPlanetRMCParasiteProp" } parasite)
                    match = ParasiteAtMetalWall(candidate.Uid, parasite, candidate.Sprite);
                if (match is { Exact: true, Model.ID: "CMU3DLooseHatchet" } hatchet)
                    match = HatchetOnParasite(candidate.Uid, hatchet, candidate.Sprite);
                if (id is "RMCFlowerVaseBlue" or "CMMemorial" or "ClothingHeadHatFlowerWreath" or "RMCMedalBronzeService" or "RMCMedalEmeraldService" or "FoodPoppy" &&
                    match is { Exact: true } floral)
                    match = FlowerContactModel(candidate.Uid, id, floral, candidate.Sprite);
                match = BargeLanding(_catalog!, candidate.Uid, match);
                match = VehicleTurretMatch(candidate.Uid, match);
                var unsupportedState = match is { } screen && HunterScreenMissingHull(candidate.Uid, screen.Model.ID);
                if (match is { Model.ID: "CMU3DHunterPowerTransformer" })
                    unsupportedState |= !HunterTransformerSupported(candidate.Uid);
                if (match is {} vent && vent.Model.ID.StartsWith("CMU3DHunterGeneratorVent", StringComparison.Ordinal))
                    unsupportedState |= !HunterGeneratorVentSupported(candidate.Uid, vent.Model.ID);
                var crownAlpha = 1f;
                if (id != null && _catalog!.HasRandomSpriteVariants(id))
                {
                    match = TryComp(candidate.Uid, out RandomSpriteComponent? random)
                        ? CMU3DShepTrees.Resolve(_catalog, id, random.Selected)
                        : null;
                    unsupportedState = !match.HasValue;
                    if (match.HasValue && id == CMU3DShepTrees.Prototype &&
                        !CMU3DShepTrees.TryAlpha(candidate.Sprite, random!.Selected, out crownAlpha))
                        unsupportedState = true;
                    if (match is { } scenery && !CMU3DOutdoorAppearance.RandomSceneryMatches(id, candidate.Sprite, scenery.Model))
                        unsupportedState = true;
                }
                if (TryComp(candidate.Uid, out DoorComponent? door))
                {
                    var posed = _catalog!.WithDoorState(match, door.State);
                    unsupportedState |= !posed.HasValue && (match.HasValue || door.State != DoorState.Closed);
                    match = posed;
                }
                if (TryComp(candidate.Uid, out FoldableComponent? foldable))
                {
                    var posed = _catalog!.WithFoldState(match, foldable.IsFolded);
                    if (posed is { } stand && stand.Model.ID == "CMU3DMapFoldedIV" &&
                        (!stand.Exact || !MatchesPackedStand(candidate.Sprite, stand.Model)))
                        posed = null;
                    if (posed is { } bed && IsFieldBed(bed.Model.ID) &&
                        (!bed.Exact || !MatchesFieldBed(candidate.Sprite, bed.Model)))
                        posed = null;
                    if (posed is { } cap && IsCorporateCap(cap.Model.ID) &&
                        (!cap.Exact || !MatchesDroppedLayers(candidate.Sprite, cap.Model, null) ||
                         _sprites.GetPostShaders(candidate.Sprite).Count > 0))
                        posed = null;
                    if (posed is { } medical)
                        posed = MedicalStoragePose(_catalog!, candidate.Sprite, medical);
                    unsupportedState |= !posed.HasValue && (match.HasValue || foldable.IsFolded);
                    match = posed;
                }
                else if (match is { } missingFold && IsFieldBed(missingFold.Model.ID))
                {
                    unsupportedState = true;
                    match = null;
                }
                if (match is { } anchorMatch && (anchorMatch.Model.Anchored != null || anchorMatch.Model.AlternateAnchorModel != null))
                {
                    var posed = TryComp(candidate.Uid, out TransformComponent? anchorTransform)
                        ? _catalog!.WithAnchorState(match, anchorTransform.Anchored) : null;
                    unsupportedState |= !posed.HasValue;
                    match = posed;
                }
                var fireCabinet = match is { } cabinetMatch && cabinetMatch.Model.ID.StartsWith("CMU3DFireCabinet", StringComparison.Ordinal);
                if (fireCabinet)
                {
                    match = FireCabinetPose(_catalog!, match!.Value, candidate.Uid, candidate.Sprite);
                    unsupportedState |= !match.HasValue;
                }
                if (match is { } camera && camera.Model.ID.StartsWith("CMU3DMapShipCameraSweep", StringComparison.Ordinal))
                {
                    match = ShipCameraPose(_catalog!, camera, candidate.Uid, candidate.Sprite);
                    unsupportedState |= !match.HasValue;
                }
                if (match is {} blast && blast.Exact && id == "BlastDoor" &&
                    CMU3DSourceReference.Matches(candidate.Sprite.BaseRSI?.Path.ToString(), "_RMC14/Structures/Walls/bunker.rsi"))
                    match = _catalog!.WithBunkerGate(blast);
                if (match is {} metal && metal.Exact && id == "CMBarricadeMetal" &&
                    candidate.Sprite.AllLayers.Any(l => l.Visible && l.RsiState.Name is "metal_wire" or "acid"))
                    match = _catalog!.WithMetalWire(metal);
                var gasPipe = match is {} pipe && (pipe.Model.ID.StartsWith("CMU3DMapGasPipe",StringComparison.Ordinal) ||
                    pipe.Model.ID.StartsWith("CMU3DMapBinary",StringComparison.Ordinal));
                if (id=="CMSheetPlasteel1")
                    match = _catalog!.KevlonRoll(match,id,candidate.Sprite);
                var shore = match?.Model is { SourceDirections: 4,
                    ReferenceRsi: "_RMC14/Tiles/planet/desert_water.rsi" or "_RMC14/Tiles/sheperd/shep_beach.rsi" };
                var directionYaw = shore || gasPipe || id=="Rails" || match?.Model.ReferencePrototype is "CMVentPump" or "GasPassiveVent" or "GasVentPump" or "CMUOutletInjector" or "GasFilter" or "GasMixer" or "CMUGasMixerFlipped" ||
                    match?.Model.ID.StartsWith("CMU3DMapKevlonRoll",StringComparison.Ordinal)==true
                    ? candidate.Yaw - ResidualSpriteYaw(candidate.Yaw, SourceCardinal(candidate.Yaw)) : candidate.Yaw;
                if (id == "AU14AllianceConsoleGovfor" && match is { Exact: true, Model.ID: "CMU3DFactionTerminalSouth" } faction &&
                    _prototypes.TryIndex(new ProtoId<CMU3DModelPrototype>("CMU3DShipAllianceSouth"), out var alliance))
                    match = faction with { Model = alliance };
                if (match is { Exact: true } rug && id is ("RMCColourableRugGrey" or "RMCColourableRugRed") &&
                    _floorRugs.Replacement(candidate.Uid, rug.Model.ID, candidate.Sprite) is { } replacementRug)
                {
                    if (_prototypes.TryIndex(new ProtoId<CMU3DModelPrototype>(replacementRug), out var rugPose))
                        match = rug with { Model = rugPose };
                    else
                        unsupportedState = true;
                }
                var directed = _catalog!.WithDirection(match, directionYaw);
                unsupportedState |= match.HasValue && !directed.HasValue;
                match = directed;
                if (id == "Mannequin" && match.HasValue)
                    unsupportedState |= !match.Value.Exact || !EmptyDisplayForm(candidate.Uid, candidate.Sprite);
                if (match is { Exact: true, Model.ID: "CMU3DPlanetRuinsPillarsFallenLongPose0" } ruinShaft &&
                    Math.Abs(Math.IEEERemainder(Transform(candidate.Uid).LocalRotation.Theta - Math.PI, Math.Tau)) < 1e-5 &&
                    HunterMachineAt(candidate.Uid, "CMUCharonsCruciblePropEngineerRuinsPillarsFallenDamaged", -Vector2.UnitX) != null &&
                    _prototypes.TryIndex<CMU3DModelPrototype>("CMU3DPlanetRuinsLeaningShaft", out var leaningShaft))
                    match = ruinShaft with { Model = leaningShaft };
                if (match is { Exact: true, Model.ID: "CMU3DShipTechweb" } tower)
                {
                    var grate = HunterMachineAt(candidate.Uid, "CMCatwalk", Vector2.Zero) != null;
                    var rear = new Vector2(0, .5f);
                    var aiWall = HunterMachineAt(candidate.Uid, "CMWallReinforcedHeavyAlmayerAI", rear) != null ||
                        HunterMachineAt(candidate.Uid, "CMWallReinforcedAlmayerAI", rear) != null;
                    var techwebPose = tower.Model.ID + (grate ? "Grate" : "AIWall");
                    if (grate != aiWall && _prototypes.TryIndex<CMU3DModelPrototype>(techwebPose, out var techwebModel))
                        match = tower with { Model = techwebModel };
                }
                if (match is { Exact: true, Model.ID: "CMU3DShipSupplySouth" } supply &&
                    HunterMachineAt(candidate.Uid, "CMWallMetalAlmayer", new Vector2(0, .3f)) != null &&
                    _prototypes.TryIndex<CMU3DModelPrototype>(supply.Model.ID + "Wall", out var wallSupply))
                    match = supply with { Model = wallSupply };
                if (match is { Exact: true, Model.ID: "CMU3DShipStockTerminalIntelWest" or
                    "CMU3DShipStockTerminalStockSouth" } terminal)
                {
                    var intel = terminal.Model.ID == "CMU3DShipStockTerminalIntelWest";
                    var wallId = intel ? "CMWallMetalAlmayer" : "CMWallReinforcedAlmayer";
                    if (HunterMachineAt(candidate.Uid, wallId, intel ? Vector2.UnitX : Vector2.Zero) != null &&
                        _prototypes.TryIndex<CMU3DModelPrototype>(terminal.Model.ID + "Wall", out var mountedTerminal))
                        match = terminal with { Model = mountedTerminal };
                }
                IReadOnlyList<CMU3DModelPart>? stateParts = null;
                var appearanceKey = string.Empty;
                var paperOffset = Vector2.Zero;
                var printYaw = 0f;
                var printLift = 0f;
                var xenoAnimated = false;
                var cornerYaw = 0f;
                if (match is { } tray && CMU3DHydroTray.IsTray(tray.Model.ID))
                    unsupportedState |= !tray.Exact || _sprites.GetPostShaders(candidate.Sprite).Count > 0 ||
                        !CMU3DHydroTray.TryParts(candidate.Sprite, tray.Model, out stateParts, out appearanceKey);
                if (match is { } folding && folding.Model.FoldingBarricadeLayers.Count != 0)
                    unsupportedState |= !folding.Exact || !TryFoldingBarricade(candidate.Uid, candidate.Sprite,
                        folding.Model, out stateParts);
                if (match is { } grille && grille.Model.GrilleLayers.Count != 0)
                    unsupportedState |= !grille.Exact || !TryGrilleParts(candidate.Uid, candidate.Sprite,
                        grille.Model, out stateParts, out cornerYaw);
                if (match is { } animated && animated.Model.AnimatedCornerBase != null)
                    unsupportedState |= !animated.Exact || !TryAnimatedCorners(candidate.Uid, candidate.Sprite,
                        animated.Model, out stateParts, out cornerYaw);
                if (match is { } mount && mount.Model.EmptyUtilityMount)
                    unsupportedState |= !mount.Exact || !UtilityMountEmpty(candidate.Uid, candidate.Sprite);
                if (match is { } hullMount && hullMount.Model.EmptyHullMount)
                    unsupportedState |= !hullMount.Exact || !HullMountEmpty(candidate.Uid, candidate.Sprite, hullMount.Model);
                if (match is { } xenoMatch && xenoMatch.Model.XenoStates.Count > 0)
                    unsupportedState |= !TryXenoParts(candidate.Sprite, xenoMatch.Model, out stateParts, out xenoAnimated);
                if (match is { } vehicleMatch && vehicleMatch.Model.VehicleLayers.Count > 0)
                    unsupportedState |= !TryVehicleParts(candidate.Uid, candidate.Sprite, vehicleMatch.Model, out stateParts);
                if (match is { } paperMatch && paperMatch.Model.WallPaper)
                    unsupportedState |= !paperMatch.Exact ||
                        !TryPaperOffset(candidate.Uid, candidate.Sprite, paperMatch.Model, out paperOffset);
                if (match is { } tankMatch && tankMatch.Model.ReagentTankAppearance != null)
                {
                    unsupportedState |= !TryReagentTankParts(candidate.Uid, candidate.Sprite, tankMatch.Model,
                        out stateParts, out appearanceKey);
                }
                if (match is { } chargerMatch && chargerMatch.Model.ChargerAppearance != null)
                {
                    unsupportedState |= !TryChargerParts(candidate.Uid, candidate.Sprite, chargerMatch.Model,
                        out stateParts, out appearanceKey);
                }
                if (match is { } foamMatch && foamMatch.Model.FoamAppearance != null)
                {
                    unsupportedState |= !TryFoamParts(candidate.Uid, candidate.Sprite, foamMatch.Model,
                        out stateParts, out appearanceKey);
                }
                var sourceTranslation = Vector2.Zero;
                if (match is { } printed && (printed.Model.ID=="CMU3DPrintedRMCBannerTSE" ||
                    printed.Model.ID.StartsWith("CMU3DPrintedAU14WallFlag", StringComparison.Ordinal) ||
                    printed.Model.ID.StartsWith("CMU3DPrintedRMCOverheadBillboard", StringComparison.Ordinal) ||
                    printed.Model.ID.StartsWith("CMU3DPrintedRMCOverheadRoadsign", StringComparison.Ordinal)))
                    unsupportedState |= !printed.Exact || !TryPrintedMount(candidate.Sprite, printed.Model,
                        candidate.Yaw, out sourceTranslation);
                if (match is { } solutionMatch && solutionMatch.Model.SolutionAppearance != null)
                {
                    unsupportedState |= !TrySolutionGlassParts(candidate.Uid,candidate.Sprite,solutionMatch.Model,
                        candidate.Yaw,out stateParts,out appearanceKey,out sourceTranslation);
                }
                if (match is { } cabinet && (cabinet.Model.ID is "CMU3DMapWoodenCabinet" or "CMU3DMapLockableWoodenCabinet" or "CMU3DMapEngineeringLocker" or "CMU3DMapHydroResearchLocker" or "CMU3DMapTSEPALocker" or "CMU3DMapSalvageLocker" ||
                    cabinet.Model.ID.StartsWith("CMU3DShipLocker", StringComparison.Ordinal) ||
                    cabinet.Model.ID == "CMU3DMapSealedCaseDense" ||
                    StockLockerStates.ContainsKey(cabinet.Model.ID) ||
                    cabinet.Model.ID.StartsWith("CMU3DMapStaffLocker", StringComparison.Ordinal) ||
                    cabinet.Model.ID is "CMU3DMapSteelClosetLockerSteel" or "CMU3DMapSteelClosetLockerSyndicate" or
                        "CMU3DMapSteelClosetWardrobeMixed" ||
                    cabinet.Model.ID.StartsWith("CMU3DMapWardrobe", StringComparison.Ordinal) ||
                    cabinet.Model.ID is "CMU3DHunterRefrigerator" or "CMU3DHunterRefrigeratorRaisedDeck" ||
                    cabinet.Model.ID.StartsWith("CMU3DHunterStorageCloset", StringComparison.Ordinal) ||
                    CoffinCase(cabinet.Model.ID) || StorageCrate(cabinet.Model.ID) || BurialGrave(cabinet.Model.ID)))
                {
                    unsupportedState |= !cabinet.Exact || !TryWoodenCabinet(candidate.Uid, candidate.Sprite,
                        cabinet.Model, out stateParts, out appearanceKey);
                    if (!unsupportedState && cabinet.Model.ID == "CMU3DMapWardrobeBombsuit")
                        sourceTranslation = candidate.Sprite.Offset;
                }
                else if (match is { } mortuary && mortuary.Model.ID is "CMU3DHunterMortuaryCaseNorth" or "CMU3DHunterMortuaryCaseSouth")
                {
                    unsupportedState |= !mortuary.Exact || !TryMortuaryParts(candidate.Uid, candidate.Sprite, mortuary.Model,
                        out stateParts, out appearanceKey);
                }
                else if (match is { } mv && mv.Model.ID == "CMU3DMapMVCable")
                {
                    unsupportedState |= !mv.Exact || !TryMediumVoltageCable(candidate.Uid, candidate.Sprite,
                        mv.Model, out stateParts, out appearanceKey);
                }
                else if (match is { } controller && controller.Model.ID.StartsWith("CMU3DMapAreaPower", StringComparison.Ordinal))
                {
                    unsupportedState |= !controller.Exact || !TryAreaPowerParts(candidate.Uid, candidate.Sprite,
                        controller.Model, candidate.Yaw, out stateParts, out appearanceKey, out sourceTranslation);
                }
                else if (match is { } substation && substation.Model.ID.StartsWith("CMU3DMapSubstation", StringComparison.Ordinal))
                {
                    unsupportedState |= !substation.Exact || !TrySubstationParts(candidate.Uid, candidate.Sprite,
                        substation.Model, out stateParts, out appearanceKey);
                }
                else if (match is { } synthUnit && synthUnit.Model.ID == "CMU3DMapSynthStation")
                {
                    unsupportedState |= !synthUnit.Exact || !TrySynthStationParts(candidate.Uid, candidate.Sprite,
                        synthUnit.Model, out stateParts, out appearanceKey);
                }
                else if (match is { } surgicalTray && surgicalTray.Model.ID == "CMU3DMapEmptySurgicalTray")
                {
                    unsupportedState |= !surgicalTray.Exact || !TryTrayParts(candidate.Uid, candidate.Sprite,
                        surgicalTray.Model, out stateParts, out appearanceKey);
                }
                else if (match is { } garment && garment.Model.ID is
                    "CMU3DMapLockerWearCMArmorM3VLBallistics" or "CMU3DMapLockerWearRMCArmorTMCCAlt" or
                    "CMU3DMapOuterwearCMArmorM3Medium" or
                    "CMU3DMapOuterwearRMCArmorCBRNAdvanced" or
                    "CMU3DMapOuterwearRMCArmorM4RLight" or
                    "CMU3DMapOuterwearRMCArmorM4RMarshallMedium" or
                    "CMU3DMapOuterwearRMCArmorTMCC" or
                    "CMU3DMapOuterwearRMCArmourM4TSEPA")
                {
                    unsupportedState |= !garment.Exact || Math.Abs(MathF.IEEERemainder(candidate.Yaw, MathF.Tau)) > 1e-5 ||
                        !TryGarmentParts(candidate.Uid, candidate.Sprite,
                        garment.Model, out stateParts, out appearanceKey);
                }
                else if (match is { } welding && welding.Model.ID is "CMU3DMapRMCHelmetWelding" or "CMU3DMapRMCWeldingGoggles" or
                         "CMU3DMapEyewearRMCWeldingGogglesSuperior" or "CMU3DMapEyewearRMCGlassesReagentHUDGlasses")
                {
                    unsupportedState |= !welding.Exact || !TryWeldingParts(candidate.Uid, candidate.Sprite,
                        welding.Model, out stateParts, out appearanceKey);
                }
                else if (match is { } dispenser && dispenser.Model.ID is "CMU3DMapNanoMed" or
                    "CMU3DMohawkNanoMedNorth" or "CMU3DMohawkNanoMedWest" or "CMU3DMohawkNanoMedEast" or
                    "CMU3DMapColMarTechEquipment" or "CMU3DMapColMarTechGuns" or "CMU3DMapColMarTechFood" or
                    "CMU3DMapUniformRackClothing" or
                    "CMU3DMapUniformRackDress" or
                    "CMU3DMapUniformRackExperimental" or
                    "CMU3DMapUniformRackGear" or
                    "CMU3DMapUniformRackMedicalGear" or
                    "CMU3DShipColMarTechClothing" or "CMU3DShipColMarTechPolice" or
                    "CMU3DShipColMarTechMedicalGear" or
                    "CMU3DShipColMarTechCombatTechnicianGear" or
                    "CMU3DShipColMarTechFireteamLeaderGear" or
                    "CMU3DShipColMarTechGear" or
                    "CMU3DShipColMarTechSmartGunOperatorGear" or
                    "CMU3DShipColMarTechSpecialistGear" or
                    "CMU3DShipColMarTechMedicalEquipment" or
                    "CMU3DShipColMarTechIntel" or
                    "CMU3DShipColMarTechRequisitionsAmmo" or
                    "CMU3DShipColMarTechMedical" or "CMU3DShipColMarTechMedicalRaisedDeck" or "CMU3DShipColMarTechMedicalInset" or
                    "CMU3DShipColMarTechAttachments" or "CMU3DShipColMarTechCargoAmmo" or
                    "CMU3DShipColMarTechCargoAttachments" or "CMU3DShipColMarTechCargoGuns")
                {
                    unsupportedState |= !dispenser.Exact || !TryCaseOverlay(candidate.Uid, candidate.Sprite,
                        dispenser.Model, 1, "off", null, out stateParts, out appearanceKey);
                }
                else if (match is { } telecom && TelecomOverlay(telecom.Model.ID) is { } poweredOverlay)
                {
                    unsupportedState |= !telecom.Exact || !TryTelecomParts(candidate.Uid, candidate.Sprite,
                        telecom.Model, poweredOverlay, out stateParts, out appearanceKey);
                }
                else if (match is { } glass && glass.Model.HunterWindowStates.Count > 0)
                    unsupportedState |= !glass.Exact || !TryHunterWindow(candidate.Sprite, glass.Model, out stateParts);
                else if (match is { } deckLight && deckLight.Model.HunterDeckLight)
                    unsupportedState |= !deckLight.Exact || !TryHunterDeckLight(candidate.Sprite, deckLight.Model, out stateParts);
                else if (match is { } basin && basin.Model.ID is ("CMU3DMapWashbasinWall" or "CMU3DMapWashbasinStem"))
                    unsupportedState |= !basin.Exact || !TryWashbasin(_catalog!, candidate.Uid, candidate.Sprite,
                        basin.Model, out stateParts, out appearanceKey);
                else if (match is { Model.ID: "CMU3DMapFoldedUniformJungle" } uniform)
                {
                    if (_catalog!.FoldedUniform(uniform, candidate.Sprite.BaseRSI?.Path.ToString()) is { } selectedUniform)
                    {
                        match = selectedUniform;
                        unsupportedState |= !TrySpriteParts(candidate.Sprite, selectedUniform.Model, out stateParts, out appearanceKey);
                    }
                    else
                        unsupportedState = true;
                }
                else if (match is { } carry && (carry.Model.ID is "CMU3DMapMedicCarryBag" or "CMU3DMapMedicCarryBelt" ||
                         carry.Model.ID.StartsWith("CMU3DMapFieldBelt", StringComparison.Ordinal) ||
                         carry.Model.ID.StartsWith("CMU3DMapCarryBag", StringComparison.Ordinal) &&
                         carry.Model.SpriteStates.ContainsKey("closed")))
                {
                    if (_catalog!.MedicBelt(carry, candidate.Sprite.BaseRSI?.Path.ToString()) is { } selectedBelt)
                    {
                        match = selectedBelt;
                        unsupportedState |= !TryMedicBelt(candidate.Uid, candidate.Sprite, selectedBelt.Model,
                            out stateParts, out appearanceKey);
                    }
                    else
                        unsupportedState = true;
                }
                else if (match is { } kit && kit.Model.ID is ("CMU3DMapFirstAidCase" or "CMU3DMapBurnAidCase" or
                    "CMU3DMapToxinAidCase" or "CMU3DMapRadiationAidCase"))
                {
                    if (candidate.Sprite.Offset == new Vector2(0,.875f) && id=="CMFirstAidKitFilled" &&
                        _catalog!.FirstAidWallCase(kit) is { } wallKit)
                    {
                        match = wallKit;
                        unsupportedState |= !TryFirstAidCaseParts(candidate.Uid,candidate.Sprite,wallKit.Model,out stateParts,out appearanceKey) ||
                            !TryFirstAidWallPlacement(_catalog,candidate.Uid,wallKit.Model,stateParts,candidate.Yaw,out sourceTranslation);
                    }
                    else
                    {
                        var translated=kit.Exact && TryPlacedMaterialOffset(candidate.Uid,candidate.Sprite,kit.Model,
                            candidate.Yaw,out sourceTranslation);
                        unsupportedState |= !kit.Exact ||
                            !TryFirstAidCaseParts(candidate.Uid,candidate.Sprite,kit.Model,out stateParts,out appearanceKey,translated);
                    }
                }
                else if (match is { } smes && smes.Model.ID == "CMU3DMapEmptySMES")
                    unsupportedState |= !smes.Exact || !TrySmesParts(candidate.Uid, candidate.Sprite, smes.Model,
                        out stateParts, out appearanceKey);
                else if (match is { } canister && (canister.Model.ID.StartsWith("CMU3DMapGasCanister", StringComparison.Ordinal) ||
                         canister.Model.ID.StartsWith("CMU3DMapPressureVessel", StringComparison.Ordinal)))
                    unsupportedState |= !canister.Exact || !TryCanisterParts(candidate.Uid, candidate.Sprite,
                        canister.Model, out stateParts, out appearanceKey);
                else if (match is { } fire && fire.Model.ID is "CMU3DMapBrazier" or "CMU3DCampfireCloud")
                {
                    unsupportedState |= !TryCampfire(_catalog!, candidate.Uid, candidate.Sprite, fire,
                        out var pose, out stateParts, out appearanceKey);
                    match = pose;
                }
                else if (match is { } recorder && recorder.Model.ID is "CMU3DMapUniversalRecorder" or "CMU3DMapRegulationTape")
                    unsupportedState |= !recorder.Exact ||
                        !TryRecorderParts(candidate.Uid,candidate.Sprite,recorder.Model,out stateParts,out appearanceKey);
                else if (match is { } hunterTelecom && hunterTelecom.Model.ID.StartsWith("CMU3DHunterTelecom", StringComparison.Ordinal))
                    unsupportedState |= !hunterTelecom.Exact || !TryHunterTelecom(candidate.Uid, candidate.Sprite, hunterTelecom.Model,
                        out stateParts, out appearanceKey);
                else if (match is { } machine && machine.Model.ID.StartsWith("CMU3DHunterAppliance", StringComparison.Ordinal) &&
                         machine.Model.ReferenceState is not ("grinder" or "table2-idle"))
                    unsupportedState |= !machine.Exact || !TryHunterAppliance(candidate.Sprite, machine.Model,
                        out stateParts, out appearanceKey);
                else if (match is { } cart && (cart.Model.ID == "CMU3DShipWaterCart" ||
                         cart.Model.ID.StartsWith("CMU3DHunterTank", StringComparison.Ordinal)))
                    unsupportedState |= !cart.Exact || !TryHunterTank(candidate.Uid, candidate.Sprite, cart.Model,
                        out stateParts, out appearanceKey);
                else if (match is { } cooler && cooler.Model.ID is "CMU3DHunterCoolingEast" or "CMU3DHunterCoolingWest")
                    unsupportedState |= !cooler.Exact || !TryHunterCooling(candidate.Uid, candidate.Sprite, cooler.Model,
                        out stateParts, out appearanceKey);
                else if (match is { } hunterPower && (hunterPower.Model.ID == "CMU3DHunterLowerPowerCabinet" ||
                         hunterPower.Model.ID.StartsWith("CMU3DHunterMainPowerCabinet", StringComparison.Ordinal)))
                    unsupportedState |= !hunterPower.Exact || !TryHunterPowerCabinet(candidate.Uid, candidate.Sprite, hunterPower.Model,
                        out stateParts, out appearanceKey);
                else if (match is { } workstation && workstation.Model.ID.StartsWith("CMU3DMapWorkstation", StringComparison.Ordinal))
                    unsupportedState |= !workstation.Exact || !TryWorkstationParts(candidate.Uid, candidate.Sprite,
                        workstation.Model, out stateParts, out appearanceKey);
                else if (match is { } health && (health.Model.ReferencePrototype == "CMUYautjaHunterShuttleHealthMonitor" ||
                    health.Model.ID is "CMU3DHunterCrewTableLeft" or "CMU3DHunterCrewTableRight" ||
                    health.Model.ID.StartsWith("CMU3DHunterCrewHull", StringComparison.Ordinal)))
                    unsupportedState |= !health.Exact || !TryHunterHealthMonitor(candidate.Uid,candidate.Sprite,health.Model,
                        out stateParts,out appearanceKey);
                else if (match is { } arcade && arcade.Model.ID is "CMU3DShopSpaceVillainArcade" or "CMU3DShopBlockGameArcade")
                    unsupportedState |= !arcade.Exact || !TryArcadeParts(candidate.Uid,candidate.Sprite,arcade.Model,candidate.Yaw,
                        out stateParts,out appearanceKey,out sourceTranslation);
                else if (match is { } cigarettes && (cigarettes.Model.ID is "CMU3DShipEquipmentVendor" or "CMU3DMapCashSnackVendor" || cigarettes.Model.ID.StartsWith("CMU3DMapCigaretteVendor", StringComparison.Ordinal) ||
                         cigarettes.Model.ID.StartsWith("CMU3DShopCabinet",StringComparison.Ordinal) && cigarettes.Model.SpriteStates.ContainsKey("normal-unshaded")))
                    unsupportedState |= !cigarettes.Exact ||
                        !TryCigaretteVendorParts(candidate.Uid, candidate.Sprite, cigarettes.Model, out stateParts, out appearanceKey);
                else if (match is { } chairPose && chairPose.Model.ReferencePrototype == "RMCWheelchair")
                    unsupportedState |= !chairPose.Exact || !TryWheelchair(_catalog!, candidate.Uid, candidate.Sprite,
                        chairPose.Model, out stateParts, out appearanceKey);
                else if (match is { } pile && pile.Model.ID == "CMU3DMapWreckPile0")
                    unsupportedState |= !pile.Exact || !TryPileup(_catalog!, candidate.Uid, candidate.Sprite, pile.Model,
                        out stateParts, out appearanceKey);
                else if (match is { } jukebox && jukebox.Model.ID == "CMU3DMapMusicBoxSelector")
                    unsupportedState |= !jukebox.Exact || !TryMusicBox(_catalog!, candidate.Sprite, jukebox.Model,
                        out stateParts, out appearanceKey);
                else if (match is { } tent && tent.Model.ID.StartsWith(TentPrefix, StringComparison.Ordinal))
                    unsupportedState |= !tent.Exact || !TryFieldTent(_catalog!, candidate.Sprite, tent.Model,
                        out stateParts, out appearanceKey);
                else if (match is { } pad && pad.Model.ID.StartsWith(CargoPadPrefix, StringComparison.Ordinal))
                {
                    unsupportedState |= !pad.Exact || !TryCargoPad(_catalog!, candidate.Uid, candidate.Sprite, pad.Model,
                        out stateParts, out appearanceKey, out cornerYaw);
                    hasCargoPad |= !unsupportedState;
                }
                else if (match is { } blue && blue.Model.ID.StartsWith(BlueLoaderPrefix, StringComparison.Ordinal))
                {
                    unsupportedState |= !blue.Exact || !TryBlueLoader(_catalog!, candidate.Uid, candidate.Sprite,
                        blue.Model, out stateParts, out appearanceKey);
                    hasBlueLoader |= !unsupportedState;
                }
                else if (match is { } wreck && wreck.Model.ID.StartsWith("CMU3DMapCollapsedLoader", StringComparison.Ordinal))
                    unsupportedState |= !wreck.Exact || !TryLoaderWreck(_catalog!, candidate.Uid, candidate.Sprite,
                        wreck.Model, out stateParts, out appearanceKey);
                else if (match is { } hunterPipe && hunterPipe.Model.ID.StartsWith("CMU3DMapHunterPipe", StringComparison.Ordinal))
                    unsupportedState |= !hunterPipe.Exact || !MatchesHunterPipe(candidate.Uid, candidate.Sprite, hunterPipe.Model);
                else if (gasPipe && match is { } pipePose)
                    unsupportedState |= !pipePose.Exact || !TryGasPipe(_catalog!,candidate.Uid,candidate.Sprite,
                        pipePose.Model,candidate.Yaw,out stateParts,out appearanceKey);
                else if (match is { } freezer && freezer.Model.ID == "CMU3DShipFreezer")
                    unsupportedState |= !freezer.Exact || !TryShipFreezer(candidate.Uid, candidate.Sprite,
                        freezer.Model, candidate.Yaw, out stateParts, out appearanceKey);
                else if (match is { } scrubber && (scrubber.Model.ID=="CMU3DMapAirScrubber" || scrubber.Model.ReferencePrototype is "CMVentPump" or "GasPassiveVent" or "GasVentPump" or "CMUOutletInjector" or "GasFilter" or "GasMixer" or "CMUGasMixerFlipped"))
                    unsupportedState |= !scrubber.Exact || !TryAirScrubber(_catalog!,candidate.Uid,candidate.Sprite,
                        scrubber.Model,candidate.Yaw,out stateParts,out appearanceKey);
                else if (match is { } radio && radio.Model.ID == "CMU3DWallIntercom")
                {
                    unsupportedState |= !radio.Exact ||
                        !TryIntercomParts(candidate.Uid, candidate.Sprite, radio.Model, out stateParts, out appearanceKey);
                }
                else if (match is { } tube && (tube.Model.ID.StartsWith("CMU3DMapStationTube", StringComparison.Ordinal) ||
                                               tube.Model.ID.StartsWith("CMU3DMapSmallWallLight", StringComparison.Ordinal) ||
                                               tube.Model.ID == "CMU3DMapSmallPostLight"))
                {
                    unsupportedState |= !tube.Exact ||
                        !TryStationTube(candidate.Uid, candidate.Sprite, tube.Model, out stateParts, out appearanceKey);
                    var yaw = candidate.Yaw;
                    if (tube.Model.ID != "CMU3DMapSmallPostLight" &&
                        TryWallMount(candidate.Uid, tube.Model, ref yaw, out var insideTubeWall, out var tubeOffset) && !insideTubeWall)
                        sourceTranslation = tubeOffset + new Vector2(MathF.Sin(yaw), -MathF.Cos(yaw));
                    else if (tube.Model.ID.StartsWith("CMU3DMapSmallWallLight",StringComparison.Ordinal))
                    {
                        var towardWall = candidate.Yaw + MathF.PI;
                        sourceTranslation = FitFixtureBacking(_catalog!,candidate.Uid,tube.Model,towardWall,
                            new Vector2(MathF.Sin(towardWall),-MathF.Cos(towardWall)),Vector2.Zero);
                    }
                }
                else if (match is { } printMatch && printMatch.Model.ID == "CMU3DMapSiliconPrint")
                    unsupportedState |= !printMatch.Exact || !TrySiliconPrint(_catalog!, candidate.Uid, candidate.Sprite, printMatch.Model,
                        out stateParts, out appearanceKey, out paperOffset, out printYaw, out printLift);
                else if (match is { } fleetMatch && fleetMatch.Model.ID.StartsWith("CMU3DMapStreetFleet", StringComparison.Ordinal))
                    unsupportedState |= !fleetMatch.Exact || !TryStreetFleet(_catalog!, candidate.Sprite, fleetMatch.Model,
                        out stateParts, out appearanceKey);
                else if (match is { } barTap && barTap.Model.ID.StartsWith("CMU3DMapBarTap", StringComparison.Ordinal))
                    unsupportedState |= !barTap.Exact || !TryBarTap(_catalog!, candidate.Sprite, barTap.Model,
                        out stateParts, out appearanceKey);
                else if (match is { } deckStand && deckStand.Model.ID.StartsWith("CMU3DMapDeckStand", StringComparison.Ordinal))
                    unsupportedState |= !deckStand.Exact || !TryDeckStand(_catalog!, candidate.Sprite, deckStand.Model,
                        out stateParts, out appearanceKey);
                else if (match is { } alleyMatch && alleyMatch.Model.ID.StartsWith("CMU3DMapAlleyBin", StringComparison.Ordinal))
                    unsupportedState |= !alleyMatch.Exact || !TryAlleyBin(_catalog!, candidate.Uid, candidate.Sprite, alleyMatch.Model,
                        out stateParts, out appearanceKey);
                else if (match is { } wideVentMatch && wideVentMatch.Model.ID == "CMU3DMapVentUnit0")
                    unsupportedState |= !wideVentMatch.Exact || !TryVentUnit(_catalog!, candidate.Sprite, wideVentMatch.Model,
                        out stateParts, out appearanceKey);
                else if (match is { Model.ID: "CMU3DMapBookcase" } bookcase)
                {
                    unsupportedState |= !bookcase.Exact || !TryBookcase(candidate.Uid, candidate.Sprite,
                        bookcase.Model, out stateParts, out appearanceKey);
                }
                else if (!fireCabinet && match is { } spriteMatch && spriteMatch.Model.SpriteStates.Count > 0)
                {
                    var placedOffset = spriteMatch.Exact && TryPlacedMaterialOffset(candidate.Uid, candidate.Sprite,
                        spriteMatch.Model, candidate.Yaw, out sourceTranslation);
                    if (spriteMatch.Exact && spriteMatch.Model.ID == "CMU3DShipCatClock" &&
                        candidate.Sprite.Offset == new Vector2(-.8125f, .125f))
                        placedOffset = true;
                    if (spriteMatch.Model.ID.StartsWith("CMU3DBlueHullTube", StringComparison.Ordinal))
                        unsupportedState |= !spriteMatch.Exact || id != "RMCLighttubeBlueWall";
                    if (spriteMatch.Model.ID == "CMU3DMapProduceProcessor")
                        unsupportedState |= !spriteMatch.Exact || Math.Abs(candidate.Yaw) > .00001f;
                    unsupportedState |= !TrySpriteParts(candidate.Sprite, spriteMatch.Model,
                        out stateParts, out appearanceKey, placedOffset);
                    if (!unsupportedState && spriteMatch.Exact)
                        stateParts = FitBinaryCrossing(candidate.Uid, candidate.Yaw, spriteMatch.Model.ID,
                            stateParts, ref appearanceKey);
                    if (spriteMatch.Model.ID.StartsWith("CMU3DMapShipCamera", StringComparison.Ordinal) &&
                        !spriteMatch.Model.RotateGroundOffset)
                        sourceTranslation = CameraMountOffset(_catalog!, candidate.Uid, spriteMatch.Model, candidate.Yaw, out _);
                    else if (spriteMatch.Model.ID.StartsWith("CMU3DMapColonyCamera", StringComparison.Ordinal))
                    {
                        var assembly = spriteMatch.Model.ReferencePrototype == "SurveillanceCameraAssembly";
                        unsupportedState |= !spriteMatch.Exact || candidate.Sprite.EnableDirectionOverride ||
                            (!assembly && !HasColonyCameraLayer(candidate.Uid, candidate.Sprite));
                        sourceTranslation = CameraMountOffset(_catalog!, candidate.Uid, spriteMatch.Model, candidate.Yaw, out var forward);
                        if (forward && !unsupportedState)
                        {
                            stateParts = ReverseCameraDepth(stateParts, spriteMatch.Model.ReferenceDirection);
                            appearanceKey += ":forward-wall";
                        }
                    }
                }
                if (match is { } slabMatch && HasSlabOpening(slabMatch.Model))
                    unsupportedState |= !slabMatch.Exact ||
                        !TrySlabPlan(candidate.Uid, candidate.Sprite, slabMatch.Model, candidate.Yaw, sourceTranslation);
                if (match is { } layered && layered.Model.AirlockLayers.Count > 0)
                    unsupportedState |= !layered.Exact || !TryLayeredAirlock(candidate.Uid, candidate.Sprite, layered.Model, out stateParts);
                if (match is { } doorMatch && doorMatch.Model.DoorSpriteStates.Count > 0)
                {
                    unsupportedState |= !TryDoorParts(candidate.Uid, candidate.Sprite, doorMatch.Model,
                        out stateParts, out appearanceKey);
                }
                if (match is { } lightMatch && lightMatch.Model.PoweredLightStates.Count > 0)
                {
                    unsupportedState |= !TryPoweredLightParts(candidate.Uid, candidate.Sprite, lightMatch.Model,
                        out stateParts, out appearanceKey);
                }
                if (match is { } buttonMatch && buttonMatch.Model.DoorButtonStates.Count > 0)
                {
                    unsupportedState |= !TryDoorButtonParts(candidate.Uid, candidate.Sprite, buttonMatch.Model,
                        out stateParts, out appearanceKey);
                }
                if (match is { } barricadeMatch && barricadeMatch.Model.BarricadeDamageStates.Count > 0)
                {
                    unsupportedState |= !TryBarricadeParts(candidate.Uid, candidate.Sprite, barricadeMatch.Model,
                        out stateParts, out appearanceKey);
                }
                var useModel = match.HasValue && (match.Value.Exact || _window?.Inherited.Pressed == true) && !unsupportedState;
                if (!useModel && _window?.Fallbacks.Pressed == false)
                {
                    omitted++;
                    continue;
                }
                _entityBoxes.Clear();
                var position = candidate.Position - origin;
                var renderYaw = candidate.Yaw;
                IReadOnlyList<CMU3DModelPart>? resolvedParts = null;
                if (useModel)
                {
                    var model = match!.Value.Model;
                    var groundOffset = CMU3DSceneLayout.GroundPivot(model, candidate.Yaw, candidate.Sprite.NoRotation);
                    if (model.ID == "CMU3DShipEquipmentVendor" && candidate.Meta.EntityPrototype?.ID == "CMVendorSEA")
                        sourceTranslation += EquipmentWallOffset(candidate.Uid);
                    // CMU14 - align the edge with the fixed platform corner, independently of movable props.
                    if (model.ID == "CMU3DSandbagBarricade")
                    {
                        var outward = CMU3DSpriteAppearance.RotateOffset(new Vector2(0, -1), candidate.Yaw);
                        var corner = candidate.Position + outward;
                        var hasPlatform = false;
                        var hasStrata = false;
                        foreach (var part in _ordered)
                        {
                            var platformId = part.Meta.EntityPrototype?.ID;
                            if (platformId is not ("CMPlatform" or "RMCPlatformStrata") ||
                                Vector2.DistanceSquared(corner, part.Position) > .0001f ||
                                TerminatingOrDeleted(part.Uid) || Transform(part.Uid).ParentUid != Transform(candidate.Uid).ParentUid)
                                continue;
                            hasPlatform |= platformId == "CMPlatform";
                            hasStrata |= platformId == "RMCPlatformStrata";
                            if (hasPlatform && hasStrata)
                            {
                                sourceTranslation += .5f * outward;
                                break;
                            }
                        }
                    }
                    position += groundOffset + sourceTranslation;
                    renderYaw = CMU3DSceneLayout.RenderYaw(model, candidate.Yaw, candidate.Sprite.NoRotation,
                        candidate.Sprite.SnapCardinals) + (float) candidate.Sprite.Rotation.Theta;
                    if (shadeYaw is { } supportYaw)
                        renderYaw = supportYaw;
                    if (model.VehicleTurretPrototypes.Length > 0 &&
                        TryVehiclePose(candidate.Uid, out var mountPosition, out var mountYaw))
                    {
                        position = mountPosition - origin + model.GroundOffset;
                        renderYaw = CMU3DSceneLayout.RenderYaw(model, (float) mountYaw.Theta, false, false);
                    }
                    if (model.OpeningFacingTargets.Length > 0)
                        renderYaw = OpeningFacingYaw(candidate.Uid, model, renderYaw);
                    IReadOnlyList<CMU3DModelPart> parts = stateParts ?? model.Parts;
                    if (match.Value.Exact && model.ID is ("CMU3DHybrisaHeavyShutter" or "CMU3DHybrisaHeavyShutterOpen") &&
                        candidate.Meta.EntityPrototype?.ID == "RMCShutterHybrisa" &&
                        _prototypes.TryIndex<CMU3DModelPrototype>(model.ID + "Dispense", out var counterShutter))
                    {
                        var shutterXform = Transform(candidate.Uid);
                        foreach (var peer in _ordered)
                        {
                            if (peer.Meta.EntityPrototype?.ID is not ("CMUTableReinforcedRequisitionDispenseNorth" or
                                "CMUTableReinforcedRequisitionDispenseSouth"))
                                continue;
                            var tableXform = Transform(peer.Uid);
                            if (tableXform.ParentUid != shutterXform.ParentUid || tableXform.LocalPosition != shutterXform.LocalPosition)
                                continue;
                            parts = counterShutter.Parts;
                            break;
                        }
                    }
                    if (match.Value.Exact && model.ID == "CMU3DEmptyLightReplacerCloud")
                        parts = LightReplacerParts(candidate.Uid, model, parts, lightReplacerCounts);
                    if (match.Value.Exact && model.ID == "CMU3DHandRMCRadioHandheldColonyOffCloud")
                    {
                        var radioTransform = Transform(candidate.Uid);
                        if (radioCounts.GetValueOrDefault((radioTransform.ParentUid, radioTransform.LocalPosition)) > 1 &&
                            _prototypes.TryIndex<CMU3DModelPrototype>(model.ID + "Resting", out var restingRadio) &&
                            TrySpriteParts(candidate.Sprite, restingRadio, out var restingParts, out _))
                        {
                            parts = restingParts;
                        }
                    }
                    if (model.FixedAirlockFacing)
                        renderYaw = MathF.PI / 2 + ResidualSpriteYaw(candidate.Yaw, SourceCardinal(candidate.Yaw));
                    else if (model.PinnedAirlock)
                    {
                        var airlockGridYaw = Transform(candidate.Uid).GridUid is {} airlockGrid ? (float)_transform.GetWorldRotation(airlockGrid).Theta : 0;
                        renderYaw = airlockGridYaw + (model.ReferenceDirection switch { 1 => MathF.PI, 2 => MathF.PI / 2, 3 => -MathF.PI / 2, _ => 0f });
                    }
                    else if (model.HunterWindowStates.Count > 0)
                        renderYaw = Transform(candidate.Uid).GridUid is {} windowGrid ? (float)_transform.GetWorldRotation(windowGrid).Theta : 0;
                    else if (model.AnimatedCornerBase != null || model.GrilleLayers.Count != 0 ||
                             model.ID.StartsWith(CargoPadPrefix, StringComparison.Ordinal))
                        renderYaw = cornerYaw;
                    else if (model.CornerSurfaces.Length == 32 && TryConnections(candidate.Uid, out var cornerMask, out var cornerGridYaw,
                            alignToWalls: false, corners: true))
                    {
                        renderYaw = cornerGridYaw;
                        if (!_connectedParts.TryGetValue((model.ID, cornerMask), out var corners))
                        {
                            corners = CMU3DSceneLayout.CornerParts(model, cornerMask);
                            _connectedParts[(model.ID, cornerMask)] = corners;
                        }
                        parts = corners;
                    }
                    else if (model.ConnectToNeighbours && TryConnections(candidate.Uid, out var mask, out var gridYaw,
                            string.IsNullOrEmpty(model.SupportSurface)))
                    {
                        renderYaw = gridYaw;
                        if (!_connectedParts.TryGetValue((model.ID, mask), out var connected))
                        {
                            connected = CMU3DSceneLayout.ConnectedParts(model.Parts, mask, model.SupportSurface, model.ConnectionEndInset);
                            _connectedParts[(model.ID, mask)] = connected;
                        }
                        parts = connected;
                        if (TryPrisonWindowParts(candidate.Uid, model, mask, gridYaw, connected, out var prisonParts, out _))
                            parts = prisonParts;
                    }
                    else if (model.ID == "CMU3DShipVideoBankEast")
                    {
                        var displayTransform = Transform(candidate.Uid);
                        foreach (var backing in _ordered)
                        {
                            if (backing.Meta.EntityPrototype?.ID != "RMCWallHybrisaReinforced")
                                continue;
                            var wallTransform = Transform(backing.Uid);
                            if (!wallTransform.Anchored || wallTransform.ParentUid != displayTransform.ParentUid ||
                                wallTransform.LocalPosition != displayTransform.LocalPosition)
                                continue;
                            // The diagonal ribs stand .102 tile beyond the hull's .478 face.
                            position += new Vector2(MathF.Sin(renderYaw), -MathF.Cos(renderYaw)) * .102f;
                            break;
                        }
                    }
                    // CMU14 prior: else if (model.ID == "CMU3DShipCatClock" && candidate.Sprite.Offset == Vector2.Zero &&
                    // CMU14 prior: else if (model.ID is ("CMU3DShipCatClock" or "CMU3DMapRMCWoodClock" or "CMU3DMapRMCGoldClock") && candidate.Sprite.Offset == Vector2.Zero &&
                    else if (model.ID is ("CMU3DShipCatClock" or "CMU3DMapRMCWoodClock" or "CMU3DMapRMCGoldClock" or "CMU3DMapWallFireLocker") && candidate.Sprite.Offset == Vector2.Zero &&
                             TryWallMount(candidate.Uid, model, ref renderYaw, out _, out var clockOffset))
                        position += clockOffset;
                    else if (model.WallPaper && candidate.Sprite.Offset != Vector2.Zero &&
                             TryAdjacentPaper(candidate.Uid, candidate.Sprite, model, out var paperShift,
                                 out var paperYaw, out var paperLift))
                    {
                        position += paperShift;
                        renderYaw = paperYaw;
                        _surfaceOffsets[candidate.Uid] = Vector3.UnitZ * paperLift;
                    }
                    else if (model.ID.StartsWith("CMU3DPrintedRMCOverheadBillboard", StringComparison.Ordinal) &&
                             TryBillboardBeam(candidate.Uid, model.ReferencePrototype, candidate.Yaw,
                                 out var beamOffset, out var beamLift))
                    {
                        position += beamOffset;
                        _surfaceOffsets[candidate.Uid] = Vector3.UnitZ * beamLift;
                    }
                    else if (model.ID == "CMU3DMapSiliconPrint")
                    {
                        renderYaw = printYaw;
                        _surfaceOffsets[candidate.Uid] = Vector3.UnitZ * printLift;
                    }
                    else if (model.ID is ("CMU3DWallIntercom" or "CMU3DShipCatClock") && candidate.Sprite.Offset!=Vector2.Zero)
                        position += IntercomMountOffset(candidate.Uid,candidate.Sprite.Offset,ref renderYaw);
                    else if (model.WallMounted && TryResolvedWallMount(_catalog!,candidate.Uid, model, ref renderYaw, out var inside, out var wallOffset))
                    {
                        position += wallOffset;
                        if (inside)
                        {
                            var mountFacing = Transform(candidate.Uid).LocalRotation.GetDir();
                            var recessedTube = model.PoweredLightStates.Count > 0 &&
                                !model.ID.StartsWith("CMU3DMapTubeHousing", StringComparison.Ordinal) &&
                                model.ReferenceRsi?.EndsWith("/LightingOffset/light_tube.rsi", StringComparison.Ordinal) == true &&
                                mountFacing != Direction.South && !(mountFacing == Direction.East && appearanceKey == "ptube1");
                            var mountedKey = model.ID + ":" + appearanceKey + (recessedTube ? ":recessed-tube" : "");
                            if (!_insideWallParts.TryGetValue(mountedKey, out var mounted))
                            {
                                mounted = CMU3DSceneLayout.InsideWallParts(parts, recessedTube);
                                _insideWallParts[mountedKey] = mounted;
                            }
                            parts = mounted;
                        }
                        else if (model.ID == "CMU3DWallTelevision" && HasRibbedBacking(candidate.Uid))
                        {
                            const string raisedTvKey = "CMU3DWallTelevision:ribbed-wall";
                            if (!_insideWallParts.TryGetValue(raisedTvKey, out var raised))
                            {
                                raised = CMU3DSceneLayout.RibbedWallTvParts(parts);
                                _insideWallParts[raisedTvKey] = raised;
                            }
                            parts = raised;
                        }
                    }
                    else if (model.ID.StartsWith("CMU3DMapStockApc", StringComparison.Ordinal))
                    {
                        var looseKey = model.ID + ":" + appearanceKey + ":loose";
                        if (!_insideWallParts.TryGetValue(looseKey, out var loose))
                        {
                            loose = LooseStockApc(model, parts);
                            _insideWallParts[looseKey] = loose;
                        }
                        parts = loose;
                    }
                    else if (model.ID == "CMU3DMapSignalControlBaseSouth" && match.Value.Exact &&
                             candidate.Meta.EntityPrototype?.ID == "SignalButton" && OnNavigationGrille(candidate.Uid))
                    {
                        // The nine sprite rows span the grille's .1875-tile height.
                        // Preserve cap relief and use the grille plane as the rear of the casing.
                        var grilleKey = model.ID + ":" + appearanceKey + ":grille";
                        if (!_insideWallParts.TryGetValue(grilleKey, out var mountedSignal))
                        {
                            static Vector3 OnGrille(Vector3 point) =>
                                new(point.X, point.Y + .499f, .5325f + (point.Z - 1.14375f) * (2f / 3f));
                            mountedSignal = parts.Select(p => new CMU3DModelPart
                            {
                                Min = OnGrille(p.Min), Max = OnGrille(p.Max),
                                Color = p.Color, Shape = p.Shape, Surface = p.Surface, Label = p.Label,
                                SurfaceAxis = p.SurfaceAxis, Unshaded = p.Unshaded,
                            }).ToArray();
                            _insideWallParts[grilleKey] = mountedSignal;
                        }
                        parts = mountedSignal;
                    }
                    else if (model.ID.StartsWith("CMU3DMapSignalControl", StringComparison.Ordinal))
                    {
                        var looseKey = model.ID + ":loose";
                        if (!_insideWallParts.TryGetValue(looseKey, out var loose))
                        {
                            var center = 1.55f + (model.ReferenceDirection switch { 0 => 0, 1 => 6, _ => 4 }) / 32f;
                            loose = parts.Select(p => new CMU3DModelPart
                            {
                                Min = new Vector3(p.Min.X, p.Min.Z - center, -.499f - p.Max.Y),
                                Max = new Vector3(p.Max.X, p.Max.Z - center, -.499f - p.Min.Y),
                                Color = p.Color, Shape = p.Shape, Surface = p.Surface, Label = p.Label,
                                SurfaceAxis = CMU3DSurfaceAxis.XY, Unshaded = p.Unshaded,
                            }).ToArray();
                            _insideWallParts[looseKey] = loose;
                        }
                        parts = loose;
                    }
                    else if (model.WallMounted && HasComp<CMU3DVehicleCabinComponent>(mapUid))
                    {
                        // Cabin fixtures are placed directly against custom hull art.
                        // Undo the ordinary model's half-tile wall-face offset.
                        position += new Vector2(-MathF.Sin(renderYaw), MathF.Cos(renderYaw)) * .5f;
                    }
                    else if (model.FaceAwayFromWall)
                    {
                        renderYaw = ApplianceYaw(candidate.Uid, model, renderYaw);
                        if (model.BackWallMountTargets.Length > 0)
                        {
                            var offset = BackWallMountOffset(candidate.Uid, model, renderYaw);
                            position += offset;
                            if (offset != Vector2.Zero && model.ID == "CMU3DMapCashSnackVendor")
                            {
                                var key = model.ID + ":" + appearanceKey + ":recessed";
                                if (!_insideWallParts.TryGetValue(key,out var front))
                                    _insideWallParts[key] = front = RecessedCashVendor(parts);
                                parts = front;
                            }
                        }
                    }
                    else if (model.BackWallMountTargets.Length > 0 && model.Placement != "surface" && model.ID!="CMU3DMapFirstAidWallCase")
                        position += BackWallMountOffset(candidate.Uid, model, renderYaw);
                    else if (model.WindowMountTargets.Length > 0)
                        position += WindowMountOffset(candidate.Uid, model, renderYaw);
                    if (TryPrisonWallReliefParts(candidate.Uid, model, renderYaw, parts, out var joinedPrisonWall))
                        parts = joinedPrisonWall;
                    if (model.PanelEndTargets.Length > 0)
                        parts = FitPanelEnds(candidate.Uid, model, renderYaw, parts,
                            position - (candidate.Position - origin + model.GroundOffset));
                    if (hasCabinSeats && match.Value.Exact && model.ID.StartsWith("CMU3DShipHullCMUMohawk",StringComparison.Ordinal))
                        parts=RecessCabinHull(Transform(candidate.Uid).ParentUid,position,renderYaw,parts);
                    if (_firstPersonView != null && _tags.HasTag(candidate.Uid, WallTag) && door == null &&
                        model.FloorOpening == null && model.CeilingOpening == null && model.AnimatedCornerBase == null)
                        parts = WallDetail(candidate.Uid, parts, candidate.Position - origin,
                            (_elevation.Depth(mapUid) - sceneDepth) * CMU3DZProjection.StoryHeight);
                    if (match.Value.Exact && id != null)
                        parts = FitTerrain(candidate.Uid, id, parts, position, renderYaw);
                    if (_elevation.TryStair(candidate.Uid, out var stairRamp) && stairRamp.Treads.Count == 0 && Transform(candidate.Uid).GridUid is { } stairGrid)
                        renderYaw = (float) _transform.GetWorldRotation(stairGrid).Theta +
                            MathF.Atan2(-stairRamp.Direction.X, stairRamp.Direction.Y);
                    if (match.Value.Exact && model.ID is ("CMU3DMapStorageCrateMedical" or "CMU3DMapStorageCrateGeneric"
                        or "CMU3DMapStorageCrateSecureWeYa"))
                        parts = FitStorageCrate(candidate.Uid, candidate.Position, model.ID, parts);
                    if (match.Value.Exact && model.ReferenceDirection == 3 &&
                        model.ID.StartsWith("CMU3DMapBarTap", StringComparison.Ordinal))
                        parts = FitBarTap(candidate.Uid, candidate.Position, renderYaw, parts);
                    resolvedParts = parts;
                    position += paperOffset;
                    var wallHeight = _window?.Cutaway.Pressed == true &&
                        (HasComp<OccluderComponent>(candidate.Uid) || door != null || model.WallMounted) ? 0.9f : float.PositiveInfinity;
                    var solidParts = _firstPersonView != null && HasLandingSignDetails(model,parts) ? parts.Take(parts.Count-1).ToArray() : parts;
                    if (!AddModel(candidate.Uid, solidParts, position, renderYaw,
                            CMU3DSceneLayout.PresentationTint(model, candidate.Sprite.Color), wallHeight, model.ID))
                    {
                        omitted++;
                        continue;
                    }
                    if (crownAlpha < 1)
                        CMU3DShepTrees.Fade(_entityBoxes, crownAlpha);
                    var claddingOffset = model.ID.StartsWith("CMU3DShipHangar", StringComparison.Ordinal) && match.Value.Exact
                        ? HangarFloorOffset(candidate.Uid, origin, renderYaw)
                        : ReagentTankFloorOffset(candidate.Uid, model);
                    if (match.Value.Exact && model.ID == "CMU3DMapVentUnit0" && VentUnitOnGrate(candidate.Uid))
                        claddingOffset += .045f;
                    if (id == "CMURecycler" && match.Value.Exact &&
                        model.ID is "CMU3DShipRecyclerEast" or "CMU3DShipRecyclerWest" &&
                        HasReclaimerBelt(candidate.Uid))
                        claddingOffset += .176f; // Include the red end markers under the outer feet.
                    if (_railRanks.TryGetValue(candidate.Uid, out var railRank))
                        claddingOffset += railRank / 16f;
                    if (claddingOffset > 0)
                        for (var i = 0; i < _entityBoxes.Count; i++)
                            _entityBoxes[i] = _entityBoxes[i] with { Center = _entityBoxes[i].Center + new Vector3(0, 0, claddingOffset) };
                }
                else
                {
                    if (_firstPersonView != null)
                    {
                        _fallbackSprites.Add(candidate.Uid);
                        continue;
                    }
                    var height = unsupportedState ? 0.15f : HasComp<MobStateComponent>(candidate.Uid) ? 1.6f : 0.45f;
                    _entityBoxes.Add(new CMU3DSceneBox(new Vector3(position, height / 2), new Vector3(0.2f, 0.2f, height / 2),
                        candidate.Yaw, unsupportedState ? Color.FromHex("#DDAD60") : Color.FromHex("#6BA8AC"), candidate.Uid));
                }
                if (_boxes.Count + _entityBoxes.Count > ViewPartLimit)
                {
                    _mapRejectedParts += _entityBoxes.Count;
                    omitted++;
                    continue;
                }
                if (useModel && match is { Exact: true } grateMatch &&
                    CMU3DDeckGrates.Includes(grateMatch.Model.ID))
                {
                    deckGrates ??= new CMU3DDeckGrates();
                    var grateTransform = Transform(candidate.Uid);
                    deckGrates.Add(grateTransform.ParentUid, grateTransform.LocalPosition, candidate.Uid,
                        candidate.Sprite.DrawDepth, candidate.Sprite.RenderOrder, _boxes.Count, _entityBoxes.Count);
                }
                if (useModel && id == "RMCPlatformKutjevoRock" && match!.Value.Exact &&
                    match.Value.Model.ReferenceState == "kutjevo_rock")
                {
                    rockJoints ??= new CMU3DRockJoints();
                    rockJoints.Add(candidate.Uid, candidate.Sprite, Transform(candidate.Uid), _boxes.Count, _entityBoxes.Count);
                }
                if (useModel && match is { Exact: true } && _entityBoxes.Count > 0 &&
                    _entityBoxes[0].SurfaceIndex is >= 26400 and <= 26685)
                {
                    lavaJoints ??= new CMU3DLavaJoints();
                    lavaJoints.Add(candidate.Uid, candidate.Sprite, Transform(candidate.Uid), _boxes.Count, _entityBoxes.Count);
                }
                // FloorObjects sit on a visible FloorTiles lattice at the same grid pivot.
                if (useModel && id == "CMUCharonsCrucibleLavaCatwalkAlt" &&
                    match is { Exact: true, Model.ID: "CMU3DPlanetCharonLavaCatwalkAlt" } &&
                    HunterMachineAt(candidate.Uid, "RMCCatwalkHybrisaLattice", Vector2.Zero) != null)
                {
                    for (var i = 0; i < _entityBoxes.Count; i++)
                    {
                        var part = _entityBoxes[i];
                        _entityBoxes[i] = part with { Center = part.Center + new Vector3(0, 0, .028f) };
                    }
                }
                if (useModel && match is { Exact: true, Model.ID: "CMU3DPlanetFactoryBelt" })
                {
                    factoryBelts ??= new CMU3DFactoryBelts();
                    var beltTransform = Transform(candidate.Uid);
                    factoryBelts.Add(beltTransform.ParentUid, candidate.Uid, candidate.Sprite.DrawDepth,
                        candidate.Sprite.RenderOrder, beltTransform.LocalPosition, (float) beltTransform.LocalRotation.Theta,
                        _boxes.Count, _entityBoxes.Count);
                }
                if (useModel && match is { Exact: true } cemeteryMatch &&
                    cemeteryMatch.Model.ID is "CMU3DPlanetTorii" or "CMU3DPlanetRMCGraveCross"
                        or "CMU3DPlanetRMCGravestone1" or "CMU3DRMCGrassa1")
                {
                    cemetery ??= new CMU3DCemetery();
                    var cemeteryTransform = Transform(candidate.Uid);
                    cemetery.Add(cemeteryTransform.ParentUid, candidate.Uid, cemeteryTransform.LocalPosition, candidate.Sprite.Offset,
                        candidate.Sprite.DrawDepth, candidate.Sprite.RenderOrder, cemeteryMatch.Model.ID,
                        _boxes.Count, _entityBoxes.Count);
                }
                if (useModel && match is { Exact: true } contactMatch && renderYaw == 0 &&
                    candidate.Sprite.Offset == Vector2.Zero &&
                    contactMatch.Model.ID is "CMU3DDisposalUnit" or "CMU3DPlanetTrashBurritoWrapper")
                {
                    var contactTransform = Transform(candidate.Uid);
                    if (contactTransform.LocalRotation == Angle.Zero)
                    {
                        disposalContact ??= new CMU3DDisposalContact();
                        disposalContact.Add(contactTransform.ParentUid, contactTransform.LocalPosition, position,
                            contactMatch.Model.ID, _boxes.Count, _entityBoxes.Count);
                    }
                }
                if (useModel && match is { Exact: true } mineral && renderYaw == 0 &&
                    (mineral.Model.ID is CMU3DBoulderContact.Wide or CMU3DBoulderContact.Broad or CMU3DBoulderContact.Large or
                        CMU3DBoulderContact.Crate or CMU3DBoulderContact.Tree or CMU3DBoulderContact.Wall ||
                        CMU3DBoulderContact.TallGrass(mineral.Model.ID)))
                {
                    var expected = mineral.Model.ID == CMU3DBoulderContact.Tree ? new Vector2(0, .9f) : Vector2.Zero;
                    if (candidate.Sprite.Offset == expected)
                    {
                        boulderContact ??= new CMU3DBoulderContact();
                        boulderContact.Add(Transform(candidate.Uid).ParentUid, candidate.Uid, candidate.Position - origin,
                            candidate.Sprite.DrawDepth, candidate.Sprite.RenderOrder, mineral.Model.ID, _boxes.Count, _entityBoxes.Count);
                    }
                }
                _boxes.AddRange(_entityBoxes);
                if (useModel && _entityBoxes.Count > 0 && match is { Exact: true } bayMatch &&
                    CMU3DJoeBays.IsFixed(id, bayMatch.Model.ID) && candidate.Sprite.Offset == new Vector2(0, .25f))
                {
                    joeBays ??= new CMU3DJoeBays();
                    var bayTransform = Transform(candidate.Uid);
                    joeBays.Add(candidate.Uid, bayTransform.ParentUid, bayTransform.LocalPosition, renderYaw, bayMatch.Model.ID);
                }
                if (_firstPersonView != null && useModel && _entityBoxes.Count > 0 &&
                    match is { Exact: true, Model.ID: "CMU3DShipTreadmillEast" })
                    CollectTreadmillParts(candidate.Uid, treadmillParts ??= []);
                if (useModel && match is { Exact: true } temple && renderYaw == 0 &&
                    CMU3DTempleLedges.Applies(temple.Model.ID))
                {
                    var templeTransform = Transform(candidate.Uid);
                    templeLedges ??= new CMU3DTempleLedges();
                    templeLedges.Add(templeTransform.ParentUid, templeTransform.LocalPosition, temple.Model.ID,
                        _boxes.Count - _entityBoxes.Count, _entityBoxes.Count);
                }
                if (!hasCharonGrass && useModel && _entityBoxes.Count == 4 &&
                    _entityBoxes[0].SurfaceIndex is >= 26040 and <= 26199)
                    hasCharonGrass = true;
                if (useModel && id == CMU3DShepTrees.Prototype)
                    (treeRoots ??= new())[candidate.Uid] = position;
                if (useModel && match is { Exact: true } vineMatch)
                    vineWalls.Add(candidate.Uid, vineMatch.Model, position);
                if (useModel && match is { Exact: true } fittedScenery)
                {
                    planterContacts.Add(candidate.Uid, fittedScenery.Model.ID, position, renderYaw);
                    if (fittedScenery.Model.ID is "CMU3DPlanetRMCPlanterBox" or "CMU3DFlowersy1" or "CMU3DPlanetRMCFlowersy2")
                        planterContacts.TrackFlowerBed(candidate.Uid, Transform(candidate.Uid).ParentUid,
                            fittedScenery.Model.ID, position, renderYaw);
                    if (id != null && renderYaw == 0 && candidate.Sprite.NoRotation &&
                        (id.StartsWith("CMPottedPlant", StringComparison.Ordinal) ||
                         id.StartsWith("PottedPlant", StringComparison.Ordinal)) &&
                        candidate.Sprite.Offset == new Vector2(0, .3f) && candidate.Sprite.Scale == Vector2.One)
                    {
                        (potStack ??= new()).Add(Transform(candidate.Uid).ParentUid, candidate.Uid,
                            position, id, candidate.Sprite.DrawDepth, candidate.Sprite.RenderOrder);
                    }
                    if (fittedScenery.Model.ID is "CMU3DPottedPlant21" or "CMU3DBlueSignalCRTTVWest" &&
                        Math.Abs(MathF.Cos(renderYaw) - 1) < .00001f)
                    {
                        var plant = fittedScenery.Model.ID == "CMU3DPottedPlant21";
                        if (candidate.Sprite.Offset == (plant ? new Vector2(0, .3f) : Vector2.Zero))
                            planterContacts.AddDisplay(Transform(candidate.Uid).ParentUid, candidate.Uid,
                                candidate.Position - origin, candidate.Sprite.DrawDepth, plant);
                    }
                    if (fittedScenery.Model.ID is "CMU3DMapTillEast" or "CMU3DWindoor" or "CMU3DPrisonTable")
                        (registerContacts ??= new()).Add(candidate.Uid, fittedScenery.Model.ID, position, renderYaw);
                }
                if (NearSource(candidate.Uid, candidate.Position, origin)) _nextNearSources.Add(candidate.Uid);
                if (useModel && _slabPlans.ContainsKey(candidate.Uid))
                    _slabAdmitted.Add(candidate.Uid);
                if (useModel)
                {
                    var model = match!.Value.Model;
                    var headwear = match!.Value.Exact && (model.ID.StartsWith("CMU3DMapHeadwear", StringComparison.Ordinal) ||
                        model.ID.StartsWith("CMU3DMapTravelKit", StringComparison.Ordinal) ||
                        model.ID is "CMU3DMapUSMCDeskFlag" or "CMU3DRMCSpaceCash100");
                    _hasHeadwear |= headwear || model.ID is "CMU3DSoroPrisonTable" or "CMU3DReduxRMCPowerCellHigh" or "CMU3DHandCMWelderCloud";
                    _hasFullPlanks |= id == "RMCPlankWood50";
                    _hatSites[candidate.Uid] = new(position, candidate.Sprite, model.ID, headwear, match.Value.Exact);
                    if (match!.Value.Exact && resolvedParts != null)
                        RecordRiserLayer(candidate.Uid, id, model, resolvedParts);
                    if (_firstPersonView != null && model.SourcePinnedFacing && stateParts != null &&
                        ReferenceEquals(stateParts, resolvedParts) && model.SpriteStates.Count == 1 &&
                        model.SpriteStates.Values.First().Frames.Count > 1)
                        _pendingSurfaceFrames[candidate.Uid] = (model, stateParts);
                    if (model.ID == "CMU3DMapSiliconPrint" || model.SpriteStates.Count > 0 || model.DoorSpriteStates.Count > 0 || model.AirlockLayers.Count > 0 || xenoAnimated || model.AnimatedCornerBase != null || model.ChargerAppearance != null ||
                        model.GrilleLayers.Count != 0 || model.FoldingBarricadeLayers.Count != 0 ||
                        model.FoamAppearance != null || model.SolutionAppearance != null || CMU3DHydroTray.IsTray(model.ID))
                        _animatedSprites.Add(candidate.Uid);
                    if (model.EmptyUtilityMount || model.EmptyHullMount || id == "Mannequin")
                        _pendingEmptyMounts.Add(candidate.Uid);
                    if (hasLoaderWreck && match.Value.Exact && resolvedParts != null)
                        CollectLoaderWreck(candidate.Uid, model.ID, position, renderYaw, resolvedParts);
                    if (resolvedParts != null)
                        CollectCrateContact(candidate.Uid, candidate.Sprite, model, position, renderYaw, resolvedParts, match.Value.Exact);
                    if (model.Placement == "surface")
                        _surfaceProps.Add((candidate.Uid, model, position, renderYaw, match.Value.Exact,
                            model.ID is ("CMU3DRMCDrinkGlass" or "CMU3DMapPaperCup") && sourceTranslation!=Vector2.Zero ? stateParts : null));
                    if (match.Value.Exact)
                    {
                        _floorRugs.Collect(model, position);
                        CMU3DScenePlacement.CollectSurfaces(model, candidate.Uid, position, renderYaw, _surfaces, resolvedParts);
                        CollectSheetContact(candidate.Uid, candidate.Sprite, model, position, renderYaw, resolvedParts ?? model.Parts,
                            hasTabletopProp, hasDeskEquipment, hasMachineFrame, hasPlantBag, hasLightReplacer, radioCounts.Count > 0,
                            hasStasisBag, hasLooseRods, hasRawFood, hasRamen, hasCorporateCap, hasSequoia, hasDesertHat, hasMarineMask,
                            hasSupplyCase, hasSpecialistKit, hasHandScanner, hasPantryPackage, hasBakingFood, hasStockCarton, hasMealTray, hasCandle, hasMedicalBag, hasWorkwear, hasVehicleProp, hasGamingDice, hasLighter, hasPocketPacks, hasCurtains, hasNeon);
                        CollectCryoWindow(candidate.Uid, model.ID, position, renderYaw, mapUid);
                        CollectShuttleFrame(candidate.Uid, model.ID, position, renderYaw, mapUid);
                        if (hasHides && model.ID == RunedCrown ||
                            hasKevlonRoll && model.ID == "CMU3DShivaFabStructuralWall" ||
                            hasBlackVest && model.ID == "CMU3DHybrisaRibbedWall")
                            CollectWallCrown(candidate.Uid, model.ID, position, renderYaw, resolvedParts ?? model.Parts);
                        CollectStatueContact(candidate.Uid, model, candidate.Position, position, renderYaw, resolvedParts);
                        if (hasDisplayTargets)
                            CollectDisplayContact(candidate.Uid,id,candidate.Sprite,model,position,renderYaw,resolvedParts ?? model.Parts,mapUid);
                        if (hasCabinSeats)
                            CollectCabinDeck(candidate.Uid,model,position,renderYaw,resolvedParts ?? model.Parts);
                        if (hasRoofFittings && id != null)
                            CollectRoofFootprints(candidate.Uid,id,model,position,renderYaw,resolvedParts ?? model.Parts,mapUid);
                        CollectVaseHost(candidate.Uid, model, position, renderYaw, resolvedParts);
                        if (model.ID is "CMU3DBed" or "CMU3DStool" or "CMU3DInheritedStructureCMCatwalkShivaCloud")
                            _groundRemainsHosts.Add((candidate.Uid, position, renderYaw, model.Parts));
                        CollectFountainShadow(candidate.Uid, model, resolvedParts);
                        if (resolvedParts != null)
                            CollectLandingSignDetails(candidate.Uid,model,resolvedParts,position-(candidate.Position-origin),renderYaw);
                        if (id == "AU14ShopkeeperVendor")
                            _shopCounters.Add(new(candidate.Uid,position,renderYaw,resolvedParts ?? model.Parts));
                        else if (id == "AU14CashVendorSnackMachine" && model.ID == "CMU3DMapCashSnackVendor")
                            _cashSnackVendors.Add(new(candidate.Uid,position,renderYaw,resolvedParts ?? model.Parts));
                        else if (id == "RMCWallHybrisaReinforced")
                            _shopSideWalls.Add(new(candidate.Uid,position,renderYaw,resolvedParts ?? model.Parts));
                        if (id != null)
                            CollectSlabCladding(candidate.Uid, id, position);
                    }
                }
                entities++;
                if (unsupportedState) states++;
                if (!useModel) fallback++;
                else if (match!.Value.Exact) exact++;
                else inherited++;
            }
            if (TerminatingOrDeleted(mapUid)) continue;
            boulderContact?.Fit(_boxes);
            rockJoints?.Fit(_boxes);
            // Placement and slab clipping can replace an admitted model with a sprite.
            // Keep its reservation in the demand estimate: counting it only when rejected
            // makes this floor reclaim and release the same slots on alternate samples.
            var reservedParts = _boxes.Count;
            _surfaceMountFallbacks.Clear();
            foreach (var prop in _surfaceProps)
            {
                if (prop.Model.BackWallMountTargets.Length == 0)
                {
                    var height = CMU3DScenePlacement.OffsetWithSupport(prop.Model, prop.Uid, prop.Position, _surfaces,
                        out var support, prop.Yaw, glassParts: prop.GlassParts);
                    if (prop.Exact && support is { } table &&
                        prop.Model.ID is "CMU3DMapShipGrinderLarge" or "CMU3DMapShipGlassDropper")
                        _counterSupports[prop.Uid] = table;
                    if (height == 0 && (prop.Model.ID.StartsWith("CMU3DHunterShuttleCargoDisplay", StringComparison.Ordinal) ||
                        prop.Model.ID is "CMU3DHunterShuttleFlightConsole" or "CMU3DHunterShuttleLockdown" ||
                        prop.Model.ReferencePrototype == "CMUYautjaHunterShuttleHealthMonitor") &&
                        HasHunterDeck(prop.Uid, "CMUYautjaStructureHunterFloorsHunterTile2West",
                            tileCenter: prop.Model.ID == "CMU3DHunterShuttleLockdown"))
                        height = .012f;
                    if (prop.Model.ID.StartsWith("CMU3DMapKevlonRoll", StringComparison.Ordinal) ||
                        prop.Model.ID == "CMU3DMapRMCHazardVestBlack")
                        height = Math.Max(height, WallCrownHeight(prop.Uid, prop.Model, prop.Position, prop.Yaw));
                    if (prop.Model.ID is "CMU3DMapHideCat" or "CMU3DMapHideAlien" &&
                        _wallCrowns.TryGetValue((Transform(prop.Uid).ParentUid, RunedCrown), out var crowns))
                        height = Math.Max(height, CMU3DScenePlacement.Offset(prop.Model, prop.Uid, prop.Position, crowns, prop.Yaw));
                    var shift = prop.Exact && height==0 && prop.Model.ID is ("CMU3DHandRMCBucketCloud" or "CMU3DJanitorialMop" or "CMU3DUtilityCMWetSignCloud")
                        ? CashVendorFloorClearance(prop.Uid,prop.Model,prop.Position,prop.Yaw) : Vector2.Zero;
                    height = _floorRugs.Contact(prop.Model, prop.Position + shift, prop.Yaw, height);
                    _surfaceOffsets[prop.Uid] = new Vector3(shift,height);
                    continue;
                }
                CollectRearWalls(prop.Uid, prop.Model);
                if (CMU3DScenePlacement.TryRearWallOffset(prop.Model, prop.Uid, prop.Position, prop.Yaw,
                        _surfaces, _surfaceRearWalls, out var mounted))
                {
                    _surfaceOffsets[prop.Uid] = mounted;
                    continue;
                }
                _surfaceMountFallbacks.Add(prop.Uid);
                _fallbackSprites.Add(prop.Uid);
                _animatedSprites.Remove(prop.Uid);
                if (prop.Exact) exact--;
                else inherited--;
                fallback++;
                states++;
            }
            deckGrates?.Fit(_boxes);
            PlaceRiserLayers(_surfaceOffsets);
            PlaceCrateItems(_surfaceOffsets);
            factoryBelts?.Fit(_boxes);
            cemetery?.Fit(_boxes);
            disposalContact?.Fit(_boxes);
            templeLedges?.Fit(_boxes);
            PlaceSheetPiles(_surfaceOffsets);
            if (_fieldTents.Count != 0)
                ClearTentLadders(_surfaceOffsets);
            if (_visiblePileup)
                ClearPileupScrap(_surfaceOffsets);
            if (hasCargoPad)
                SupportFreight(_surfaceOffsets);
            if (hasBlueLoader)
                FitBlueLoaders(_surfaceOffsets);
            if (hasLoaderWreck)
                FitLoaderWrecks(_surfaceOffsets);
            PlaceCutFlowers();
            PlaceGroundRemains();
            PlaceFlowerVases();
            PlaceStatues();
            PlaceShopCounters();
            PlaceRoofFittings();
            PlaceDisplayTargets(_surfaceOffsets);
            PlaceCabinFeet(_surfaceOffsets);
            SeatSteelLockers();
            FitCryoWindows();
            FitShuttleFrames();
            if (_fieldTents.Count != 0)
                FitTentSites(_surfaceOffsets);
            for (var i = _boxes.Count - 1; i >= 0; i--)
            {
                if (_boxes[i].Source is not { } source)
                    continue;
                if (_surfaceMountFallbacks.Contains(source) || cemetery?.CoveredBlade(i) == true)
                    _boxes.RemoveAt(i);
                else if (_surfaceOffsets.TryGetValue(source, out var offset))
                {
                    var seated = _boxes[i] with { Center = _boxes[i].Center + offset };
                    // CMU14 - a bouquet may step around another flower while its sprite
                    // still samples light at the original painted coordinates.
                    if ((offset.X != 0 || offset.Y != 0) && seated.Yaw == 0 && seated.SpriteLightOffset != null &&
                        MetaData(source).EntityPrototype?.ID is "RMCFlowerVase" or "RMCFlowerVaseBlue")
                    {
                        seated = seated with
                        {
                            SpriteLightShiftX = -offset.X,
                            SpriteLightOffset = seated.SpriteLightOffset - offset.Y
                        };
                    }
                    _boxes[i] = seated;
                    if (_seatedStoneShadows.TryGetValue(source,out var shadow) && _boxes[i].SurfaceIndex==shadow.Original)
                        _boxes[i] = _boxes[i] with { SurfaceIndex=shadow.Seated };
                }
            }
            SettleShardStrips();
            SettleClothCovers();
            SettleHeadwear();
            if (_hasFullPlanks)
                SeatFullPlanks();
            if (_boneDisplays.Count > 0)
                SettleFragments();
            ShareMohawkVentGrilles();
            joeBays?.Fit(_boxes);
            ApplySlabOpenings(ref exact, ref fallback);
            _elevationOffsets.Clear();
            for (var i = 0; i < _boxes.Count; i++)
            {
                if (_boxes[i].Source is { } source)
                {
                    if (!_elevationOffsets.TryGetValue(source, out var height))
                        _elevationOffsets[source] = height = _zStairEntities.Contains(source) ? 0 : _elevation.PhysicalHeight(source, _elevation.Depth(mapUid), true);
                    _boxes[i] = _boxes[i] with
                    {
                        Center = _boxes[i].Center + new Vector3(0, 0, height),
                    };
                }
            }
            planterContacts.Fit(_boxes, ViewPartLimit);
            potStack?.Fit(_boxes);
            registerContacts?.Fit(_boxes);
            vineWalls.Fit(_boxes, ViewPartLimit, View?.SurfaceLibrary);
            lavaJoints?.Fit(_boxes);
            if (hasCharonGrass)
                CMU3DCharonGrass.Fit(_boxes);
            if (treeRoots != null)
                CMU3DShepTrees.FitRows(_boxes, treeRoots);
            ShareSupplyBank();
            // The rear can sort before the console. Filter only after the console passed the part limit.
            if (treadmillParts != null)
                _fallbackSprites.RemoveAll(treadmillParts.Contains);
            _spriteEntities.AddRange(_fallbackSprites);
            _mapDemand[mapUid] = Math.Max(reservedParts, _boxes.Count) + _mapRejectedParts;
            constrained |= _mapRejectedParts > 0 && _mapDemand[mapUid] > _mapPartLimit;
            var mapHeight = (_elevation.Depth(mapUid) - sceneDepth) * CMU3DZProjection.StoryHeight;
            foreach (var box in _boxes)
                combined.Add(box with { Center = box.Center + new Vector3(0, 0, mapHeight) });
            if (ShouldYieldRefresh()) yield return true;
        }
        // CMU14 - on overflow restore weighted shares before publication. Revisit
        // stale shares only when fresh demand actually changes the allocation.
        if (linked && constrained && (probe || !budgets.SequenceEqual(CMU3DSceneBudget.Allocate(
                ScenePartLimit, maps.Select(uid => _mapDemand.GetValueOrDefault(uid, ScenePartLimit)).ToArray()))))
        {
            foreach (var step in GatherScenePass(false))
                yield return step;
            yield break;
        }

        foreach (var step in view.StageScene(combined, ShouldYieldRefresh))
            yield return step;
        // Publish one coherent snapshot. The camera keeps using the previous origin
        // and depth while the next stack is assembled, so walking never shifts models.
        _untilRefresh = RefreshPeriod;
        _actor = actor;
        _actorMap = actorXform.MapID;
        _sceneOrigin = origin;
        view.SceneDepth = sceneDepth;
        view.SceneMaps.Clear();
        foreach (var mapUid in maps)
            if (!TerminatingOrDeleted(mapUid)) view.SceneMaps.Add(_transform.GetMapId(mapUid));
        _activeAnimatedSprites.Clear();
        _activeAnimatedSprites.AddRange(_animatedSprites);
        BindSurfaceFrames(view);
        _publishedEmptyMounts.Clear();
        _publishedEmptyMounts.UnionWith(_pendingEmptyMounts);
        _boxes.Clear();
        _boxes.AddRange(combined);
        PruneGeometryCache();
        view.SetBillboards(_spriteEntities, _glowRanks, _boardCovers);
        view.SetSourcePlanes(_fountainShadows,_landingSignDetails);
        _publishedSources.Clear();
        foreach (var box in _boxes)
            if (box.Source is { } source) _publishedSources.Add(source);
        _nearSources.Clear();
        foreach (var source in _nextNearSources)
            if (_publishedSources.Contains(source)) _nearSources.Add(source);
        _detailedWalls.Clear();
        foreach (var source in _nextDetailedWalls)
            if (_publishedSources.Contains(source)) _detailedWalls.Add(source);
        _window?.Statistics.SetMessage(Loc.GetString("cmu-3d-live-statistics", ("exact", exact), ("inherited", inherited),
            ("fallback", fallback), ("states", states), ("floors", floorCount), ("boxes", view.RenderedBoxes),
            ("omitted", omitted), ("dropped", view.OmittedBoxes)));
        if (_selected is { } selected && (TerminatingOrDeleted(selected) || !view.ContainsEntity(selected)))
            SelectEntity(null);
        else if (_selected is { } current)
            SelectEntity(current);
    }

    private IEnumerable<bool> AddFloors(Vector2 origin, Box2 bounds, MapId mapId)
    {
        _grids.Clear();
        _map.FindGridsIntersecting(mapId, bounds, ref _grids);
        _floorsAdded = 0;
        var examined = 0;
        var addCeiling = _firstPersonView != null && !_zLevels.TryMapUp(_map.GetMap(mapId), out _);
        foreach (var grid in _grids)
        {
            if (TerminatingOrDeleted(grid.Owner)) continue;
            var yaw = (float) _transform.GetWorldRotation(grid.Owner).Theta;
            var elevation = grid.Comp.TileSize == 1 ? _elevation.Field(grid.Owner) : null;
            TryComp(grid.Owner, out RoofComponent? roof);
            var implicitRoof = HasComp<ImplicitRoofComponent>(grid.Owner);
            if (addCeiling && roof != null)
                _roofs.GetEntityRoofTiles(grid, _transform.GetInvWorldMatrix(grid.Owner).TransformBox(bounds), _roofTiles);
            var tiles = _map.GetTilesIntersecting(grid.Owner, grid.Comp, bounds, ignoreEmpty: false);
            while (tiles.MoveNext(out var tile))
            {
                if (++examined % 64 == 0 && ShouldYieldRefresh()) yield return true;
                if (TerminatingOrDeleted(grid.Owner)) break;
                if (elevation?.StairOpenings.Contains(tile.GridIndices) == true)
                    continue;
                var position = _map.GridTileToWorldPos(grid.Owner, grid.Comp, tile.GridIndices) - origin;
                var groundHeight = elevation?.Floor(tile.GridIndices) ?? 0;
                if (MathF.Abs(position.X) > SampleRadius + 0.5f || MathF.Abs(position.Y) > SampleRadius + 0.5f)
                    continue;
                // Roof masks include multi-Z coverage, explicit roofs and RMC area ceilings.
                // Roof.Color is a shadow tint, not a physical ceiling material.
                var ceiling = addCeiling && (roof != null &&
                    _roofs.GetColor((grid.Owner, grid.Comp, roof), tile.GridIndices, _roofTiles.Contains(tile.GridIndices)) != null ||
                    implicitRoof && !tile.Tile.IsEmpty);
                // CMU14 - count actual geometry even when another deck used all
                // remaining slots. Empty cells may still carry a border or roof.
                var definition = _tiles[tile.Tile.TypeId];
                var edges = FloorEdges(grid.Comp, tile.GridIndices, definition);
                var floor = edges != null || !(tile.Tile.IsEmpty || definition is ContentTileDefinition { Sprite: null });
                var incline = floor ? elevation?.Ramp((Vector2) tile.GridIndices + new Vector2(.5f)) : null;
                var cost = (ceiling ? 1 : 0) + (floor ? 1 : 0) + (incline is { SourcePrototype: "" } ? 1 : 0) +
                           (incline?.LandingStrips.Count ?? 0);
                if (cost > ViewPartLimit - _boxes.Count)
                {
                    _mapRejectedParts += cost;
                    continue;
                }
                if (ceiling)
                    AddSlab(new CMU3DSceneBox(new Vector3(position, groundHeight + 2.85f),
                        new Vector3(grid.Comp.TileSize / 2f, grid.Comp.TileSize / 2f, .1f), yaw, Color.FromHex("#747D80")),
                        grid.Owner, tile.GridIndices, true);
                if (!floor)
                    continue;
                var color = Color.FromHex("#59696B");
                var extra = edges != null && tile.Tile.IsEmpty
                    ? ExtraBorderPasses(grid.Comp, tile.GridIndices) : (byte) 0;
                if (_tileColors.TryGetValue(definition.ID, out var colors) && colors.Length > 0)
                    color = colors[Math.Min(tile.Tile.Variant, colors.Length - 1)];
                var floorFrame = definition is ContentTileDefinition { Sprite: { } sprite }
                    ? View?.SurfaceLibrary.FloorFrame(sprite, tile.Tile.Variant) ?? (ushort) 0
                    : View?.SurfaceLibrary.EmptyFloor ?? (ushort) 0;
                var tileFlags = definition.AllowRotationMirror ? (byte) tile.Tile.RotationMirroring : (byte) 0;
                var bottom = groundHeight - .07f;
                if (elevation != null)
                {
                    foreach (var delta in FloorNeighbours)
                        bottom = MathF.Min(bottom, elevation.Floor(tile.GridIndices + delta) - .07f);
                }
                AddSlab(new CMU3DSceneBox(new Vector3(position, (groundHeight + bottom) / 2),
                    new Vector3(grid.Comp.TileSize / 2f, grid.Comp.TileSize / 2f, (groundHeight - bottom) / 2), yaw, color,
                    SurfaceIndex: floorFrame, SurfaceAxis: CMU3DSurfaceAxis.Floor)
                    { TileRotationMirroring = tileFlags, FloorEdges = edges, ExtraEdgePasses = extra },
                    grid.Owner, tile.GridIndices, false);
                if (incline is { LandingStrips.Count: > 0 } source)
                {
                    foreach (var strip in source.LandingStrips)
                    {
                        var offset = strip.Center - new Vector2(.5f);
                        var center = position + Vector2.Transform(offset, Matrix3x2.CreateRotation(yaw));
                        // As for clipped shaft surrounds, keep the floor material color on partial slabs.
                        _boxes.Add(new CMU3DSceneBox(new Vector3(center, (source.Top + groundHeight) / 2),
                            new Vector3(strip.Width / 2, strip.Height / 2, (source.Top - groundHeight) / 2), yaw, color));
                    }
                }
                if (incline is { SourcePrototype: "" } ramp)
                {
                    // Threshold ramps use the same ascent as actor/camera height sampling.
                    _boxes.Add(new CMU3DSceneBox(new Vector3(position, (ramp.Bottom + ramp.Top) / 2),
                        new Vector3(.5f, .5f, (ramp.Top - ramp.Bottom) / 2),
                        yaw + MathF.Atan2(-ramp.Direction.X, ramp.Direction.Y), color, Shape: CMU3DPartShape.WedgeY,
                        SurfaceIndex: floorFrame, SurfaceAxis: CMU3DSurfaceAxis.Floor)
                        { TileRotationMirroring = CMU3DSceneSurfaces.RampFloorRotation(tileFlags, ramp.Direction),
                          FloorEdges = edges, ExtraEdgePasses = extra, EdgeRotation = CMU3DSceneSurfaces.RampFloorRotation(0, ramp.Direction) });
                }
                _floorsAdded++;
            }
        }
    }

    // Clyde visits the one-tile border of every available chunk. An empty
    // tile inside a real chunk belongs only to that chunk, even at its corner.
    private byte ExtraBorderPasses(MapGridComponent grid, Vector2i cell)
    {
        if (grid.HasChunk(_map.GridTileToChunkIndices(grid, cell)))
            return 0;
        var lo = _map.GridTileToChunkIndices(grid, cell - new Vector2i(1, 1));
        var hi = _map.GridTileToChunkIndices(grid, cell + new Vector2i(1, 1));
        var owners = 0;
        for (var x = lo.X; x <= hi.X; x++)
        for (var y = lo.Y; y <= hi.Y; y++)
            if (grid.HasChunk(new Vector2i(x, y)))
                owners++;
        return (byte) Math.Clamp(owners - 1, 0, 2);
    }

    private ushort[]? FloorEdges(MapGridComponent grid, Vector2i cell, ITileDefinition target)
    {
        if (View == null)
            return null;
        var count = 0;
        for (var x = -1; x <= 1; x++)
        for (var y = -1; y <= 1; y++)
        {
            var offset = new Vector2i(x, y);
            if (offset == Vector2i.Zero || !_map.TryGetTile(grid, cell + offset, out var neighbor))
                continue;
            var source = _tiles[neighbor.TypeId];
            if (source.EdgeSpritePriority <= target.EdgeSpritePriority || source.EdgeSprites.Count == 0)
                continue;
            var direction = offset.AsDirection().GetOpposite();
            if (!source.EdgeSprites.TryGetValue(direction, out var path))
                continue;
            var index = View.SurfaceLibrary.EdgeFrame(path, direction);
            if (index != 0)
                _floorEdgeScratch[count++] = index;
        }
        return count == 0 ? null : _floorEdgeScratch.AsSpan(0, count).ToArray();
    }

    internal bool TryResolvedWallMount(CMU3DSceneCatalog catalog, EntityUid uid, CMU3DModelPrototype model, ref float yaw,
        out bool inside, out Vector2 offset)
    {
        if (!TryWallMount(uid,model,ref yaw,out inside,out offset,catalog:catalog))
            return false;
        if (model.BackWallMountTargets.Length>0 && (!inside || model.FitInsideWall))
            offset+=BackWallMountOffset(uid,model,yaw,offset,inside,catalog);
        return true;
    }

    internal Vector2 BackWallMountOffset(EntityUid uid, CMU3DModelPrototype model, float yaw, Vector2 wallOffset = default,
        bool roomSide = false, CMU3DSceneCatalog? catalog=null)
    {
        var signalControl = model.ID.StartsWith("CMU3DMapSignalControl", StringComparison.Ordinal);
        var sign = !roomSide && (FlushStationSign(model) ||
                                 model.ID is ("CMU3DMapCourtHoopEast" or "CMU3DMapCourtHoopWest") ||
                                 model.ID.StartsWith("CMU3DMapSignalControl", StringComparison.Ordinal) ||
                                 model.ID.StartsWith("CMU3DMapHybrisaDisplay", StringComparison.Ordinal));
        var cabinet = IsFireAxeCabinet(model);
        var plaque = (model.ID is "CMU3DMapNoSmoking" or "CMU3DMapDartBoard" or "CMU3DMapCorkBoard");
        CollectRearWalls(uid, model, wallOffset, sameTile:sign || model.FaceAwayFromWall,catalog:catalog);
        var result = Vector2.Zero;
        var best = float.NegativeInfinity;
        foreach (var wall in _surfaceRearWalls)
        {
            if ((cabinet || plaque) && wall.Delta.LengthSquared() > .25f*.25f)
                continue;
            if (CMU3DSceneLayout.TryBackWallMountOffset(model.Parts, yaw, wall.Parts, wall.Yaw, wall.Delta, out var offset, roomSide, flushSign:sign || cabinet || plaque || signalControl ||
                    model.ID.StartsWith("CMU3DMapTubeHousing", StringComparison.Ordinal) ||
                    model.ID is ("CMU3DMapWashbasinWall" or "CMU3DMapWashbasinStem")) &&
                (signalControl || offset.LengthSquared() > result.LengthSquared()))
            {
                if (signalControl)
                {
                    var distance = (offset.X * MathF.Sin(yaw) - offset.Y * MathF.Cos(yaw)) * (roomSide ? -1 : 1);
                    if (distance <= best)
                        continue;
                    best = distance;
                }
                result = offset;
            }
        }
        return result;
    }

    private bool HasReclaimerBelt(EntityUid uid)
    {
        var recycler = Transform(uid);
        foreach (var peer in _ordered)
        {
            if (peer.Meta.EntityPrototype?.ID != "ConveyorBelt" || TerminatingOrDeleted(peer.Uid) ||
                !peer.Sprite.Visible || !peer.Sprite.AllLayers.Any(layer => layer.Visible &&
                    layer.RsiState.Name is "conveyor_stopped" or "conveyor_started" or "conveyor_started_r"))
                continue;
            var belt = Transform(peer.Uid);
            if (belt.Coordinates == recycler.Coordinates && Math.Abs(Math.Cos(_transform.GetWorldRotation(peer.Uid).Theta)) < .00001)
                return true;
        }
        return false;
    }

    private void CollectRearWalls(EntityUid uid, CMU3DModelPrototype model, Vector2 wallOffset = default,
        bool sameTile = false, CMU3DSceneCatalog? catalog=null)
    {
        _surfaceRearWalls.Clear();
        if (!TryComp(uid, out TransformComponent? xform) || !TryComp(xform.GridUid, out MapGridComponent? grid))
            return;
        var gridUid = xform.GridUid.Value;
        var tile = _map.TileIndicesFor(gridUid, grid, xform.Coordinates);
        var position = _transform.GetWorldPosition(xform) + model.GroundOffset + wallOffset;
        for (var x = -1; x <= 1; x++)
        for (var y = -1; y <= 1; y++)
        foreach (var other in _map.GetAnchoredEntities(gridUid, grid, tile + new Vector2i(x, y)))
        {
            if ((sameTile && (x!=0 || y!=0)) || other == uid || !TryComp(other, out MetaDataComponent? meta) || meta.EntityPrototype is not { } prototype ||
                Array.IndexOf(model.BackWallMountTargets, prototype.ID) < 0 ||
                (catalog ?? _catalog)?.Resolve(prototype.ID) is not { Exact: true } match || !TryComp(other, out SpriteComponent? sprite))
                continue;
            var wall = match.Model;
            if ((model.ID=="CMU3DMapFirstAidWallCase" || IsFireAxeCabinet(model) || model.FaceAwayFromWall) && !sprite.Visible)
                continue;
            if (wall.ConnectToNeighbours || wall.WallMounted ||
                wall.WindowMountTargets.Length > 0 || wall.BackWallMountTargets.Length > 0 || wall.FaceAwayFromWall)
                continue;
            var wallYaw = CMU3DSceneLayout.RenderYaw(wall, (float) _transform.GetWorldRotation(other).Theta,
                sprite.NoRotation, sprite.SnapCardinals) + (float) sprite.Rotation.Theta;
            // Corner selection changes artwork only; the support solids keep their authored bounds.
            if (wall.CornerSurfaces.Length == 32 && TryConnections(other, out _, out var gridYaw, alignToWalls: false, corners: true))
                wallYaw = gridYaw;
            var delta = _transform.GetWorldPosition(other) + wall.GroundOffset - position;
            _surfaceRearWalls.Add(new CMU3DSceneRearWall(wall.Parts, wallYaw, delta));
        }
    }

    private bool TryDoorParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!TryComp(uid, out DoorComponent? door) || sprite.Scale != Vector2.One ||
            sprite.Offset != Vector2.Zero || sprite.Color != model.BakedSpriteTint ||
            !_sprites.LayerMapTryGet((uid, sprite), DoorVisualLayers.Base, out var index, false) ||
            !_sprites.TryGetLayer((uid, sprite), index, out var basis, false))
            return false;
        foreach (var layer in sprite.AllLayers)
        {
            if (layer != basis && layer.Visible && layer.Color.A > 0 && (layer.RsiState.IsValid || layer.Texture != null))
                return false;
        }
        return CMU3DDoorAppearance.TryParts(model, door.State, Snapshot(basis), false, out parts, out key);
    }

    private bool StockTubeOffset(EntityUid uid, Vector2 offset)
    {
        if (offset == Vector2.UnitY)
            return true;
        if (!HasComp<Content.Shared._RMC14.Light.RMCLightOffsetComponent>(uid))
            return false;

        // RMCLightOffsetSystem moves the padded sprite onto the wall face in 2D.
        return Transform(uid).LocalRotation.GetDir() switch
        {
            Direction.South => offset == new Vector2(.45f, -.32f),
            Direction.East => offset == new Vector2(.7f, -1.45f),
            Direction.North => offset == new Vector2(-.5f, -1.5f),
            Direction.West => offset == new Vector2(-.7f, -.4f),
            _ => false,
        };
    }

    internal bool TryPoweredLightParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        // The existing visualizer owns both state changes and randomized blink timing.
        // RMCLightOffset's padded screen offset is intentionally not a ground translation.
        if (model.ID.StartsWith("CMU3DMapTubeHousing", StringComparison.Ordinal) &&
            (!StockTubeOffset(uid, sprite.Offset) || sprite.Rotation != Angle.Zero || sprite.NoRotation ||
             sprite.SnapCardinals || sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count > 0))
            return false;
        if (!HasComp<Content.Client.Light.Visualizers.PoweredLightVisualsComponent>(uid) ||
            sprite.Scale != Vector2.One || sprite.Color != model.BakedSpriteTint ||
            !_sprites.LayerMapTryGet((uid, sprite), Content.Shared.Light.PoweredLightLayers.Base, out var index, false) ||
            !_sprites.TryGetLayer((uid, sprite), index, out var basis, false))
            return false;
        foreach (var layer in sprite.AllLayers)
        {
            if (layer != basis && layer.Visible && layer.Color.A > 0 && (layer.RsiState.IsValid || layer.Texture != null))
                return false;
        }
        return CMU3DLightAppearance.TryParts(model, Snapshot(basis), false, out parts, out key);
    }

    private bool TryBarricadeParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!HasComp<BarricadeComponent>(uid) || sprite.Scale != Vector2.One || sprite.Offset != Vector2.Zero ||
            sprite.Rotation != Angle.Zero || sprite.Color != Color.White ||
            !_sprites.LayerMapTryGet((uid, sprite), RMCDamageOverlayVisuals.DamageOverlay, out var bodyIndex, false) ||
            !_sprites.LayerMapTryGet((uid, sprite), RMCDamageOverlayVisuals.AdditionalDamageOverlay, out var reinforcementIndex, false) ||
            bodyIndex >= reinforcementIndex ||
            !_sprites.TryGetLayer((uid, sprite), bodyIndex, out var body, false) ||
            !_sprites.TryGetLayer((uid, sprite), reinforcementIndex, out var reinforcement, false))
            return false;
        SpriteComponent.Layer? wire = null;
        if (_sprites.LayerMapTryGet((uid, sprite), "barbWired", out var wireIndex, false))
        {
            if (!_sprites.TryGetLayer((uid, sprite), wireIndex, out wire, false) ||
                wire.Visible && wireIndex <= reinforcementIndex)
                return false;
        }
        SpriteComponent.Layer? acid = null;
        var acidIndex = -1;
        if (_sprites.LayerMapTryGet((uid, sprite), "acided", out acidIndex, false) &&
            !_sprites.TryGetLayer((uid, sprite), acidIndex, out acid, false))
            return false;
        // The reserved acid slot starts blank. A blank slot has no visible effect even when Visible defaults to true.
        var acidVisible = acid is { Visible: true } && (((ISpriteLayer) acid).RsiState.IsValid || acid.Texture != null);
        if (!CMU3DBarricadeAppearance.ValidLayerOrder(bodyIndex, reinforcementIndex,
                acidVisible ? acidIndex : null, wire is { Visible: true } ? wireIndex : null))
            return false;
        foreach (var layer in sprite.AllLayers)
        {
            // Fire and unknown overlays still require their own authored geometry.
            if (layer != body && layer != reinforcement && layer != wire && layer != acid && (layer.RsiState.IsValid || layer.Texture != null) &&
                layer.Visible && layer.Color.A > 0)
                return false;
        }
        return CMU3DBarricadeAppearance.TryParts(model, BarricadeSnapshot(body), BarricadeSnapshot(reinforcement),
            false, out parts, out key, wire == null ? null : BarricadeSnapshot(wire),
            acidVisible ? BarricadeSnapshot(acid!) : null);
    }

    private static CMU3DBarricadeLayer BarricadeSnapshot(SpriteComponent.Layer layer) => new(
        ((ISpriteLayer) layer).ActualRsi?.Path.ToString(), layer.State.Name, layer.AnimationFrame, layer.Visible,
        layer.Color, layer.Scale == Vector2.One && layer.Rotation == Angle.Zero && layer.Offset == Vector2.Zero &&
                     layer.DirOffset == SpriteComponent.DirectionOffset.None && layer.Texture == null &&
                     layer.Shader == null && layer.ShaderPrototype == null);

    private bool TryDoorButtonParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        // These layer keys belong to the existing visualizer. No second event owner or timer is installed.
        if (!HasComp<RMCDoorButtonComponent>(uid) || sprite.Scale != Vector2.One ||
            !_sprites.LayerMapTryGet((uid, sprite), RMCPodDoorButtonLayers.Animation, out var animationIndex, false) ||
            !_sprites.LayerMapTryGet((uid, sprite), PowerDeviceVisualLayers.Powered, out var powerIndex, false) ||
            animationIndex >= powerIndex ||
            !_sprites.TryGetLayer((uid, sprite), animationIndex, out var animation, false) ||
            !_sprites.TryGetLayer((uid, sprite), powerIndex, out var power, false))
            return false;
        foreach (var layer in sprite.AllLayers)
        {
            if (layer != animation && layer != power && layer.Visible && layer.Color.A > 0)
                return false;
        }
        return CMU3DDoorButtonAppearance.TryParts(model, Snapshot(animation), Snapshot(power), false, out parts, out key);
    }

    private static CMU3DButtonLayer Snapshot(SpriteComponent.Layer layer) => new(
        ((ISpriteLayer) layer).ActualRsi?.Path.ToString(), layer.State.Name, layer.AnimationFrame, layer.Visible,
        layer.Color, layer.Scale == Vector2.One && layer.Rotation == Angle.Zero && layer.Offset == Vector2.Zero &&
                     layer.Texture == null && layer.Shader == null && layer.ShaderPrototype == null);

    private Vector2 WindowMountOffset(EntityUid uid, CMU3DModelPrototype model, float yaw)
    {
        if (!TryComp(uid, out TransformComponent? xform) || !xform.Anchored ||
            !TryComp(xform.GridUid, out MapGridComponent? grid))
            return Vector2.Zero;
        var gridUid = xform.GridUid.Value;
        var tile = _map.TileIndicesFor(gridUid, grid, xform.Coordinates);
        var position = _transform.GetWorldPosition(xform) + model.GroundOffset;
        var result = Vector2.Zero;
        foreach (var other in _map.GetAnchoredEntities(gridUid, grid, tile))
        {
            if (other == uid || !TryComp(other, out MetaDataComponent? meta) || meta.EntityPrototype is not { } prototype ||
                Array.IndexOf(model.WindowMountTargets, prototype.ID) < 0 ||
                _catalog?.Resolve(prototype.ID) is not { Exact: true } match || !TryComp(other, out SpriteComponent? sprite))
                continue;
            var windowModel = match.Model;
            var exterior = CMU3DSceneLayout.IsShutterExteriorTarget(model.ID, prototype.ID);
            var mask = 0;
            IReadOnlyList<CMU3DModelPart> parts = windowModel.Parts;
            var windowYaw = CMU3DSceneLayout.RenderYaw(windowModel, (float) _transform.GetWorldRotation(other).Theta,
                sprite.NoRotation, sprite.SnapCardinals) + (float) sprite.Rotation.Theta;
            if (windowModel.ConnectToNeighbours)
            {
                if (!TryConnections(other, out mask, out windowYaw, string.IsNullOrEmpty(windowModel.SupportSurface)))
                    continue;
                if (!_connectedParts.TryGetValue((windowModel.ID, mask), out var connected))
                {
                    connected = CMU3DSceneLayout.ConnectedParts(windowModel.Parts, mask, windowModel.SupportSurface, windowModel.ConnectionEndInset);
                    _connectedParts[(windowModel.ID, mask)] = connected;
                }
                parts = connected;
            }
            int? exteriorAxis = null;
            if (prototype.ID == "RMCWindowPrisonCell")
            {
                if (!TryPrisonWindowParts(other, windowModel, mask, windowYaw, parts, out var prisonParts, out var sides) ||
                    !TryComp(uid, out MetaDataComponent? shutterMeta) || shutterMeta.EntityPrototype is not { } shutterPrototype)
                    continue;
                exteriorAxis = CMU3DSceneLayout.ShutterExteriorAxis(prototype.ID, mask);
                var shutterDelta = position - (_transform.GetWorldPosition(other) + windowModel.GroundOffset);
                var side = CMU3DSceneLayout.PrisonShutterSide(shutterPrototype.ID, model.ID, exteriorAxis, yaw,
                    windowYaw, shutterDelta, model.WindowMountInside);
                if ((sides & side) == 0)
                    continue;
                parts = prisonParts;
            }
            else if (exterior)
            {
                exteriorAxis = CMU3DSceneLayout.ShutterExteriorAxis(prototype.ID, mask);
                if (exteriorAxis == null)
                    continue;
                if (!windowModel.ConnectToNeighbours)
                {
                    CMU3DModelPrototype? alternate = null;
                    if (windowModel.AlternateDoorModel is { } alternateId && !_prototypes.TryIndex(alternateId, out alternate))
                        continue;
                    if (!CMU3DSceneLayout.TryShutterMountEnvelope(windowModel, alternate, out parts))
                        continue;
                }
            }
            var delta = _transform.GetWorldPosition(other) + windowModel.GroundOffset - position;
            if (CMU3DSceneLayout.TryWindowMountOffset(model.Parts, yaw, parts, windowYaw, delta, out var offset, model.WindowMountInside, exteriorAxis) &&
                offset.LengthSquared() > result.LengthSquared())
                result = offset;
        }
        return result;
    }

    private IReadOnlyList<CMU3DModelPart> FitPanelEnds(EntityUid uid, CMU3DModelPrototype model, float yaw,
        IReadOnlyList<CMU3DModelPart> parts, Vector2 mountedOffset)
    {
        if (!TryComp(uid, out TransformComponent? xform) || !xform.Anchored ||
            !TryComp(xform.GridUid, out MapGridComponent? grid) || parts.Count == 0)
            return parts;
        var gridUid = xform.GridUid.Value;
        var gridYaw = (float) _transform.GetWorldRotation(gridUid).Theta;
        var tile = _map.TileIndicesFor(gridUid, grid, xform.Coordinates);
        var position = _transform.GetWorldPosition(xform) + model.GroundOffset + mountedOffset;
        var ends = new Vector2(parts.Min(p => p.Min.X), parts.Max(p => p.Max.X));
        for (var x = -1; x <= 1; x++)
        for (var y = -1; y <= 1; y++)
        foreach (var other in _map.GetAnchoredEntities(gridUid, grid, tile + new Vector2i(x, y)))
        {
            if (other == uid || !TryComp(other, out MetaDataComponent? meta) || meta.EntityPrototype is not { } prototype ||
                Array.IndexOf(model.PanelEndTargets, prototype.ID) < 0 ||
                _catalog?.Resolve(prototype.ID) is not { Exact: true } match || !TryComp(other, out SpriteComponent? sprite))
                continue;
            var obstacle = match.Model;
            if (obstacle.ConnectToNeighbours || obstacle.WallMounted || obstacle.FaceAwayFromWall ||
                obstacle.WindowMountTargets.Length > 0 || obstacle.BackWallMountTargets.Length > 0)
                continue;
            var otherYaw = CMU3DSceneLayout.RenderYaw(obstacle, (float) _transform.GetWorldRotation(other).Theta,
                sprite.NoRotation, sprite.SnapCardinals) + (float) sprite.Rotation.Theta;
            if (obstacle.CornerSurfaces.Length == 32)
                otherYaw = gridYaw;
            // Grid-horizontal panes continue through a corner; the perpendicular pane forms the butt end.
            // The decision is independent of entity ID, iteration order and rotation of the whole grid.
            if (obstacle.PanelEndTargets.Length > 0 && (MathF.Abs(MathF.Sin(otherYaw - yaw)) < .99999f ||
                (int) MathF.Floor((yaw - gridYaw) / (MathF.PI / 2) + .5f) % 2 == 0))
                continue;
            var delta = _transform.GetWorldPosition(other) + obstacle.GroundOffset - position;
            var limit = CMU3DSceneLayout.PanelEndLimits(parts, yaw, obstacle.Parts, otherYaw, delta);
            ends = new Vector2(MathF.Max(ends.X, limit.X), MathF.Min(ends.Y, limit.Y));
        }
        return CMU3DSceneLayout.FitPanelEnds(parts, ends);
    }

    private float OpeningFacingYaw(EntityUid uid, CMU3DModelPrototype model, float yaw)
    {
        if (!TryComp(uid, out TransformComponent? xform) || !xform.Anchored ||
            !TryComp(xform.GridUid, out MapGridComponent? grid))
            return yaw;
        var gridUid = xform.GridUid.Value;
        var tile = _map.TileIndicesFor(gridUid, grid, xform.Coordinates);
        var walls = 0;
        foreach (var (flag, delta, _) in CMU3DSceneLayout.Cardinals)
        foreach (var other in _map.GetAnchoredEntities(gridUid, grid, tile + delta))
        {
            if (TryComp(other, out IconSmoothComponent? smooth) && smooth.Enabled && smooth.SmoothKey == "walls")
                walls |= flag;
        }
        var gridYaw = (float) _transform.GetWorldRotation(gridUid).Theta;
        var position = _transform.GetWorldPosition(xform);
        float? result = null;
        // Decorative showers are static map fixtures but are not anchored.
        _wallTargets.Clear();
        var extent = new Vector2(grid.TileSize);
        _lookup.GetEntitiesIntersecting(xform.MapID, new Box2(position - extent, position + extent), _wallTargets, LookupFlags.Uncontained);
        foreach (var (other, _) in _wallTargets)
        {
            if (other == uid || !TryComp(other, out MetaDataComponent? meta) || meta.EntityPrototype is not { } prototype ||
                Array.IndexOf(model.OpeningFacingTargets, prototype.ID) < 0 ||
                !TryComp(other, out TransformComponent? targetXform) || targetXform.GridUid != gridUid ||
                _map.TileIndicesFor(gridUid, grid, targetXform.Coordinates) != tile ||
                _containers.IsEntityOrParentInContainer(other, meta, targetXform) ||
                Vector2.Distance(_transform.GetWorldPosition(other), position) > .125f)
                continue;
            var sourceYaw = (float) _transform.GetWorldRotation(other).Theta;
            var adjusted = CMU3DSceneLayout.OpeningFixtureYaw(yaw, gridYaw, walls, sourceYaw);
            if (MathF.Abs(MathF.Sin((adjusted - yaw) / 2)) < .00001f)
                continue;
            if (result is { } previous && MathF.Abs(MathF.Sin((adjusted - previous) / 2)) > .00001f)
                return yaw;
            result = adjusted;
        }
        return result ?? yaw;
    }

    internal float ApplianceYaw(EntityUid uid, CMU3DModelPrototype model, float yaw)
    {
        if (!TryComp(uid, out TransformComponent? xform) || !TryComp(xform.GridUid, out MapGridComponent? grid))
            return yaw;
        var gridUid = xform.GridUid.Value;
        var tile = _map.TileIndicesFor(gridUid, grid, xform.Coordinates);
        var walls = 0;
        foreach (var (flag, offset, _) in CMU3DSceneLayout.Cardinals)
        foreach (var other in _map.GetAnchoredEntities(gridUid, grid, tile + offset))
        {
            if (TryComp(other, out IconSmoothComponent? smooth) && smooth.Enabled &&
                CMU3DSceneLayout.IsApplianceBacking(model, smooth.SmoothKey))
                walls |= flag;
        }
        var gridYaw = (float)_transform.GetWorldRotation(gridUid).Theta;
        if (model.BackWallMountTargets.Length > 0)
        {
            foreach (var other in _map.GetAnchoredEntities(gridUid,grid,tile))
            {
                if (MetaData(other).EntityPrototype?.ID is not { } id || Array.IndexOf(model.BackWallMountTargets,id)<0)
                    continue;
                var facing = yaw-gridYaw;
                var blocked = CMU3DSceneLayout.Cardinals.Any(edge => (walls & edge.Flag)!=0 &&
                    MathF.Sin(facing)*edge.Offset.X-MathF.Cos(facing)*edge.Offset.Y>.99999f);
                if (!blocked)
                    return yaw;
            }
        }
        return CMU3DSceneLayout.FaceAwayFromWallYaw(yaw, gridYaw, walls);
    }

    private bool HasRibbedBacking(EntityUid uid)
    {
        var xform = Transform(uid);
        if (xform.GridUid is not { } gridUid || !TryComp(gridUid, out MapGridComponent? grid))
            return false;
        var tile = _map.TileIndicesFor(gridUid, grid, xform.Coordinates);
        foreach (var other in _map.GetAnchoredEntities(gridUid, grid, tile))
        {
            if (TryComp(other, out MetaDataComponent? meta) &&
                meta.EntityPrototype?.ID == "RMCWallHybrisaReinforced" &&
                TryComp(other, out IconSmoothComponent? smooth) && smooth.Enabled && smooth.SmoothKey == "walls")
                return true;
        }
        return false;
    }

    private bool OnNavigationGrille(EntityUid control)
    {
        var button = Transform(control);
        if (button.LocalRotation != Angle.Zero)
            return false;

        var found = false;
        foreach (var peer in _ordered)
        {
            if (peer.Meta.EntityPrototype?.ID != "CMComputerDropshipNavigationThirdParty")
                continue;
            var console = Transform(peer.Uid);
            if (console.ParentUid != button.ParentUid || console.LocalRotation != Angle.Zero)
                continue;

            var delta = console.LocalPosition - button.LocalPosition;
            if (MathF.Abs(delta.X - .4f) > .00001f || MathF.Abs(delta.Y - .35f) > .00001f)
                continue;
            if (found)
                return false;
            found = true;
        }
        return found;
    }

    private bool TryWallMount(EntityUid uid, CMU3DModelPrototype model, ref float yaw, out bool inside, out Vector2 offset,
        bool cameraHulls = false, CMU3DSceneCatalog? catalog=null)
    {
        inside = false;
        offset = Vector2.Zero;
        if (!TryComp(uid, out TransformComponent? xform) || !TryComp(xform.GridUid, out MapGridComponent? grid))
            return false;
        var gridUid = xform.GridUid.Value;
        var position = _map.TileIndicesFor(gridUid, grid, xform.Coordinates);
        bool WallAt(Vector2i tile)
        {
            foreach (var other in _map.GetAnchoredEntities(gridUid, grid, tile))
            {
                if (TryComp(other, out IconSmoothComponent? smooth) && smooth.Enabled && smooth.SmoothKey == "walls")
                    return true;
                if (((model.ID is "CMU3DMapNoSmoking" or "CMU3DMapDartBoard" or "CMU3DMapCorkBoard") ||
                     model.ID.StartsWith("CMU3DMapTubeHousing", StringComparison.Ordinal) ||
                     model.ID.StartsWith("CMU3DMapSignalControl", StringComparison.Ordinal)) &&
                    MetaData(other).EntityPrototype is { } backing &&
                    Array.IndexOf(model.BackWallMountTargets, backing.ID) >= 0)
                    return true;
                if (cameraHulls && TryComp(other, out MetaDataComponent? hull) && hull.EntityPrototype?.ID is
                    "CMAlamoWall50" or "CMAlamoWall69" or "CMAlamoWall98" or
                    "CMNormandyWall50" or "CMNormandyWall69" or "CMNormandyWall98")
                    return true;
            }
            return false;
        }
        var onWall = WallAt(position);
        var gridYaw = (float) _transform.GetWorldRotation(gridUid).Theta;
        var axeCabinet = IsFireAxeCabinet(model);
        bool CabinetObstruction(Vector2i tile)
        {
            foreach (var other in _map.GetAnchoredEntities(gridUid, grid, tile))
                if (TryComp(other, out MetaDataComponent? meta) &&
                    meta.EntityPrototype?.ID is "CMAirlockEngineerLockedColony" or "RMCWindowStrataReinforced")
                    return true;
            return false;
        }
        var plaque = (model.ID is "CMU3DMapNoSmoking" or "CMU3DMapDartBoard" or "CMU3DMapCorkBoard");
        if (plaque && !onWall)
        {
            // Mount the sign against the sole neighboring backing without
            // mirroring the slash. Keep the original entity coordinates.
            Vector2i? support = null;
            foreach (var step in new[] {new Vector2i(1, 0), new Vector2i(-1, 0), new Vector2i(0, 1), new Vector2i(0, -1)})
            {
                var found = false;
                foreach (var other in _map.GetAnchoredEntities(gridUid, grid, position + step))
                {
                    if (MetaData(other).EntityPrototype is not { } backing ||
                        Array.IndexOf(model.BackWallMountTargets, backing.ID) < 0)
                        continue;
                    found = true;
                    break;
                }
                if (!found)
                    continue;
                // The notice board uses the north wall even at a wood corner.
                if (model.ID == "CMU3DMapCorkBoard" && step.Y == 1)
                {
                    support = step;
                    break;
                }
                if (support != null)
                    return false;
                support = step;
            }
            if (support is not { } wall)
                return false;
            yaw = gridYaw + MathF.Atan2(-wall.X, wall.Y);
            offset = new Vector2(-MathF.Sin(yaw), MathF.Cos(yaw));
            return true;
        }
        // CMU14 prior: if (onWall && (FlushStationSign(model) || axeCabinet || model.ID == "CMU3DShipCatClock" || plaque) && MathF.Abs(MathF.Sin(2*(yaw-gridYaw)))<.00001f)
        // CMU14 prior: if (onWall && (FlushStationSign(model) || axeCabinet || model.ID is ("CMU3DShipCatClock" or "CMU3DMapRMCWoodClock" or "CMU3DMapRMCGoldClock") || plaque) && MathF.Abs(MathF.Sin(2*(yaw-gridYaw)))<.00001f)
        if (onWall && (FlushStationSign(model) || axeCabinet || model.ID is ("CMU3DShipCatClock" or "CMU3DMapRMCWoodClock" or "CMU3DMapRMCGoldClock" or "CMU3DMapWallFireLocker") || plaque) && MathF.Abs(MathF.Sin(2*(yaw-gridYaw)))<.00001f)
        {
            foreach (var turn in new[] { 0f, MathF.PI, MathF.PI/2, -MathF.PI/2 })
            {
                var face = yaw-gridYaw+turn;
                var step = new Vector2i((int)MathF.Round(MathF.Sin(face)), -(int)MathF.Round(MathF.Cos(face)));
                if (WallAt(position+step) || axeCabinet && CabinetObstruction(position+step))
                    continue;
                yaw += turn;
                break;
            }
        }
        if (model.WallFacingTargets.Length > 0)
        {
            var targets = 0;
            var walls = 0;
            foreach (var (flag, delta, _) in CMU3DSceneLayout.Cardinals)
            {
                if (WallAt(position + delta))
                    walls |= flag;
            }
            // Decorative workstation bodies are static but not anchored. Include neighbours beyond the review crop.
            _wallTargets.Clear();
            var center = _transform.GetWorldPosition(xform);
            var extent = new Vector2(grid.TileSize * 2);
            _lookup.GetEntitiesIntersecting(xform.MapID, new Box2(center - extent, center + extent), _wallTargets, LookupFlags.Uncontained);
            foreach (var (other, _) in _wallTargets)
            {
                if (!TryComp(other, out MetaDataComponent? meta) || meta.EntityPrototype is not { } prototype ||
                    Array.IndexOf(model.WallFacingTargets, prototype.ID) < 0 ||
                    !TryComp(other, out TransformComponent? targetXform) || targetXform.GridUid != gridUid ||
                    _containers.IsEntityOrParentInContainer(other, meta, targetXform))
                    continue;
                var delta = _map.TileIndicesFor(gridUid, grid, targetXform.Coordinates) - position;
                var offsetMask = CMU3DSceneLayout.OffsetTargetMask(_transform.GetWorldPosition(targetXform) - center, gridYaw);
                if (delta == Vector2i.Zero)
                    targets |= offsetMask;
                foreach (var (flag, cardinal, _) in CMU3DSceneLayout.Cardinals)
                {
                    if (delta == cardinal)
                        targets |= offsetMask != 0 ? offsetMask : flag;
                }
            }
            yaw = CMU3DSceneLayout.WallTargetYaw(yaw, gridYaw, onWall, targets, walls);
        }
        var localYaw = yaw - gridYaw;
        var dx = MathF.Sin(localYaw);
        var dy = -MathF.Cos(localYaw);
        if (MathF.Abs(dx - MathF.Round(dx)) > .00001f || MathF.Abs(dy - MathF.Round(dy)) > .00001f)
            return false;
        inside = !onWall && WallAt(position + new Vector2i((int) MathF.Round(dx), (int) MathF.Round(dy)));
        if ((model.ID == "CMU3DShopWallShelfMetal" || axeCabinet) && !onWall && !inside &&
            WallAt(position - new Vector2i((int) MathF.Round(dx),(int) MathF.Round(dy))))
        {
            offset = new Vector2(-MathF.Sin(yaw),MathF.Cos(yaw));
            return true;
        }
        if (!onWall && !inside)
            return model.ID is ("CMU3DMapSignDangerMed" or "CMU3DMapSignSecureSmallRed") &&
                TryFrameSignOffset(catalog ?? _catalog!,uid, gridUid, grid, position, model, yaw, out offset);
        offset = CMU3DSceneLayout.WallMountOffset(_transform.GetWorldPosition(xform),
            _map.GridTileToWorldPos(gridUid, grid, position), yaw);
        // CMU14 prior: if (onWall && model.ID == "CMU3DShipCatClock")
        // CMU14 prior: if (onWall && model.ID is ("CMU3DShipCatClock" or "CMU3DMapRMCWoodClock" or "CMU3DMapRMCGoldClock"))
        if (onWall && model.ID is ("CMU3DShipCatClock" or "CMU3DMapRMCWoodClock" or "CMU3DMapRMCGoldClock" or "CMU3DMapWallFireLocker"))
        {
            // CMU14 - leave room for the open leaf next to a perpendicular wall.
            if (model.ID == "CMU3DMapWallFireLocker" &&
                WallAt(position + new Vector2i((int) MathF.Round(dx + dy), (int) MathF.Round(dy - dx))))
            {
                var alongWall = new Vector2(MathF.Cos(yaw), MathF.Sin(yaw));
                var relative = _transform.GetWorldPosition(xform) - _map.GridTileToWorldPos(gridUid, grid, position);
                offset += alongWall * MathF.Max(0f, .045f - Vector2.Dot(relative, alongWall));
            }
            // Relief at dial height relative to the standard .478 wall skin.
            foreach (var other in _map.GetAnchoredEntities(gridUid, grid, position))
            {
                if (!TryComp(other, out MetaDataComponent? wall))
                    continue;
                var skin = wall.EntityPrototype?.ID switch
                {
                    "RMCWallPrisonHull" => .022f,
                    "RMCWallHybrisa" => .053f,
                    // CMU14 - the taller locker overlaps the diagonal wall reinforcement.
                    "RMCWallHybrisaReinforced" when model.ID == "CMU3DMapWallFireLocker" => .102f,
                    "RMCWallHybrisaEngiReinforced" when model.ID == "CMU3DMapWallFireLocker" => .037f,
                    "RMCWallHybrisaEngi" when model.ID == "CMU3DMapWallFireLocker" => .064f,
                    "RMCWallHybrisaReinforced" => .064f,
                    _ => 0f,
                };
                offset += new Vector2(MathF.Sin(yaw), -MathF.Cos(yaw)) * skin;
            }
        }
        return true;
    }

    internal bool TryConnections(EntityUid uid, out int mask, out float gridYaw, bool alignToWalls = true, bool corners = false)
    {
        mask = 0;
        gridYaw = 0;
        if (!TryComp(uid, out IconSmoothComponent? smooth) || !smooth.Enabled ||
            (corners && smooth.Mode != IconSmoothingMode.Corners) ||
            !TryComp(uid, out TransformComponent? xform) || !xform.Anchored ||
            !TryComp(xform.GridUid, out MapGridComponent? grid))
            return false;
        var gridUid = xform.GridUid.Value;
        var position = _map.TileIndicesFor(gridUid, grid, xform.Coordinates);
        gridYaw = (float) _transform.GetWorldRotation(gridUid).Theta;
        if (corners)
        {
            foreach (var (flag, offset) in CMU3DSceneLayout.CornerNeighbours)
            foreach (var other in _map.GetAnchoredEntities(gridUid, grid, position + offset))
            {
                if (TryComp(other, out IconSmoothComponent? neighbour) && neighbour.Enabled &&
                    (neighbour.SmoothKey == smooth.SmoothKey || smooth.AdditionalKeys.Contains(neighbour.SmoothKey)))
                    mask |= flag;
            }
            return true;
        }
        var walls = 0;
        foreach (var (flag, offset, _) in CMU3DSceneLayout.Cardinals)
        {
            foreach (var other in _map.GetAnchoredEntities(gridUid, grid, position + offset))
            {
                if (!TryComp(other, out IconSmoothComponent? neighbour) || !neighbour.Enabled)
                    continue;
                if (neighbour.SmoothKey == "walls")
                    walls |= flag;
                if (neighbour.SmoothKey == smooth.SmoothKey || smooth.AdditionalKeys.Contains(neighbour.SmoothKey))
                    mask |= flag;
            }
        }
        // Only an unambiguous wall axis can orient an otherwise isolated panel.
        if (alignToWalls && mask == 0 && walls != 0 && ((walls & 3) == 0 || (walls & 12) == 0))
            mask = walls;
        return true;
    }

    // CMU14 - source sprite offset + (half frame height - exclusive painted bottom) / 32.
    // Use the resolved pose for saved overrides and runtime tree choices. Broadleaf shadows
    // and the last four rows of bushg3 have separate horizontal geometry.
    private static float? VegetationFoot(string? modelId) => modelId switch
    {
        // Ashrose frames are 128 pixels tall with a 1.5-tile sprite offset.
        // Each tree and stump touches row 128 exclusive.
        "CMU3DPlanetAshrose1" or "CMU3DPlanetAshrose2" or "CMU3DPlanetAshrose3" or "CMU3DPlanetAshrose4" or
        "CMU3DPlanetAshrose5" or "CMU3DPlanetAshrose6" or "CMU3DPlanetAshrose7" or "CMU3DPlanetAshrose8" => -.5f,
        // CMU14 - both Shepherd layers were grounded at the last painted trunk row.
        // Restore the source Y offset (two tiles) plus (80 - trunk bottom) / 32.
        "CMU3DShepFoliage06g" or "CMU3DShepFoliage06o" or
        "CMU3DShepFoliage06y" or "CMU3DShepTrunk06" => -0.15625f,
        "CMU3DShepFoliage05g" or "CMU3DShepFoliage05o" or
        "CMU3DShepFoliage05y" or "CMU3DShepTrunk05" => -0.21875f,
        "CMU3DShepFoliage03g" or "CMU3DShepFoliage03o" or
        "CMU3DShepFoliage03y" or "CMU3DShepTrunk03" => -0.25f,
        "CMU3DShepFoliage07g" or "CMU3DShepFoliage07o" or
        "CMU3DShepFoliage07y" or "CMU3DShepTrunk07" => -0.28125f,
        "CMU3DShepFoliage01g" or "CMU3DShepFoliage01o" or
        "CMU3DShepFoliage01y" or "CMU3DShepTrunk01" => -0.3125f,
        "CMU3DShepFoliage02g" or "CMU3DShepFoliage02o" or
        "CMU3DShepFoliage02y" or "CMU3DShepFoliage04g" or
        "CMU3DShepFoliage04o" or "CMU3DShepFoliage04y" or
        "CMU3DShepTrunk02" or "CMU3DShepTrunk04" => -0.34375f,
        "CMU3DShepFoliage08g" or "CMU3DShepFoliage08o" or
        "CMU3DShepFoliage08y" or "CMU3DShepTrunk08" => -0.40625f,
        "CMU3DRMCBushg4" or "CMU3DRMCBushi1" or "CMU3DRMCBushl2" or
        "CMU3DRMCBushe2" or "CMU3DRMCBushe4" or "CMU3DPlanetRMCBushl3" => -0.4375f,
        "CMU3DRMCBusha1" or "CMU3DRMCBusha2" or "CMU3DRMCBusha3" or
        "CMU3DRMCBushb2" or "CMU3DRMCBushc3" or "CMU3DRMCBushk1" or
        "CMU3DStalkyBush01" or "CMU3DPlanetFernyBush01" or "CMU3DPlanetFernyBush02" or
        "CMU3DPlanetFernyBush03" or "CMU3DPlanetRMCBushh1" or "CMU3DPlanetRMCBushk2" or
        "CMU3DPlanetBonsaiTree03" => -0.5f,
        "CMU3DRMCBushg3NaturalFinalCloud" => -0.3125f,
        "CMU3DRMCBushi2" or "CMU3DRMCBushd2" or "CMU3DRMCBushd3" => -0.40625f,
        "CMU3DRMCBushi4" or "CMU3DRMCBushd4" or "CMU3DPlanetRMCBushg1" => -0.375f,
        "CMU3DRMCBushh2" or "CMU3DRMCBushh3" or "CMU3DRMCBushe1" or
        "CMU3DRMCBushe3" or "CMU3DPlanetStalkyBush02" => -0.46875f,
        "CMU3DBroadleafTree01" or "CMU3DPlanetTree01" or "CMU3DBroadleafTree04" or
        "CMU3DPlanetTree04" => -0.475f,
        "CMU3DBroadleafTreeLarge01" or "CMU3DPlanetTreelarge01" or "CMU3DBroadleafTreeLarge02" or
        "CMU3DPlanetTreelarge02" or "CMU3DBroadleafTreeLarge04" or "CMU3DPlanetTreelarge04" or
        "CMU3DBroadleafTreeLarge05" or "CMU3DPlanetTreelarge05" => -0.29375f,
        "CMU3DBroadleafTree02" or "CMU3DPlanetTree02" or "CMU3DBroadleafTree05" or
        "CMU3DPlanetTree05" => -0.4125f,
        "CMU3DBroadleafTree03" or "CMU3DPlanetTree03" or "CMU3DBroadleafTree06" or
        "CMU3DPlanetTree06" => -0.38125f,
        "CMU3DBroadleafTreeLarge03" or "CMU3DPlanetTreelarge03" or "CMU3DBroadleafTreeLarge06" or
        "CMU3DPlanetTreelarge06" => -0.325f,
        "CMU3DPlanetRMCAlienTree01" => -0.175f,
        "CMU3DPlanetRMCTreeJoshua" => -0.06875f,
        _ => null
    };

    // CMU14 - source Y at the foot of each connected piece, in authoring order.
    // Sprite offset + (half frame height - exclusive painted bottom) / 32.
    // Banerjee cacti use just the opaque stems. Shadows stay on the XY plane.
    // Keep the offsets in managed storage. Client IL verification disallows
    // returning spans backed by compiler-generated static data.
    private static readonly Dictionary<string, float[]> SceneryFeet = new(StringComparer.Ordinal)
    {
        ["CMU3DPlanetRMCAtmosTree"] = [-2.034375f],
        ["CMU3DPlanetRMCFloraTreeTyrargo01"] = [-1.1f],
        ["CMU3DPlanetRMCFloraTreeTyrargoBald01"] = [-1.1f],
        ["CMU3DPlanetRMCBoulderLarge1"] = [-1.0f],
        ["CMU3DPlanetRMCBoulderLarge"] = [-0.96875f],
        ["CMU3DRMCBushb1"] = [-0.5f],
        ["CMU3DRMCBushb3"] = [-0.5f],
        ["CMU3DRMCBushc1"] = [-0.5f],
        ["CMU3DRMCBushc2"] = [-0.5f],
        ["CMU3DRMCBushk3"] = [-0.5f],
        ["CMU3DRMCBushm4"] = [-0.5f],
        ["CMU3DPlanetFloraRockSolidrocksolid01"] = [-0.5f],
        ["CMU3DPlanetFloraRockSolidrocksolid02"] = [-0.5f],
        ["CMU3DPlanetFloraRockSolidrocksolid03"] = [-0.5f],
        ["CMU3DPlanetRMCBoulder2"] = [-0.5f],
        ["CMU3DPlanetRMCBoulder3"] = [-0.5f],
        ["CMU3DPlanetRMCRock01"] = [-0.5f],
        ["CMU3DPlanetRMCRock05"] = [-0.5f],
        ["CMU3DPlanetRMCBushn1"] = [-0.5f],
        ["CMU3DPlanetBonsaiTree01"] = [-0.5f],
        ["CMU3DPlanetBonsaiTree02"] = [-0.5f],
        ["CMU3DPlanetBonsaiTree04"] = [-0.5f],
        ["CMU3DRMCBushm1"] = [-0.46875f],
        ["CMU3DPlanetRMCBoulderWide"] = [-0.46875f],
        ["CMU3DPlanetRMCRockColourable2"] = [-0.46875f],
        ["CMU3DPlanetRMCRockColourable3"] = [-0.46875f],
        ["CMU3DPlanetRMCRockColourable4"] = [-0.46875f],
        ["CMU3DPlanetRMCBushf1"] = [-0.46875f],
        ["CMU3DPlanetRMCCactus2"] = [-0.46875f],
        ["CMU3DPlanetRMCCactus3"] = [-0.46875f],
        ["CMU3DRMCBushf2"] = [-0.4375f],
        ["CMU3DPlanetFloraGreyStalagmitegrey_stalagmite3"] = [-0.4375f],
        ["CMU3DPlanetRMCBoulder1"] = [-0.4375f],
        ["CMU3DPlanetRMCBushl1"] = [-0.4375f],
        ["CMU3DPlanetRMCBushm2"] = [-0.4375f],
        ["CMU3DPlanetRMCBushm3"] = [-0.4375f],
        ["CMU3DRMCBushf3"] = [-0.40625f],
        ["CMU3DRMCBushg2"] = [-0.40625f],
        ["CMU3DRMCBushi3"] = [-0.40625f],
        ["CMU3DPlanetDecorStalagmite1"] = [-0.40625f],
        ["CMU3DPlanetDecorStalagmite5"] = [-0.40625f],
        ["CMU3DPlanetFloraGreyStalagmitegrey_stalagmite1"] = [-0.40625f],
        ["CMU3DPlanetFloraGreyStalagmitegrey_stalagmite5"] = [-0.40625f],
        ["CMU3DPlanetRMCRockColourable1"] = [-0.40625f],
        ["CMU3DPlanetRMCRockColourable11"] = [-0.40625f],
        ["CMU3DPlanetRMCBushl4"] = [-0.40625f],
        ["CMU3DRMCBushJungle2"] = [-0.4f],
        ["CMU3DRMCBushJungle3"] = [-0.4f],
        ["CMU3DRMCBushd1"] = [-0.375f],
        ["CMU3DPlanetFloraTreeConifertreeconifer02"] = [-0.35f],
        ["CMU3DPlanetFloraTreeConifertreeconifer03"] = [-0.35f],
        ["CMU3DPlanetRMCFloraTreeConifer02"] = [-0.35f],
        ["CMU3DPlanetRMCFloraTreeConifer03"] = [-0.35f],
        ["CMU3DPlanetDecorStalagmite4"] = [-0.34375f],
        ["CMU3DPlanetFloraGreyStalagmitegrey_stalagmite4"] = [-0.34375f],
        ["CMU3DPlanetRMCRock"] = [-0.34375f],
        ["CMU3DRMCBushJungle1"] = [-0.3375f],
        ["CMU3DPlanetFloraTreeConifertreeconifer01"] = [-0.31875f],
        ["CMU3DPlanetRMCFloraTreeConifer01"] = [-0.31875f],
        ["CMU3DPlanetRMCRockSmart"] = [-0.3125f],
        ["CMU3DPlanetRMCbushsnowa1"] = [-0.3125f],
        ["CMU3DPlanetRMCbushsnowa2"] = [-0.3125f],
        ["CMU3DPlanetRMCbushsnowb1"] = [-0.3125f],
        ["CMU3DPlanetRMCbushsnowb2"] = [-0.3125f],
        ["CMU3DPlanetFloraTreeSnowtreesnow02"] = [-0.3f],
        ["CMU3DPlanetFloraTreeSnowtreesnow03"] = [-0.3f],
        ["CMU3DPlanetRMCFloraTreePalm01"] = [-0.3f],
        ["CMU3DPlanetRMCFloraTreePalm02"] = [-0.3f],
        ["CMU3DPlanetRMCFloraTreeSnow02"] = [-0.3f],
        ["CMU3DPlanetRMCFloraTreeSnow03"] = [-0.3f],
        ["CMU3DPlanetDecorStalagmite2"] = [-0.28125f],
        ["CMU3DPlanetDecorStalagmite6"] = [-0.28125f],
        ["CMU3DPlanetFloraGreyStalagmitegrey_stalagmite2"] = [-0.28125f],
        ["CMU3DPlanetFloraGreyStalagmitegrey_stalagmite6"] = [-0.28125f],
        ["CMU3DPlanetRMCRockColourable10"] = [-0.28125f],
        ["CMU3DPlanetRMCbushsnowa3"] = [-0.25f],
        ["CMU3DPlanetRMCbushsnowb3"] = [-0.25f],
        ["CMU3DPlanetFloraTreeSnowtreesnow01"] = [-0.2375f],
        ["CMU3DPlanetFloraTreeSnowtreesnow04"] = [-0.2375f],
        ["CMU3DPlanetFloraTreeSnowtreesnow05"] = [-0.2375f],
        ["CMU3DPlanetFloraTreeSnowtreesnow06"] = [-0.2375f],
        ["CMU3DPlanetRMCFloraTreeSnow01"] = [-0.2375f],
        ["CMU3DPlanetRMCFloraTreeSnow04"] = [-0.2375f],
        ["CMU3DPlanetRMCFloraTreeSnow05"] = [-0.2375f],
        ["CMU3DPlanetRMCFloraTreeSnow06"] = [-0.2375f],
        ["CMU3DPlanetRMCRockColourable6"] = [-0.21875f],
        ["CMU3DRMCStump1NaturalFinalCloud"] = [-0.20625f],
        ["CMU3DBrokenTreeStump"] = [-0.20625f],
        ["CMU3DPlanetRMCRockColourable12"] = [-0.1875f, -0.3125f],
        ["CMU3DPlanetRMCTreeJoshua1"] = [-0.06875f],
        ["CMU3DPlanetRMCTreeJoshua2"] = [-0.06875f],
        ["CMU3DPlanetRMCTreeJoshua3"] = [-0.06875f],
        ["CMU3DPlanetRMCRockColourable5"] = [0.03125f, -0.25f, -0.25f],
        ["CMU3DPlanetRMCRockColourable8"] = [0.03125f, -0.1875f, -0.3125f],
        ["CMU3DPlanetRMCRock07"] = [0.0625f, 0.3125f, 0.3125f, 0.09375f, 0.25f, 0.21875f, -0.4375f],
        ["CMU3DPlanetRMCRockColourable9"] = [0.09375f, -0.125f, -0.28125f],
        ["CMU3DPlanetRMCCacti1"] = [0.09375f, 0.0f, -0.4375f],
        ["CMU3DPlanetRMCCacti2"] = [0.09375f, 0.0f, -0.4375f],
        ["CMU3DPlanetRMCCactus"] = [0.125f],
        ["CMU3DPlanetRMCCactus1"] = [0.125f],
        ["CMU3DPlanetRMCCacti9"] = [0.125f, -0.375f],
        ["CMU3DPlanetRMCCacti10"] = [0.125f, -0.375f],
        ["CMU3DPlanetRMCRockColourable7"] = [0.125f, -0.1875f, -0.3125f],
        ["CMU3DPlanetRMCCacti7"] = [0.1875f],
        ["CMU3DPlanetRMCCacti8"] = [0.1875f],
        ["CMU3DPlanetRMCCacti11"] = [0.25f, -0.09375f, -0.03125f, -0.25f, -0.40625f],
        ["CMU3DPlanetRMCCacti12"] = [0.25f, -0.09375f, -0.03125f, -0.25f, -0.40625f],
        ["CMU3DPlanetRMCRock04"] = [0.34375f, 0.0f, -0.5f],
    };

    private static float? SceneryFoot(ReadOnlySpan<float> feet, string label)
    {
        if (feet.Length == 1)
            return feet[0];
        // The authored "mineral N" and "Cactus N" groups number pieces from one.
        var start = label.IndexOf(' ') + 1;
        var end = label.AsSpan(start).IndexOf(' ');
        return start > 0 && end > 0 && int.TryParse(label.AsSpan(start, end), out var piece) &&
               piece > 0 && piece <= feet.Length ? feet[piece - 1] : null;
    }

    internal bool AddModel(EntityUid uid, IReadOnlyList<CMU3DModelPart> parts, Vector2 position, float yaw, Color tint, float wallHeight, string? modelId = null)
    {
        var cosine = MathF.Cos(yaw);
        var sine = MathF.Sin(yaw);
        var heightScale = 1f;
        if (_elevation.TryStair(uid, out var ramp) && parts.Count > 0)
        {
            var top = parts.Max(part => part.Max.Z);
            if (top > 0)
                heightScale = ramp.Treads.Count > 0 ? ramp.TreadScale : (ramp.Top - ramp.Bottom) / top;
        }
        // CMU14 - the two thin side faces straddle an integer tile edge.
        // Snap their shared origin before adding the local centers. Rounding
        // the two faces separately can open a slit at fractional camera positions.
        if (parts.Count >= 9 && parts[0].Label == "SE crown" && parts[4].Label == "solid geological backing" &&
            (MathF.Abs(sine) < .000001f || MathF.Abs(cosine) < .000001f))
        {
            const float lattice = CMU3DSceneEncoding.CoordinateScale;
            position = new Vector2(MathF.Round(position.X * lattice), MathF.Round(position.Y * lattice)) / lattice;
        }
        // Layout, neighbours and appearance are resolved above on every sample. Cache
        // only the resulting local assembly; camera translation and floor height remain live.
        var receivesWallStains = MetaData(uid).EntityPrototype?.ID is "RMCWeyaWallStandard79" or "RMCWeyaWindow103" ||
            TryComp(uid, out IconSmoothComponent? smooth) && smooth.Enabled && smooth.SmoothKey == "walls";
        var receivesRemains = MetaData(uid).EntityPrototype?.ID == "RMCHybrisaStairsPerspective";
        byte? glowThreshold = _deckGlowThresholds.TryGetValue(uid, out var rank) ? rank : null;
        var receivesBoardCover = _coveredBoards.Contains(uid);
        var key = new GeometryKey(parts, yaw, heightScale, wallHeight, tint, receivesWallStains, receivesRemains, glowThreshold, receivesBoardCover);
        _geometryUsed.Add(uid);
        var count = -1;
        if (_geometryCache.TryGetValue(uid, out var cached))
        {
            if (cached.Key == key)
            {
                if (cached.PartCount > ViewPartLimit - _boxes.Count)
                {
                    _mapRejectedParts += cached.PartCount;
                    return false;
                }
                if (cached.Boxes != null)
                {
                    AppendGeometry(cached.Boxes, position);
                    return true;
                }
                count = cached.PartCount;
            }
            _cachedParts -= cached.Boxes?.Count ?? 0;
            _geometryCache.Remove(uid);
        }
        if (count < 0)
        {
            count = 0;
            for (var i = 0; i < parts.Count; i++)
            {
                if (parts[i].Valid && MathF.Min(parts[i].Max.Z, wallHeight) > parts[i].Min.Z)
                    count++;
            }
        }
        // A full map budget must not assemble and allocate every remaining prop only
        // to discard it. Reject whole sources before transformation and atlas lookup.
        if (count > ViewPartLimit - _boxes.Count)
        {
            _mapRejectedParts += count;
            _geometryCache[uid] = new Geometry(key, null, count);
            return false;
        }
        // CMU14 - project upright source paint onto the same light coordinates as SpriteComponent.
        // The alien bush reaches row 32 exclusive and has zero sprite offset.
        float? sourceFoot = yaw == 0 && heightScale == 1f ? MetaData(uid).EntityPrototype?.ID switch
        {
            string plant when plant.StartsWith("CMPottedPlant", StringComparison.Ordinal) ||
                              plant.StartsWith("PottedPlant", StringComparison.Ordinal) => CMU3DPotStack.SourceFoot(plant),
            "RMCAlienBush1" => -.5f,
            _ => VegetationFoot(modelId)
        } : null;
        // The saved cacti_10 frame ends at row 28 instead of row 12.
        if (modelId == "CMU3DPlanetRMCCactus" && heightScale == 1f &&
            TryComp<SpriteComponent>(uid, out var cactus) &&
            cactus.AllLayers.Any(l => l.Visible && l.RsiState.Name == "cacti_10"))
            sourceFoot = -.375f;
        // CMU14 - the rotating cacti use their local upright axis for light.
        var rotatingCactus = modelId?.StartsWith("CMU3DPlanetRMCCact", StringComparison.Ordinal) == true;
        ReadOnlySpan<float> feet = default;
        if ((yaw == 0 || rotatingCactus) && heightScale == 1f && sourceFoot == null &&
            modelId != null && SceneryFeet.TryGetValue(modelId, out var offsets))
            feet = offsets;
        // CMU14 - connected terrain has a thin crown above a full-height band.
        // Round the band to a common center and half-height so its base stays on
        // the floor. Keep cutaways, fitted cutouts and distant shells separate.
        const float scale = CMU3DSceneEncoding.CoordinateScale;
        var bandTop = 0f;
        var extendCrown = false;
        if (heightScale == 1f && parts.Count is 9 or 15 &&
            parts[4].Label is "solid geological backing" or "canopy front and rear" &&
            parts[0].Label == "SE crown" && parts[0].Min.Z == parts[4].Max.Z && wallHeight >= parts[0].Max.Z)
        {
            const float halfScale = CMU3DSceneEncoding.HalfSizeScale;
            var bottom = parts[0].Min.Z;
            var top = parts[0].Max.Z;
            bandTop = MathF.Round(bottom * .5f * scale + 32768f) - 32768f;
            bandTop *= 2f / scale;
            var crownCenter = MathF.Round((bottom + top) * .5f * scale + 32768f) - 32768f;
            var crownHalf = MathF.Round((top - bottom) * .5f * halfScale) / halfScale;
            extendCrown = crownCenter / scale - crownHalf > bandTop;
        }
        var assembly = new List<CMU3DSceneBox>(count);
        foreach (var part in parts)
        {
            if (!part.Valid)
                continue;
            var max = part.Max;
            max.Z = MathF.Min(max.Z, wallHeight);
            if (max.Z <= part.Min.Z)
                continue;
            var min = part.Min;
            min.Z *= heightScale;
            max.Z *= heightScale;
            var center = (min + max) / 2;
            var rotated = new Vector3(center.X * cosine - center.Y * sine,
                center.X * sine + center.Y * cosine, center.Z);
            var surface = part.Surface is { } surfaceId ? _prototypes.Index(surfaceId).AtlasIndex : (byte) 0;
            if (part.Surface?.Id == CMU3DTerrainCutout.BorderSide && part.Label.StartsWith(CMU3DTerrainCutout.IntakePrefix, StringComparison.Ordinal) &&
                View != null)
                surface = View.SurfaceLibrary.IntakeSurface(part.Label, surface);
            var foot = feet.IsEmpty ? sourceFoot : SceneryFoot(feet, part.Label);
            // CMU14 - these front strips retain the source rows along local Y + Z.
            // Vase art is grounded at painted row 22 of a 32-pixel frame.
            if (surface != 0 && part.SurfaceAxis == CMU3DSurfaceAxis.XZ && heightScale == 1f)
            {
                foot = modelId switch
                {
                    "CMU3DPlanetRMCFlowerVase" or "CMU3DPlanetRMCFlowerVaseBlue" or
                    "CMU3DPlanetBlueVaseOverHorizonFlower" => -.1875f,
                    "CMU3DPlanetStoneGrave" or "CMU3DPlanetWoodenGrave" or "CMU3DPlanetBonfire" => min.Y,
                    _ => foot
                };
            }
            // Spires and mineral faces retain their original compressed height in the model.
            var rise = !feet.IsEmpty && part.Label.StartsWith("mineral ", StringComparison.Ordinal)
                ? (modelId!.Contains("Stalagmite", StringComparison.Ordinal) ? .98f : .65f) : 1f;
            var half = (max - min) / 2;
            if (bandTop > 0 && min.Z == 0 && max.Z == parts[0].Min.Z)
                rotated.Z = half.Z = bandTop * .5f;
            else if (extendCrown && min.Z == parts[0].Min.Z && max.Z == parts[0].Max.Z)
            {
                // Extend only the underside by one center step in each term.
                // The upper surface, its corner art and the tile footprint stay fixed.
                rotated.Z -= 1f / scale;
                half.Z += 1f / scale;
            }
            // CMU14 - reserve planar projection codes 8..127 for whole geological shells only.
            var wrap = parts.Count == 1 && part.Label == "distant geological shell" && surface != 0;
            if (wrap && max.Z < part.Max.Z * heightScale)
            {
                surface = 0;
                wrap = false;
            }
            byte crownSteps = 0;
            if (wrap)
            {
                // Match the packed near-wall footing and vertical texture span.
                // Match the two independently quantized terms of the nearby crown.
                var body = MathF.Round((max.Z - .018f) * .5f * scale + 32768f) - 32768f;
                var cap = MathF.Round((max.Z - .009f) * scale + 32768f) - 32768f;
                var topSteps = cap + MathF.Round(.009f * CMU3DSceneEncoding.HalfSizeScale) * .5f;
                rotated.Z = half.Z = topSteps * .5f / scale;
                crownSteps = (byte) (topSteps - 2 * body);
            }
            assembly.Add(new CMU3DSceneBox(rotated, half, yaw + part.YawRadians, part.Color * tint, uid, part.Shape,
                surface, wrap ? CMU3DSurfaceAxis.Floor : part.SurfaceAxis,
                (max.Z - min.Z) / ((part.Max.Z - part.Min.Z) * heightScale), part.SurfaceFlipU)
                { Pitch = part.PitchRadians, Unshaded = part.Unshaded,
                    GeologicalCrownSteps = crownSteps,
                    GeologicalCrown = wrap && parts is GeologicalShell shell
                        ? shell.Crown with { Tint = shell.Crown.Tint * tint } : null,
                    SpriteLightOffset = part.PitchRadians == 0 && part.YawRadians == 0 &&
                        (surface == 0 || part.SurfaceAxis != CMU3DSurfaceAxis.XY)
                        ? center.Z / rise - center.Y + foot : null,
                    SpriteLightRise = rise,
                    HunterGlowThreshold = part.SurfaceAxis == CMU3DSurfaceAxis.XY && surface != 0 &&
                        part.Shape == CMU3DPartShape.Box && part.PitchRadians == 0 ? glowThreshold : null,
                    CaveBoardTop = receivesBoardCover && part.Shape == CMU3DPartShape.Box,
                    StairTread = receivesRemains && surface != 0 && part.Shape == CMU3DPartShape.Box &&
                        part.SurfaceAxis == CMU3DSurfaceAxis.XY && part.PitchRadians == 0,
                    WallCrown = receivesWallStains && surface != 0 && part.Shape == CMU3DPartShape.Box &&
                        part.SurfaceAxis == CMU3DSurfaceAxis.XY && part.PitchRadians == 0 });
        }
        if (assembly.Count > 0 && _cachedParts + assembly.Count <= ScenePartLimit * 2)
        {
            _geometryCache[uid] = new Geometry(key, assembly, assembly.Count);
            _cachedParts += assembly.Count;
        }
        AppendGeometry(assembly, position);
        return true;
    }

    private void SelectEntity(EntityUid? uid)
    {
        _selected = uid;
        _selectedModel = null;
        if (_window is not { } window)
            return;
        window.Inspect.Disabled = true;
        if (uid is not { } entity || !TryComp(entity, out MetaDataComponent? meta))
        {
            window.Selection.Text = Loc.GetString("cmu-3d-live-select");
            return;
        }
        var prototype = meta.EntityPrototype?.ID ?? "?";
        var match = _catalog?.Resolve(prototype);
        if (_catalog?.HasRandomSpriteVariants(prototype) == true)
            match = TryComp(entity, out RandomSpriteComponent? random)
                ? CMU3DShepTrees.Resolve(_catalog, prototype, random.Selected)
                : null;
        if (TryComp(entity, out DoorComponent? door))
            match = _catalog?.WithDoorState(match, door.State);
        if (TryComp(entity, out FoldableComponent? folded))
            match = _catalog?.WithFoldState(match, folded.IsFolded);
        if (match is { } bed && IsFieldBed(bed.Model.ID) &&
            (!bed.Exact || !HasComp<FoldableComponent>(entity) || !TryComp<SpriteComponent>(entity, out var bedSprite) ||
             !MatchesFieldBed(bedSprite, bed.Model)))
            match = null;
        if (match is { } medical && TryComp<SpriteComponent>(entity, out var medicalSprite))
            match = MedicalStoragePose(_catalog!, medicalSprite, medical);
        if (match is { } cabinet && cabinet.Model.ID.StartsWith("CMU3DFireCabinet", StringComparison.Ordinal))
            match = TryComp<SpriteComponent>(entity, out var sprite) ? FireCabinetPose(_catalog!, cabinet, entity, sprite) : null;
        if (match is { } camera && camera.Model.ID.StartsWith("CMU3DMapShipCameraSweep", StringComparison.Ordinal))
            match = TryComp<SpriteComponent>(entity, out var cameraSprite) ? ShipCameraPose(_catalog!, camera, entity, cameraSprite) : null;
        match = _catalog?.WithDirection(match, (float) _transform.GetWorldRotation(entity).Theta);
        _selectedModel = match?.Model.ID;
        window.Selection.Text = Loc.GetString("cmu-3d-live-selected", ("prototype", prototype),
            ("model", _selectedModel ?? Loc.GetString("cmu-3d-live-no-model")));
        window.Inspect.Disabled = _selectedModel == null;
    }

    public override void Shutdown()
    {
        _admins.AdminStatusUpdated -= OnAdminStatusUpdated;
        ShutdownCaptureBinding();
        Close();
        base.Shutdown();
    }
}

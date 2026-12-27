using System.Numerics;
using Content.Client.CMU14.Lighting.Configuration;
using Content.Client.Power.Components;
using Content.Client.CMU14.ZLevels.Lighting;
using Content.Shared._RMC14.Areas;
using Robust.Shared.Timing;
using Content.Client.Viewport;
using Content.Shared.CCVar;
using Content.Shared.CMU14.Lighting;
using Content.Shared.VendingMachines.Components;
using Robust.Client.GameObjects;
using Robust.Client.Graphics;
using Robust.Shared.ComponentTrees;
using Robust.Shared.Configuration;
using Robust.Shared.Graphics;
using Robust.Shared.Map;
using Robust.Shared.Prototypes;
using SixLabors.ImageSharp;
using SixLabors.ImageSharp.PixelFormats;
using Color = Robust.Shared.Maths.Color;

namespace Content.Client.CMU14.Lighting;

/// <summary>Owns only presentation resources. Never writes to gameplay lights or visibility.</summary>
public sealed partial class CinematicLightingSystem : EntitySystem
{
    [Dependency] private IConfigurationManager _config = default!;
    [Dependency] private IOverlayManager _overlays = default!;
    [Dependency] private IPrototypeManager _prototypes = default!;
    [Dependency] private SharedLightTreeSystem _lightTree = default!;
    [Dependency] private SharedTransformSystem _transform = default!;
    [Dependency] private EntityLookupSystem _lookup = default!;
    [Dependency] private CinematicReactiveLightSystem _reactive = default!;

    private readonly HashSet<Entity<SharedPointLightComponent, TransformComponent>> _lights = new();
    private readonly HashSet<Entity<CMUCinematicEmitterComponent>> _equipment = new();
    private readonly HashSet<EntityUid> _seen = new();
    [Dependency] private AreaSystem _areas = default!;
    [Dependency] private IGameTiming _timing = default!;
    private CinematicLightingBudget _budget;
    internal bool Reduced => _budget.Reduced;
    private int _flashes;
    private int _candidates;
    private int _limit;
    internal float BudgetBlend { get; private set; }
    private bool _suppressFlashes;
    [Dependency] private Robust.Client.Player.IPlayerManager _player = default!;
    private CameraContext? _camera;
    private long? _activeViewport;
    private CinematicLightingOverlay? _overlay;
    private CinematicSurfaceLightingOverlay? _surfaceOverlay;
    private CinematicWaterSurfaceOverlay? _waterOverlay;
    private CinematicShadowOverlay? _shadowOverlay;
    private CinematicIrradianceOverlay? _irradianceOverlay;
    public CinematicLightingQuality Quality { get; private set; }
    public CinematicLightingStatistics LastFrame { get; internal set; }
    internal CinematicLightingControls Controls { get; } = new();
    internal IReadOnlyList<CinematicLightSource> Sources => _overlay?.Sources ?? Array.Empty<CinematicLightSource>();
    internal CinematicRenderContext? CaptureFrame => _overlay?.CaptureFrame;

    internal void CaptureDebug(Action<string, Image<Rgba32>> capture) =>
        _overlay?.CaptureDebug(capture);

    public override void Initialize()
    {
        base.Initialize();
        InitializeWater();
        _prototypes.PrototypesReloaded += ReloadLighting;
        Subs.CVar(_config, CCVars.CMUCinematicLighting, OnQualityChanged, true);
    }

    private void ReloadLighting(PrototypesReloadedEventArgs args)
    {
        // Shader instances and cached masks belong to the old prototype generation.
        if (Quality.Level != 0 && (args.WasModified<ShaderPrototype>() || args.WasModified<LightMaskPrototype>()
            || args.WasModified<CMUCinematicLightProfilePrototype>() || args.WasModified<CMUCinematicEmissionMaskPrototype>()
            || args.WasModified<CMUCinematicMaterialPrototype>()))
            OnQualityChanged(Quality.Level);
    }

    private void OnQualityChanged(int value)
    {
        Quality = CinematicLightingQuality.For(value);
        _budget = default;
        BudgetBlend = 0f;
        _flashes = _candidates = 0;
        RemoveOverlay();
        _reactive.Clear();
        if (Quality.Level != 0)
        {
            _overlay = new CinematicLightingOverlay(EntityManager, this);
            _overlays.AddOverlay(_overlay);
            if (Quality.Irradiance)
            {
                _irradianceOverlay = new CinematicIrradianceOverlay(_overlay);
                _overlays.AddOverlay(_irradianceOverlay);
            }
            if (Quality.SurfaceEffects)
            {
                _surfaceOverlay = new CinematicSurfaceLightingOverlay(_overlay);
                _overlays.AddOverlay(_surfaceOverlay);
                _waterOverlay = new CinematicWaterSurfaceOverlay(_overlay);
                _overlays.AddOverlay(_waterOverlay);
                _shadowOverlay = new CinematicShadowOverlay(_overlay);
                _overlays.AddOverlay(_shadowOverlay);
            }
        }
        LastFrame = default;
    }

    public override void Shutdown()
    {
        _prototypes.PrototypesReloaded -= ReloadLighting;
        RemoveOverlay();
        _activeViewport = null;
        base.Shutdown();
    }

    private void RemoveOverlay()
    {
        if (_shadowOverlay != null)
        {
            _overlays.RemoveOverlay(_shadowOverlay);
            _shadowOverlay.Dispose();
            _shadowOverlay = null;
        }
        if (_waterOverlay != null)
        {
            _overlays.RemoveOverlay(_waterOverlay);
            _waterOverlay.Dispose();
            _waterOverlay = null;
        }
        if (_irradianceOverlay != null)
        {
            _overlays.RemoveOverlay(_irradianceOverlay);
            _irradianceOverlay.Dispose();
            _irradianceOverlay = null;
        }
        if (_surfaceOverlay != null)
        {
            _overlays.RemoveOverlay(_surfaceOverlay);
            _surfaceOverlay.Dispose();
            _surfaceOverlay = null;
        }
        if (_overlay == null)
            return;
        // OverlayManager.RemoveOverlay does not call Dispose in this engine revision.
        _overlays.RemoveOverlay(_overlay);
        _overlay.Dispose();
        _overlay = null;
    }

    // A vehicle can move the occupant to another grid or change the eye target
    // while keeping the same Clyde viewport, render size and even the same map.
    internal readonly record struct CameraContext(MapId Map, EntityUid? Parent, EntityUid? Target, bool InVehicle);

    private void UpdateCamera(IClydeViewport viewport)
    {
        if (viewport.Eye is not { } view || view.Position.MapId == MapId.Nullspace)
            return;

        var user = _player.LocalEntity;
        var camera = new CameraContext(view.Position.MapId,
            TryComp(user, out TransformComponent? xform) ? xform.ParentUid : null,
            TryComp(user, out EyeComponent? eye) ? eye.Target : null,
            HasComp<Content.Shared._RMC14.Vehicle.VehicleViewToggleComponent>(user));
        if (_camera == camera)
            return;

        if (_camera != null)
        {
            _overlay?.ResetCamera();
            _reactive.Clear();
            _budget = default;
            BudgetBlend = 0f;
            _candidates = _flashes = 0;
        }
        _camera = camera;
    }

    public ViewportScope BeginViewport(IClydeViewport viewport)
    {
        if (_activeViewport == null)
        {
            UpdateCamera(viewport);
            LastFrame = default;
        }
        var previous = _activeViewport;
        _activeViewport = viewport.Id;
        return new ViewportScope(this, previous);
    }

    public bool IsEligible(IClydeViewport viewport, ILightManager lights)
    {
        var eye = viewport.Eye;
        return Quality.Level > 0 && _activeViewport == viewport.Id && eye is { DrawLight: true }
            && lights.Enabled && lights.DrawLighting
            && !_overlays.HasOverlay<Content.Client._RMC14.NightVision.HalfNightVisionBrightnessOverlay>()
            && (eye is not ScalingViewport.ZEye zEye || zEye.Depth == 0);
    }

    internal void CollectSources(MapId map, Box2 bounds, IEye eye, List<CinematicLightSource> sources)
    {
        _budget.Update(Quality.Irradiance && _config.GetCVar(CCVars.CMUCinematicAdaptive),
            (float) _timing.RealFrameTime.TotalSeconds, _candidates, _flashes, LastFrame.Projections);
        // Keep the larger list just during the transition. Power loss and visibility still
        // take effect immediately: this blend never retains a source across frames.
        var step = Math.Clamp((float) _timing.RealFrameTime.TotalSeconds * 4f, 0f, 0.2f);
        BudgetBlend = Math.Clamp(BudgetBlend + (Reduced ? step : -step), 0f, 1f);
        _limit = BudgetBlend >= 1f ? Quality.Sources / 2 : Quality.Sources;
        _suppressFlashes = _config.GetCVar(CCVars.ReducedMotion) || _config.GetCVar(CCVars.DisableFlashEffect);
        _flashes = _candidates = 0;
        sources.Clear();
        _seen.Clear();
        _lights.Clear();
        _lightTree.QueryAabb(_lights, map, bounds);
        foreach (var light in _lights)
        {
            if (TryComp<CMUCinematicEmitterComponent>(light.Owner, out var emitter))
                AddSource(light.Owner, emitter, light.Comp2, light.Comp1, map, bounds, eye, sources);
            else if (Quality.Irradiance && HasComp<CMUProjectedLightComponent>(light.Owner))
                // Only consume the local, already clipped native projection. Do not query another level.
                AddSource(light.Owner, null, light.Comp2, light.Comp1, map, bounds, eye, sources);
        }

        // Non-light emissive screens use the spatial lookup, never a global entity enumeration.
        _equipment.Clear();
        _lookup.GetEntitiesIntersecting(map, bounds.Enlarged(3f), _equipment);
        foreach (var entity in _equipment)
        {
            if (_seen.Contains(entity.Owner) || !TryComp<TransformComponent>(entity, out var xform))
                continue;
            TryComp<PointLightComponent>(entity, out var light);
            AddSource(entity, entity.Comp, xform, light, map, bounds, eye, sources);
        }

        // One extra candidate fixes the boundary in score space. Two lamps trading
        // places reach zero contribution at the tie instead of swapping at full power.
        var half = Quality.Sources / 2;
        var reducedCutoff = sources.Count > half ? sources[half].Score : 0f;
        var cutoff = sources.Count > _limit ? sources[_limit].Score : 0f;
        if (sources.Count > _limit)
            sources.RemoveAt(_limit);
        if (cutoff <= 0f && BudgetBlend <= 0f)
            return;
        for (var i = 0; i < sources.Count; i++)
        {
            var source = sources[i];
            var gain = CinematicLightingGeometry.BudgetGain(source.Score, cutoff);
            if (BudgetBlend > 0f)
                gain = MathHelper.Lerp(gain, CinematicLightingGeometry.BudgetGain(source.Score, reducedCutoff), BudgetBlend);
            sources[i] = source with { Energy = source.Energy * gain };
        }
    }

    private void AddSource(
        EntityUid uid,
        CMUCinematicEmitterComponent? emitter,
        TransformComponent xform,
        SharedPointLightComponent? light,
        MapId map,
        Box2 bounds,
        IEye eye,
        List<CinematicLightSource> sources)
    {
        if (!_seen.Add(uid) || emitter is { Enabled: false } or { Intensity: <= 0f } || xform.MapID != map
            || !_prototypes.TryIndex(emitter?.Profile ?? new ProtoId<CMUCinematicLightProfilePrototype>("CMUAperture"), out var profile))
            return;

        if (_suppressFlashes && (profile.PulseDuration > 0f || profile.ID == "CMUBeacon"))
            return;
        if (profile.MountProfiles.TryGetValue(xform.LocalRotation.GetCardinalDir(), out var mountedId)
            && _prototypes.TryIndex(mountedId, out var mounted))
            profile = mounted;

        // A vending display is powered independently of the optional native bulb.
        // Match VendingMachineSystem's live state, including server power changes.
        var vendorDisplay = false;
        if (profile.Shape == CMUCinematicSourceShape.EmissiveSurface
            && !profile.RequireLight && TryComp<VendingMachineComponent>(uid, out var vendor))
        {
            vendorDisplay = true;
            if (vendor.Broken || light is { ContainerOccluded: true }
                || TryComp<ApcPowerReceiverComponent>(uid, out var receiver) && !receiver.Powered)
                return;

            if (light is { Enabled: false } or { Energy: <= 0f } or { Radius: <= 0f })
                light = null;
        }

        if (light is null && profile.RequireLight || light is { Enabled: false } or { ContainerOccluded: true }
            || light is { Energy: <= 0f } or { Radius: <= 0f })
            return;

        if (profile.RequirePower && TryComp<ApcPowerReceiverComponent>(uid, out var power)
            && (power.PowerDisabled || power.NeedsPower && !power.Powered))
            return;

        // Cabin lights use an editor-only marker. Its sprite is deliberately hidden
        // in play, while the native light still illuminates the interior.
        var cabinMarker = profile.ID == "CMUCabinLight" && light != null && HasComp<Content.Client.Markers.MarkerComponent>(uid);
        TryComp<SpriteComponent>(uid, out var sprite);
        if (cabinMarker)
            sprite = null;
        if (sprite != null)
        {
            if (!sprite.Visible || sprite.Color.A <= 0.01f)
                return;
            if (sprite.ContainerOccluded)
            {
                // Hands may hide the standalone item sprite while explicitly passing its light.
                // Retain that native light, but never draw a second item sprite over the actor.
                if (light == null || light.ContainerOccluded)
                    return;
                sprite = null;
            }
        }

        // Do not let an opt-in item disclose a hidden wearer, ghost, or special visibility layer.
        var current = uid;
        for (var depth = 0; depth < 16; depth++)
        {
            if (TryComp<MetaDataComponent>(current, out var metadata) && metadata.VisibilityMask != 1)
                return;
            if ((current != uid || !cabinMarker) && TryComp<SpriteComponent>(current, out var parentSprite)
                && (!parentSprite.Visible || parentSprite.Color.A <= 0.01f))
                return;
            if (profile.FollowParentLight && current != uid
                && TryComp<PointLightComponent>(current, out var parentLight)
                && (!parentLight.Enabled || parentLight.ContainerOccluded))
                return;
            if (profile.RequirePower && TryComp<ApcPowerReceiverComponent>(current, out var parentPower)
                && (parentPower.PowerDisabled || parentPower.NeedsPower && !parentPower.Powered))
                return;
            if (!TryComp<TransformComponent>(current, out var parent) || parent.ParentUid == EntityUid.Invalid
                || parent.ParentUid == xform.GridUid || parent.ParentUid == xform.MapUid)
                break;
            current = parent.ParentUid;
        }

        var (position, rotation) = _transform.GetWorldPositionRotation(xform);
        var entityPosition = position;
        if (light != null)
        {
            var offset = rotation.RotateVec(light.Offset);
            if (profile.FollowParentLight && TryComp<PointLightComponent>(xform.ParentUid, out var fixture)
                && TryComp<TransformComponent>(xform.ParentUid, out var fixtureXform))
                offset += _transform.GetWorldRotation(fixtureXform).RotateVec(fixture.Offset);
            position += offset;
            // Preserve Clyde's exact point. RMC map fixtures can be just 0.005m outside a
            // wall face; a blind "outward" bias can move them into the adjacent wall.
        }
        // RMC wall fixtures move their sprite independently of the physical light point.
        // Extract bloom at the rendered sprite, while spill still originates at the native light.
        var emissionPosition = position;
        if (sprite != null && !profile.ProceduralEmission)
            emissionPosition = entityPosition + (sprite.NoRotation ? -eye.Rotation : rotation).RotateVec(sprite.Offset);
        emissionPosition += rotation.RotateVec(emitter?.EmissionOffset ?? Vector2.Zero);
        var radius = Math.Clamp(vendorDisplay ? profile.Radius : MathF.Min(light?.Radius ?? profile.Radius, profile.Radius), 0.15f, 7f);
        var coverage = Quality.Irradiance
            ? CinematicLightingGeometry.Coverage(bounds, position, radius)
            : CinematicLightingGeometry.Coverage(bounds, emissionPosition, Math.Max(profile.EmissionSize.Length(), 0.5f));
        if (coverage <= 0f)
            return;

        var pulse = emitter == null ? 1f : _reactive.GetPulse(emitter, profile);
        var energy = CinematicReactiveLightSystem.LightEnergy(profile.ID, light?.Energy ?? 1f)
            * Math.Clamp(emitter?.Intensity ?? 1f, 0f, 3f) * pulse;
        if (!float.IsFinite(energy) || energy <= 0.001f)
            return;

        _candidates++;
        if (profile.PulseDuration > 0f)
            _flashes++;
        var targetColor = light?.Color ?? profile.Color;
        var saturation = MathF.Max(targetColor.R, MathF.Max(targetColor.G, targetColor.B))
            - MathF.Min(targetColor.R, MathF.Min(targetColor.G, targetColor.B));
        var tint = profile.Tint * (1f - Math.Clamp((saturation - 0.08f) / 0.3f, 0f, 1f));
        var style = profile.Color;
        if (tint > 0f && profile.ID is ("CMUFixture" or "CMUTechnicalFixture" or "CMUIndustrial")
            && _areas.TryGetArea(xform.Coordinates, out _, out var area))
            style = AreaTint(area.ID, style);
        // Keep saturated alert colours and blue fixtures intact.
        if (targetColor.B > targetColor.R + 0.035f && style.R > style.B)
            tint = 0f;
        targetColor = new Color(MathHelper.Lerp(targetColor.R, style.R, tint),
            MathHelper.Lerp(targetColor.G, style.G, tint),
            MathHelper.Lerp(targetColor.B, style.B, tint), targetColor.A);
        var color = _reactive.GetColor(uid, targetColor);
        // Match the native mask even when a portable fixture is rotated off the grid axes.
        var maskRotation = light == null ? Angle.Zero : SharedPointLightSystem.GetMaskWorldRotation(light, rotation);
        var distance = Vector2.DistanceSquared(position, eye.Position.Position + eye.Offset);
        // Local screens have no native light to fall back on. A large street light
        // outside the room must not displace a whole row of visible displays.
        var screen = profile.Shape == CMUCinematicSourceShape.EmissiveSurface;
        var reach = screen ? Math.Max(7f, radius) : radius;
        var score = coverage * (1f + Math.Clamp(profile.Priority, 0, 5)) * energy * reach / (1f + distance * 0.105f);
        var source = new CinematicLightSource(uid, position, emissionPosition, radius, color, energy,
            maskRotation, light?.LightMask, profile, score, xform.GridUid, sprite, entityPosition, rotation,
            light?.Color ?? Color.Black, light?.Radius ?? 0f, light?.Energy ?? 0f,
            light?.Falloff ?? 1f, light?.CurveFactor ?? 1f)
            { HeadlightSpread = emitter?.HeadlightSpread ?? 0.5f, HeadlightForward = emitter?.HeadlightForward ?? Vector2.Zero }; // RuMC edit

        // Insertion into a bounded array gives stable priority and avoids sorting an unbounded light set.
        var index = sources.Count;
        while (index > 0 && (sources[index - 1].Score < score
            || sources[index - 1].Score == score && sources[index - 1].Uid.Id > uid.Id))
            index--;
        if (index > _limit)
            return;
        if (profile.PulseDuration > 0f && _flashes > _limit / 4)
        {
            var remaining = _limit / 4;
            for (var i = 0; i < sources.Count; i++)
            {
                if (sources[i].Profile.PulseDuration <= 0f || --remaining > 0)
                    continue;
                if (index > i)
                    return;
                sources.RemoveAt(i);
                break;
            }
        }
        sources.Insert(index, source);
        if (sources.Count > _limit + 1)
            sources.RemoveAt(sources.Count - 1);
    }

    internal static Color AreaTint(string area, Color fallback)
    {
        if (area.StartsWith("RMCAreaAlmayerMedical", StringComparison.Ordinal)
            || area is "AU14AreaStableGarrisonMedbay" or "CMUAreaVigilanceMedical")
            return new Color(0.83f, 0.95f, 1f);
        if (area is "AU14AreaUSSGeorgeBushGeneralCrewQuarters" or "CMUAreaVigilanceDorms")
            return new Color(1f, 0.85f, 0.67f);
        if (area.StartsWith("RMCAreaAlmayerEngineering", StringComparison.Ordinal)
            || area == "CMUAreaVigilanceEngineering")
            return new Color(1f, 0.75f, 0.49f);
        return fallback;
    }

    public readonly struct ViewportScope : IDisposable
    {
        private readonly CinematicLightingSystem? _system;
        private readonly long? _previous;
        internal ViewportScope(CinematicLightingSystem system, long? previous)
        {
            _system = system;
            _previous = previous;
        }
        public void Dispose()
        {
            if (_system != null)
                _system._activeViewport = _previous;
        }
    }
}

internal readonly record struct CinematicLightSource(
    EntityUid Uid,
    Vector2 Position,
    Vector2 EmissionPosition,
    float Radius,
    Color Color,
    float Energy,
    Angle Rotation,
    ProtoId<LightMaskPrototype>? Mask,
    CMUCinematicLightProfilePrototype Profile,
    float Score,
    EntityUid? Grid,
    SpriteComponent? Sprite,
    Vector2 EntityPosition,
    Angle EntityRotation,
    Color NativeColor,
    float NativeRadius,
    float NativeEnergy,
    float NativeFalloff,
    float NativeCurveFactor)
{
    // Native replacement is bounded to Radius too. No pass samples the discarded outer ring.
    public float GeometryRadius => Radius;
    public Vector2? LuminousPosition { get; init; }
    public Vector2 LuminousAxis { get; init; }
    public float LuminousSpan { get; init; }
    public float HeadlightSpread { get; init; } = 0.5f; // RuMC edit
    public Vector2 HeadlightForward { get; init; } // RuMC edit
}

public readonly record struct CinematicLightingStatistics(
    int Quality,
    int Sources,
    int AtmosphereSources,
    int OccluderEdges,
    int MeshRebuilds,
    int Targets,
    long TargetBytes,
    double CpuMilliseconds)
{
    public int AtlasUpdates { get; init; }
    public int ProjectionBuilds { get; init; }
    public int Candidates { get; init; }
    public int Detailed { get; init; }
    public int Projections { get; init; }
    public int Batched { get; init; }
    public int Batches { get; init; }
}

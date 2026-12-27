using System.Numerics;
using Content.Client.Animations;
using Content.Client.CMU14.PlanetSky;
using Content.Shared.CCVar;
using Content.Shared.CMU14.Lighting;
using Robust.Shared.Configuration;
using Robust.Shared.Timing;

namespace Content.Client.CMU14.Lighting;

/// <summary>Reuses native muzzle/explosion entities and the replicated light state; sends no messages.</summary>
public sealed partial class CinematicReactiveLightSystem : EntitySystem
{
    private const string MuzzleProfile = "CMUMuzzleFlash";
    private const string LauncherProfile = "CMULauncherFlash";

    [Dependency] private CMUCombatParticleSystem _particles = default!;
    [Dependency] private IGameTiming _timing = default!;
    [Dependency] private IConfigurationManager _config = default!;
    private readonly Dictionary<EntityUid, ColorState> _colors = new();

    public override void Initialize()
    {
        base.Initialize();
        SubscribeLocalEvent<CMUCinematicEmitterComponent, ComponentStartup>(OnStartup);
        SubscribeLocalEvent<CMUCinematicEmitterComponent, ComponentShutdown>(OnShutdown);
    }

    private void OnStartup(Entity<CMUCinematicEmitterComponent> entity, ref ComponentStartup args)
    {
        entity.Comp.PulseStarted = _timing.CurTime;
    }

    private void OnShutdown(Entity<CMUCinematicEmitterComponent> entity, ref ComponentShutdown args)
    {
        _colors.Remove(entity.Owner);
    }

    /// <summary>Called where the existing client muzzle light has actually been configured.</summary>
    public void MuzzleFlash(EntityUid uid, EntityUid gun)
    {
        if (_config.GetCVar(CCVars.CMUCinematicLighting) == 0)
            return;

        // Use the cached family lookup, independent of the particle quality and the
        // first-person prediction path. The base-game RPG-7 is outside the RMC tree.
        var launcher = MetaData(gun).EntityPrototype is { } weapon
            && (weapon.ID == "WeaponLauncherRocket" || _particles.HasBackblast(weapon.ID));
        var emitter = EnsureComp<CMUCinematicEmitterComponent>(uid);
        emitter.NetSyncEnabled = false;
        emitter.Profile = launcher ? LauncherProfile : MuzzleProfile;
        // TrackUser places this effect at the barrel tip. Undo its actual local
        // displacement before positioning the nozzle 0.4 m behind the shooter,
        // matching CMUCombatParticles.Backblast in open space. The native light
        // and the small forward flash stay at the original muzzle position.
        var tip = launcher && TryComp<TrackUserComponent>(uid, out var track) && track.User == gun
            ? track.Offset : Vector2.Zero;
        emitter.EmissionOffset = launcher ? -tip - Vector2.UnitX * 0.4f : Vector2.Zero;
        emitter.PulseStarted = _timing.CurTime;
        EntityManager.System<CinematicLightingCaptureSystem>().OnMuzzleFlash();
    }

    // The effect transform follows the tracked barrel. The independent mask
    // rotation of the native point light is usually zero even on a moving turret.
    internal static Vector3 MuzzleAxis(in CinematicLightSource source) =>
        MuzzleAxis(source.Profile.ID, source.EntityRotation);

    internal static Vector3 MuzzleAxis(string profile, Angle rotation)
    {
        return profile switch
        {
            MuzzleProfile => new Vector3(rotation.ToVec(), 0f),
            LauncherProfile => new Vector3(-rotation.ToVec(), 1f),
            _ => Vector3.Zero,
        };
    }

    // Leave weak flashes linear. Bright explosions have a smooth shoulder so their
    // native peak and subsequent falloff stay distinct inside the HDR light budget.
    internal static float LightEnergy(string profile, float native)
    {
        if (profile != "CMUExplosion" || native <= 1f || !float.IsFinite(native))
            return Math.Clamp(native, 0f, 3f);
        return 3f - 4f / (native + 1f);
    }

    public float GetPulse(CMUCinematicEmitterComponent emitter, CMUCinematicLightProfilePrototype profile)
    {
        // The explosion system already animates both native energy and radius.
        // A second decay here would cut off the flash while the shock wave expands.
        if (profile.PulseDuration <= 0f || profile.ID == "CMUExplosion")
            return 1f;
        return emitter.PulseStarted is { } started
            ? CinematicLightingGeometry.Pulse((float) (_timing.CurTime - started).TotalSeconds, profile.PulseDuration)
            : 0f;
    }

    public Color GetColor(EntityUid uid, Color target)
    {
        var now = _timing.CurTime;
        if (!_colors.TryGetValue(uid, out var state))
        {
            if (_colors.Count >= 256)
                _colors.Clear();
            _colors[uid] = new ColorState(target, now);
            return target;
        }

        var factor = 1f - MathF.Exp(-12f * Math.Clamp((float) (now - state.Time).TotalSeconds, 0f, 1f));
        var color = new Color(
            MathHelper.Lerp(state.Color.R, target.R, factor),
            MathHelper.Lerp(state.Color.G, target.G, factor),
            MathHelper.Lerp(state.Color.B, target.B, factor), target.A);
        _colors[uid] = new ColorState(color, now);
        return color;
    }

    public void Clear() => _colors.Clear();
    private readonly record struct ColorState(Color Color, TimeSpan Time);
}

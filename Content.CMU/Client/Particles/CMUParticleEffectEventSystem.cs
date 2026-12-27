// Ported from RMC-14 (https://github.com/RMC-14/RMC-14/pull/11402), itself a port of funky-station/forky-station#67. MIT.
using Content.Client.CMU14.Weapons.LaserBeam;
using Content.Shared.CMU14.Particles;
using Content.Shared.Projectiles;
using Robust.Shared.Map;
using Robust.Shared.Prototypes;
using Robust.Shared.Utility;

namespace Content.Client.CMU14.Particles;

public sealed partial class CMUParticleEffectEventSystem : EntitySystem
{
    [Dependency] private IComponentFactory _compFactory = default!;
    [Dependency] private CMULaserBeamSystem _laserBeam = default!;
    [Dependency] private ParticleSystem _particles = default!;
    [Dependency] private IPrototypeManager _prototype = default!;
    [Dependency] private ParticleTileColorSystem _tileColor = default!;

    private static readonly ProtoId<ParticleEffectPrototype> ImpactSmoke = "CMUImpactSmoke";
    private static readonly ProtoId<ParticleEffectPrototype> ImpactFlash = "CMUImpactFlash";
    private static readonly ProtoId<ParticleEffectPrototype> BloodSpray = "CMUParticleBloodSplatterSpray";

    private readonly Dictionary<NetEntity, List<ActiveEmitter>> _bySource = new();

    public override void Initialize()
    {
        base.Initialize();
        SubscribeAllEvent<CMUParticleEffectEvent>(OnParticleEffect);
        SubscribeAllEvent<CMUParticleEffectStopEvent>(OnParticleEffectStop);
        SubscribeAllEvent<CMUParticleEffectBatchEvent>(OnParticleEffectBatch);
        _particles.Cleared += _bySource.Clear;
    }

    private void OnParticleEffect(CMUParticleEffectEvent ev)
    {
        var color = ev.Color;
        if (ev.TileTint &&
            _tileColor.GetTile(ev.Coords) is { } tile &&
            _tileColor.GetTileColor(tile) is { } tileColor)
        {
            color = new Color(tileColor.R * ev.Brightness, tileColor.G * ev.Brightness, tileColor.B * ev.Brightness);
        }

        List<ActiveEmitter>? sourceEmitters = null;
        if (ev.Source is { } source)
        {
            sourceEmitters = _bySource.GetOrNew(source);
            sourceEmitters.RemoveAll(e => e.Exhausted);
        }

        foreach (var effect in ev.Effects)
        {
            var overrides = GetOverrides(ev);
            var emitter = ev.Direction is { } direction
                ? _particles.CreateParticle(effect, ev.Coords, direction, color, overrides)
                : _particles.CreateParticle(effect, ev.Coords, color, overrides);

            if (emitter != null)
                sourceEmitters?.Add(emitter);
        }

        // CMU14: an energy shot's burn on the face of the structure it hit, half a tile back toward the shooter
        if (ev.Scorch && ev.Direction is { } toShooter)
        {
            var surface = new MapCoordinates(ev.Coords.Position + toShooter.ToVec() * 0.45f, ev.Coords.MapId);
            _laserBeam.SpawnScorch(surface, toShooter + Math.PI);
        }
    }

    private void OnParticleEffectStop(CMUParticleEffectStopEvent ev)
    {
        StopSource(ev.Source);
    }

    private void OnParticleEffectBatch(CMUParticleEffectBatchEvent ev)
    {
        foreach (var source in ev.Stops)
        {
            StopSource(source);
        }

        foreach (var effect in ev.Effects)
        {
            OnParticleEffect(effect);
        }

        foreach (var impact in ev.Impacts)
        {
            PlayImpact(impact);
        }
    }

    public override void Shutdown()
    {
        _particles.Cleared -= _bySource.Clear;
        _bySource.Clear();
        base.Shutdown();
    }

    private void StopSource(NetEntity source)
    {
        if (!_bySource.Remove(source, out var emitters))
            return;

        foreach (var emitter in emitters)
        {
            emitter.Exhausted = true;
        }
    }

    private static ParticleRuntimeOverrides? GetOverrides(CMUParticleEffectEvent ev)
    {
        if (ev.Duration == null && ev.Radius == null && ev.Count == null && ev.Spread == null && ev.Intensity == null)
            return null;

        return new ParticleRuntimeOverrides
        {
            Duration = ev.Duration,
            ShapeRadius = ev.Radius,
            MaxCount = ev.Count,
            SpreadAngle = ev.Spread,
            Intensity = ev.Intensity,
        };
    }

    private void PlayImpact(CMUImpactParticles impact)
    {
        if (impact.Surface is { } material)
            EntityManager.System<CMU14.Audio.CMUCombatReportSystem>().OnHardImpact(impact.Coords, material);

        var back = impact.Direction + Math.PI;
        if (impact.Projectile is { } projectile)
        {
            PlayProjectileImpact(impact, projectile, back);
            return;
        }

        if (impact.Blood is { } blood)
        {
            var bloodOverrides = new ParticleRuntimeOverrides { Intensity = impact.Intensity };
            _particles.CreateParticle(BloodSpray, impact.Coords, back, blood, bloodOverrides);
        }

        // An explicit projectile or debris prototype owns its hit. Only opted-in
        // materials replace the entire smoke/flash/debris group with a directed burst.
        if (!impact.NoSmoke && impact.Surface is { } surface &&
            surface is not (CMUImpactSurface.Flesh or CMUImpactSurface.None) &&
            (impact.Debris is not { } effect || _prototype.TryIndex(effect, out var debrisProto) && debrisProto.DirectionalImpact))
        {
            EntityManager.System<CMU14.PlanetSky.CMUCombatParticleSystem>()
                .Impact(impact.Coords, surface, impact.Direction, impact.Intensity);
            return;
        }

        if (impact.HitMob || impact.Blood != null)
            return;

        var impactOverrides = new ParticleRuntimeOverrides { Intensity = impact.Intensity };
        if (!impact.NoSmoke)
        {
            _particles.CreateParticle(ImpactSmoke, impact.Coords, back, overrides: impactOverrides);
            _particles.CreateParticle(ImpactFlash, impact.Coords, back, overrides: impactOverrides);
        }

        if (impact.Debris is { } debris)
            _particles.CreateParticle(debris, impact.Coords, back, overrides: impactOverrides);
    }

    private void PlayProjectileImpact(CMUImpactParticles impact, EntProtoId projectile, Angle back)
    {
        if (!_prototype.TryIndex(projectile, out var proto) ||
            !proto.TryGetComponent(out ParticleProjectileImpactComponent? comp, _compFactory))
        {
            return;
        }

        foreach (var effect in comp.Effects)
        {
            _particles.CreateParticle(effect, impact.Coords, back, comp.Color);
        }

        if (impact.HitMob)
            return;

        foreach (var effect in comp.SurfaceEffects)
        {
            _particles.CreateParticle(effect, impact.Coords, back, comp.Color);
        }
    }
}

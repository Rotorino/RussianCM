// Ported from RMC-14 (https://github.com/RMC-14/RMC-14/pull/11402), itself a port of funky-station/forky-station#67. MIT.
using Content.Shared.CMU14.Explosion;
using Content.Shared.CCVar;
using Robust.Shared.Configuration;
using System.Diagnostics.CodeAnalysis;
using System.Numerics;
using Content.Client.Explosion;
using Content.Client.CMU14.Timing;
using Content.Shared._RMC14.Explosion;
using Content.Shared._RMC14.Map;
using Content.Shared.CMU14.Particles;
using Content.Shared._RMC14.Water;
using Content.Shared.Explosion;
using Content.Shared.Explosion.Components;
using Robust.Client.Timing;
using Robust.Shared.Map;
using Robust.Shared.Prototypes;
using Robust.Shared.Random;

namespace Content.Client.CMU14.Particles.Visuals;

/// <summary>
/// Plays an explosion types particle set at the epicenter of its explosions
/// </summary>
public sealed partial class ExplosionParticleSystem : EntitySystem
{
    [Dependency] private IConfigurationManager _cfg = default!;
    [Dependency] private IComponentFactory _compFactory = default!;
    [Dependency] private ParticleSystem _particles = default!;
    [Dependency] private IPrototypeManager _prototype = default!;
    [Dependency] private IRobustRandom _random = default!;
    [Dependency] private RMCMapSystem _rmcMap = default!;
    [Dependency] private SharedMapSystem _mapSystem = default!;
    [Dependency] private IClientGameTiming _timing = default!;
    [Dependency] private ParticleTileColorSystem _tileColor = default!;
    [Dependency] private ITileDefinitionManager _tileDefinition = default!;
    [Dependency] private SharedTransformSystem _transform = default!;
    [Dependency] private RMCWaterSystem _water = default!;

    private static readonly TimeSpan MaxAge = TimeSpan.FromSeconds(1);

    public override void Initialize()
    {
        base.Initialize();
        SubscribeLocalEvent<ExplosionVisualsComponent, ComponentStartup>(OnExplosionStartup);
        SubscribeLocalEvent<ParticleExplosionOnSpawnComponent, ComponentStartup>(OnSpawnStartup);
    }

    private void OnExplosionStartup(Entity<ExplosionVisualsComponent> ent, ref ComponentStartup args)
    {
        if (!_prototype.TryIndex<ExplosionPrototype>(ent.Comp.ExplosionType, out var type))
            return;

        if (ent.Comp.Intensity.Count == 0)
            return;

        var stale = ent.Comp.CMUStartTime > TimeSpan.Zero && _timing.LastRealTime() - ent.Comp.CMUStartTime > MaxAge;
        var power = CMUExplosionVisuals.EpicenterPower(ent.Comp.Intensity, type.PowerPerIntensity);
        var pressure = type.PowerPerIntensity <= 0 || power < type.ShockWave.MinPower;
        if (ent.Comp.CMUParticlesOverride == null && type.Particles == null)
        {
            if (!_particles.ParticlesOff && !stale)
                EntityManager.System<CMU14.PlanetSky.CMUCombatParticleSystem>().Explosion(ent, null, pressure);
            return;
        }

        if ((ent.Comp.CMUParticlesOverride ?? type.Particles) is not { } particlesId ||
            !particlesId.TryGet(out var particles, _prototype, _compFactory))
        {
            return;
        }

        if (!particles.SmokeWave && TryComp(ent, out ExplosionVisualsTexturesComponent? textures))
            textures.CMUHideSmokeWave = true;

        if (stale || GetTier(particles, power) is not { } tier)
            return;

        // Overrides keep their full authored effect, including shaped charges.
        var burst = ent.Comp.CMUParticlesOverride == null && tier.BlastScale is > 0;
        PlayTier(tier, ent.Comp.Epicenter, ent.Comp.CMUDirection, burst ? ent : null, pressure);
    }

    private void OnSpawnStartup(Entity<ParticleExplosionOnSpawnComponent> ent, ref ComponentStartup args)
    {
        if (!_random.Prob(ent.Comp.Probability) ||
            !ent.Comp.Particles.TryGet(out var particles, _prototype, _compFactory) ||
            GetLowestTier(particles) is not { } tier)
        {
            return;
        }

        PlayTier(tier, _transform.GetMapCoordinates(ent));
    }

    private static ExplosionParticleTier? GetTier(ExplosionParticlesComponent particles, float power)
    {
        ExplosionParticleTier? best = null;
        foreach (var tier in particles.Tiers)
        {
            if (power >= tier.MinPower && (best == null || tier.MinPower > best.MinPower))
                best = tier;
        }

        return best ?? GetLowestTier(particles);
    }

    private static ExplosionParticleTier? GetLowestTier(ExplosionParticlesComponent particles)
    {
        ExplosionParticleTier? lowest = null;
        foreach (var tier in particles.Tiers)
        {
            if (lowest == null || tier.MinPower < lowest.MinPower)
                lowest = tier;
        }

        return lowest;
    }

    private void PlayTier(ExplosionParticleTier tier, MapCoordinates coords, Vector2? direction = null,
        Entity<ExplosionVisualsComponent>? burst = null, bool pressure = false)
    {
        // the explosion's map can be gone by the time its state reaches the client (round restart, test teardown)
        if (coords.MapId == MapId.Nullspace || !_mapSystem.MapExists(coords.MapId))
            return;

        if (direction is { } dir && dir.LengthSquared() > 0.0001f)
        {
            var normalized = Vector2.Normalize(dir);
            var angle = new Angle(normalized);
            foreach (var directional in tier.DirectionalEffects)
            {
                var at = coords.Offset(normalized * directional.Offset);
                _particles.CreateParticle(directional.Effect, at, angle + directional.Angle);
            }
        }

        var water = IsWater(coords);
        var tile = _tileColor.GetTile(coords);
        var effects = tier.Effects;
        var surface = false;
        if (water && tier.WaterEffects.Count > 0)
        {
            effects = tier.WaterEffects;
        }
        else if (!water && tile is { } surfaceTile && TryGetSurface(tier, surfaceTile, out var match))
        {
            effects = match.Effects;
            surface = true;
        }

        // Water and authored surfaces have their own spray. Land keeps CMU's tinted
        // debris while the wind simulation owns the plume, flash and hot streaks.
        var dynamicLand = burst != null && !water && !surface;
        if (dynamicLand)
        {
            if (!_particles.ParticlesOff && burst is { } explosion)
                EntityManager.System<CMU14.PlanetSky.CMUCombatParticleSystem>().Explosion(explosion, tier.BlastScale, pressure);
        }
        else
        {
            foreach (var effect in effects)
                _particles.CreateParticle(effect, coords);
        }

        if (!water && !surface)
        {
            var tileColor = tile is { } colorTile ? _tileColor.GetTileColor(colorTile) : null;
            foreach (var tinted in tier.TileColorEffects)
            {
                var color = tileColor is { } c
                    ? new Color(c.R * tinted.Brightness, c.G * tinted.Brightness, c.B * tinted.Brightness)
                    : tinted.Fallback;
                _particles.CreateParticle(tinted.Effect, coords, color);
            }
        }

        if (!dynamicLand && !water && tier.Flash is { } flash && !_cfg.GetCVar(CCVars.DisableFlashEffect))
            Spawn(flash, coords, rotation: _random.NextAngle());
    }

    private bool TryGetSurface(ExplosionParticleTier tier, Tile tile, [NotNullWhen(true)] out ExplosionParticleSurface? surface)
    {
        surface = null;
        var tileId = _tileDefinition[tile.TypeId].ID;
        foreach (var candidate in tier.Surfaces)
        {
            foreach (var surfaceTile in candidate.Tiles)
            {
                if (surfaceTile.Id != tileId)
                    continue;

                surface = candidate;
                return true;
            }
        }

        return false;
    }

    private bool IsWater(MapCoordinates coords)
    {
        var anchored = _rmcMap.GetAnchoredEntitiesEnumerator(coords);
        while (anchored.MoveNext(out var uid))
        {
            if (TryComp(uid, out RMCWaterComponent? water) && _water.CanCollide((uid, water), uid))
                return true;
        }

        return false;
    }
}

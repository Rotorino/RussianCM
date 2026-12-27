// Ported from RMC-14 (https://github.com/RMC-14/RMC-14/pull/11402), itself a port of funky-station/forky-station#67. MIT.
using Content.Shared._RMC14.Projectiles.Penetration;
using Content.Shared._RMC14.Weapons.Ranged.Prediction;
using Content.Shared._RMC14.Xenonids.Projectile;
using Content.Shared.Damage;
using Content.Shared.FixedPoint;
using Content.Shared.Mobs.Components;
using Content.Shared.Projectiles;
using Content.Shared.Weapons.Ranged.Systems;
using Robust.Shared.Network;
using Robust.Shared.Physics.Components;
using Robust.Shared.Player;
using Robust.Shared.Prototypes;

using Content.Shared.Damage.Components;

namespace Content.Shared.CMU14.Particles;

public sealed partial class ProjectileImpactParticleSystem : EntitySystem
{
    [Dependency] private ParticleBloodColorSystem _bloodColor = default!;
    [Dependency] private IComponentFactory _compFactory = default!;
    [Dependency] private SharedGunSystem _gun = default!;
    [Dependency] private INetManager _net = default!;
    [Dependency] private CMUParticleEffectSystem _particleEffects = default!;
    [Dependency] private IPrototypeManager _prototype = default!;
    [Dependency] private SharedTransformSystem _transform = default!;

    private static readonly EntProtoId<ProjectileImpactParticleSettingsComponent> Settings = "CMUProjectileImpactParticleSettings";

    public override void Initialize()
    {
        base.Initialize();
        SubscribeLocalEvent<ProjectileComponent, AfterProjectileHitEvent>(OnProjectileHit);
    }

    private void OnProjectileHit(Entity<ProjectileComponent> ent, ref AfterProjectileHitEvent args)
    {
        if (HasComp<XenoProjectileComponent>(ent) && !HasComp<ParticleProjectileImpactComponent>(ent))
            return;

        if (_net.IsClient && !IsClientSide(ent))
            return;

        if (GetImpact(ent, args.Target, args.BulletSurface) is not { } impact)
            return;

        ICommonSession? excluded = null;
        if (_net.IsServer && _gun.GunPrediction && TryComp(ent, out PredictedProjectileServerComponent? predicted))
            excluded = predicted.Shooter;

        _particleEffects.PlayImpact(impact, excluded);
    }

    private CMUImpactParticles? GetImpact(Entity<ProjectileComponent> ent, EntityUid target, CMUImpactSurface? surface)
    {
        var travel = GetTravelDirection(ent, target);
        if (travel == null && surface == null ||
            !Settings.TryGet(out var settings, _prototype, _compFactory))
        {
            return null;
        }

        var direction = travel ?? Angle.Zero;
        var coords = _transform.GetMapCoordinates(ent);
        var intensity = GetIntensity(settings, ent.Comp.Damage.GetTotal());
        var mob = surface is CMUImpactSurface.Flesh or CMUImpactSurface.Armor || HasComp<MobStateComponent>(target);
        if (HasComp<ParticleProjectileImpactComponent>(ent))
        {
            if (Prototype(ent) is not { } proto)
                return null;

            return new CMUImpactParticles(coords, direction, null, null, 1f, proto.ID, mob, Surface: surface);
        }

        if (mob)
        {
            Color? tint = settings.MobHitBlood && _bloodColor.TryGetHitBloodColor(target, out var blood) ? blood : null;
            if (tint == null && surface != CMUImpactSurface.Armor)
                return null;

            return new CMUImpactParticles(coords, direction, tint, null, intensity, HitMob: true, Surface: surface);
        }

        ProtoId<ParticleEffectPrototype>? debris = null;
        var noSmoke = false;
        if (TryComp(target, out ParticleDebrisComponent? impactComp))
        {
            debris = impactComp.Effect;
            noSmoke = !impactComp.HitSmoke;
        }
        else if (TryComp(target, out DamageableComponent? damageable) &&
                 damageable.DamageModifierSetId is { } modifierSet &&
                 settings.MetalModifierSets.Contains(modifierSet))
        {
            debris = settings.MetalDebris;
        }

        return new CMUImpactParticles(coords, direction, null, debris, intensity, NoSmoke: noSmoke, Surface: surface);
    }

    /// <summary>CMU14: whether hits on mobs spray blood (<see cref="ProjectileImpactParticleSettingsComponent.MobHitBlood"/>).</summary>
    public bool MobHitBlood()
    {
        return Settings.TryGet(out var settings, _prototype, _compFactory) && settings.MobHitBlood;
    }

    public bool TryGetIntensity(FixedPoint2 damage, out float intensity)
    {
        if (!Settings.TryGet(out var settings, _prototype, _compFactory))
        {
            intensity = default;
            return false;
        }

        intensity = GetIntensity(settings, damage);
        return true;
    }

    private static float GetIntensity(ProjectileImpactParticleSettingsComponent settings, FixedPoint2 damage)
    {
        return Math.Clamp(MathF.Sqrt(damage.Float() / settings.ReferenceDamage), settings.MinIntensity, settings.MaxIntensity);
    }

    private Angle? GetTravelDirection(Entity<ProjectileComponent> ent, EntityUid target)
    {
        if (TryComp(ent, out PhysicsComponent? physics) && physics.LinearVelocity.LengthSquared() > 0.0001f)
            return physics.LinearVelocity.ToAngle();

        if (ent.Comp.Shooter is not { } shooter || TerminatingOrDeleted(shooter))
            return null;

        var diff = _transform.GetWorldPosition(target) - _transform.GetWorldPosition(shooter);
        return diff.LengthSquared() > 0.0001f ? diff.ToAngle() : null;
    }
}

using System.Numerics;
using Content.Shared._RMC14.Vehicle;
using Content.Shared._RMC14.Vehicle.Viewport;
using Content.Shared.Buckle.Components;
using Content.Shared.Damage;
using Content.Shared.Damage.Systems;
using Content.Shared.Mobs.Systems;
using Content.Shared.Verbs;
using Robust.Shared.Map;
using Robust.Shared.Physics.Components;

namespace Content.Server._RMC14.Vehicle.Viewport;

[RegisterComponent]
public sealed partial class CMUVehicleHatchesComponent : Component;

[RegisterComponent]
public sealed partial class CMUExposedRiderComponent : Component
{
    public EntityUid Vehicle;
    public EntityUid Seat;
    public EntityUid Head;
}

public sealed partial class VehicleViewportSystem
{
    [Dependency] private MobStateSystem _hatchMob = default!;
    [Dependency] private DamageableSystem _hatchDamage = default!;
    [Dependency] private SharedTransformSystem _hatchTransform = default!;

    private void InitializeHatches()
    {
        SubscribeLocalEvent<GetVerbsEvent<Verb>>(OnHatchVerb);
        SubscribeLocalEvent<VehicleEnterComponent, BeforeDamageChangedEvent>(OnHullHit);
        SubscribeLocalEvent<CMUExposedRiderComponent, ComponentShutdown>(OnHatchClosed);
    }

    private void OnHatchVerb(GetVerbsEvent<Verb> args)
    {
        var user = args.User;
        if (!args.CanInteract || CompOrNull<BuckleComponent>(user)?.BuckledTo is not { } seat ||
            args.Target != seat && args.Target != user ||
            !_vehicles.TryGetVehicleFromInterior(seat, out var hull) || hull is not { } vehicle ||
            !HasComp<CMUVehicleHatchesComponent>(vehicle) || !_hatchMob.IsAlive(user))
            return;

        var exposed = HasComp<CMUExposedRiderComponent>(user);
        args.Verbs.Add(new Verb
        {
            Text = Loc.GetString(exposed ? "cmu-hatch-down" : "cmu-hatch-up"),
            Act = () =>
            {
                if (exposed)
                {
                    RemComp<CMUExposedRiderComponent>(user);
                    return;
                }
                if (!_hatchMob.IsAlive(user) || CompOrNull<BuckleComponent>(user)?.BuckledTo != seat ||
                    !_vehicles.TryGetVehicleFromInterior(seat, out var current) || current != vehicle ||
                    !HasComp<CMUVehicleHatchesComponent>(vehicle) || HasComp<CMUExposedRiderComponent>(user))
                    return;

                // CloseViewport defers removal. Do not let the new hatch view toggle the old one off.
                if (HasComp<VehicleViewportUserComponent>(user))
                {
                    CloseViewport(user);
                    RemComp<VehicleViewportUserComponent>(user);
                    RemComp<VehicleWatchingComponent>(user);
                }
                ToggleViewport(user, vehicle, seat);
                var rider = EnsureComp<CMUExposedRiderComponent>(user);
                rider.Vehicle = vehicle;
                rider.Seat = seat;
                rider.Head = SpawnAttachedTo("CMUExposedHatch", new EntityCoordinates(vehicle, HatchOffset(seat)));
            },
        });
    }

    private Vector2 HatchOffset(EntityUid seat)
    {
        // Preserve the cabin seating order on the smaller exterior sprite.
        var center = Vector2.Zero;
        var count = 0;
        var chairs = EntityQueryEnumerator<StrapComponent, TransformComponent>();
        var cabin = Transform(seat).MapID;
        while (chairs.MoveNext(out var uid, out _, out var xform))
        {
            if (xform.MapID != cabin)
                continue;
            center += _hatchTransform.GetWorldPosition(uid);
            count++;
        }
        var offset = _hatchTransform.GetWorldPosition(seat) - center / Math.Max(count, 1);
        return Vector2.Clamp(offset * 0.4f, new Vector2(-0.65f, -1.1f), new Vector2(0.65f, 1.1f));
    }

    private void OnHatchClosed(Entity<CMUExposedRiderComponent> ent, ref ComponentShutdown args)
    {
        if (Exists(ent.Comp.Head))
            QueueDel(ent.Comp.Head);
        if (!TerminatingOrDeleted(ent) && CompOrNull<VehicleViewportUserComponent>(ent)?.Source == ent.Comp.Seat)
            CloseViewport(ent);
    }

    public override void Update(float frameTime)
    {
        var query = EntityQueryEnumerator<CMUExposedRiderComponent>();
        while (query.MoveNext(out var uid, out var rider))
        {
            if (!Exists(rider.Head) || !Exists(rider.Vehicle) || !_hatchMob.IsAlive(uid) ||
                CompOrNull<BuckleComponent>(uid)?.BuckledTo != rider.Seat ||
                CompOrNull<VehicleViewportUserComponent>(uid)?.Source != rider.Seat)
                RemComp<CMUExposedRiderComponent>(uid);
        }
    }

    private void OnHullHit(Entity<VehicleEnterComponent> hull, ref BeforeDamageChangedEvent args)
    {
        // The hull fixture is hit before anything inside its bounds. Trace that shot across the
        // roof and transfer it to the first exposed rider it crosses, using the rider's armour.
        if (args.Cancelled || args.Impact.Delivery != DamageImpactDelivery.Projectile ||
            args.Source is not { } projectile || !TryComp(projectile, out PhysicsComponent? physics))
            return;
        var direction = physics.LinearVelocity;
        if (direction.LengthSquared() < 0.0001f)
            return;
        direction = Vector2.Normalize(direction);
        var point = _hatchTransform.GetWorldPosition(projectile);
        var nearest = float.MaxValue;
        EntityUid? hit = null;
        var query = EntityQueryEnumerator<CMUExposedRiderComponent>();
        while (query.MoveNext(out var user, out var rider))
        {
            if (rider.Vehicle != hull.Owner || user == args.Origin || !Exists(rider.Head))
                continue;
            var delta = _hatchTransform.GetWorldPosition(rider.Head) - point;
            var distance = Vector2.Dot(direction, delta);
            if (distance < -0.4f || distance >= nearest || (delta - direction * distance).LengthSquared() > 0.16f)
                continue;
            nearest = distance;
            hit = user;
        }
        if (hit == null)
            return;

        args.Cancelled = true;
        _hatchDamage.TryChangeDamage(hit, args.Damage, origin: args.Origin, tool: projectile, impact: args.Impact);
    }
}

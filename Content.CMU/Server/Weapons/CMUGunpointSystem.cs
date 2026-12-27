using System.Numerics;
using Content.Shared._RMC14.Fireman;
using Content.Shared._RMC14.Pulling;
using Content.Shared._RMC14.Targeting;
using Content.Shared.CMU14.Weapons;
using Content.Shared.Damage;
using Content.Shared.Damage.Systems;
using Content.Shared.Hands.EntitySystems;
using Content.Shared.Interaction;
using Content.Shared.Mobs.Components;
using Content.Shared.Mobs.Systems;
using Content.Shared.Popups;
using Content.Shared.Verbs;
using Content.Shared.Weapons.Ranged.Components;

namespace Content.Server.CMU14.Weapons;

[RegisterComponent]
public sealed partial class CMUGunpointComponent : Component
{
    public EntityUid Target;
    public EntityUid Gun;
    public bool Holding;
}

public sealed partial class CMUGunpointSystem : EntitySystem
{
    [Dependency] private DamageableSystem _damage = default!;
    [Dependency] private FiremanCarrySystem _carry = default!;
    [Dependency] private SharedHandsSystem _hands = default!;
    [Dependency] private SharedInteractionSystem _interaction = default!;
    [Dependency] private MobStateSystem _mob = default!;
    [Dependency] private RMCPullingSystem _pull = default!;
    [Dependency] private SharedPopupSystem _popup = default!;
    [Dependency] private SharedRMCTargetingSystem _targeting = default!;
    [Dependency] private SharedTransformSystem _transform = default!;

    public override void Initialize()
    {
        SubscribeLocalEvent<GetVerbsEvent<Verb>>(OnVerbs);
        SubscribeLocalEvent<CMUGunpointComponent, BeforeDamageChangedEvent>(OnHit);
    }

    private bool CanAim(EntityUid user, EntityUid target, EntityUid gun) =>
        user != target && Exists(target) && HasComp<GunComponent>(gun) && _hands.GetActiveItem(user) == gun &&
        _mob.IsAlive(user) && !_mob.IsDead(target) &&
        _interaction.InRangeUnobstructed(user, target, range: 10f);

    private bool Grabbed(EntityUid user, EntityUid target) =>
        _pull.IsPulling(user, target) && _carry.IsAggressivelyGrabbed(target) &&
        _interaction.InRangeUnobstructed(user, target, range: 1.5f);

    private void OnVerbs(GetVerbsEvent<Verb> args)
    {
        var user = args.User;
        var target = args.Target;
        if (!HasComp<MobStateComponent>(target))
            return;
        if (TryComp(user, out CMUGunpointComponent? current) && (target == user || current.Target == target))
            args.Verbs.Add(new Verb { Text = Loc.GetString("cmu-aim-lower"), Act = () => Lower(user) });

        if (!args.CanInteract || _hands.GetActiveItem(user) is not { } gun || !CanAim(user, target, gun))
            return;

        if (current?.Target != target)
            args.Verbs.Add(new Verb { Text = Loc.GetString("cmu-aim-at"), Act = () => Aim(user, target, gun, false) });
        if (current?.Holding != true && Grabbed(user, target))
            args.Verbs.Add(new Verb { Text = Loc.GetString("cmu-aim-hostage"), Act = () => Aim(user, target, gun, true) });
    }

    private void Aim(EntityUid user, EntityUid target, EntityUid gun, bool hold)
    {
        if (!CanAim(user, target, gun) || hold && !Grabbed(user, target))
            return;
        Lower(user);
        var aim = EnsureComp<CMUGunpointComponent>(user);
        aim.Target = target;
        aim.Gun = gun;
        aim.Holding = hold;
        if (hold)
            EnsureComp<CMUHostageHoldComponent>(user);
        _targeting.Target(user, user, target, 3600f, TargetedEffects.Targeted, true);
        _popup.PopupEntity(Loc.GetString(hold ? "cmu-aim-grabbed" : "cmu-aim-warning", ("user", user)),
            target, target, PopupType.LargeCaution);
    }

    private void Lower(EntityUid user)
    {
        if (!TryComp(user, out CMUGunpointComponent? aim))
            return;
        _targeting.StopTargeting((user, null), aim.Target);
        RemComp<CMUHostageHoldComponent>(user);
        RemComp<CMUGunpointComponent>(user);
    }

    public override void Update(float frameTime)
    {
        var query = EntityQueryEnumerator<CMUGunpointComponent>();
        while (query.MoveNext(out var user, out var aim))
        {
            if (!CanAim(user, aim.Target, aim.Gun) || !HasComp<TargetingComponent>(user) ||
                aim.Holding && !Grabbed(user, aim.Target))
            {
                Lower(user);
                continue;
            }

            // Face away from the captor. The normal grab still controls spacing, obstruction and escape.
            if (aim.Holding)
            {
                var offset = _transform.GetWorldPosition(aim.Target) - _transform.GetWorldPosition(user);
                if (offset.LengthSquared() > 0.01f)
                    _transform.SetWorldRotation(aim.Target, offset.ToWorldAngle());
            }
        }
    }

    private void OnHit(Entity<CMUGunpointComponent> ent, ref BeforeDamageChangedEvent args)
    {
        var target = ent.Comp.Target;
        if (!ent.Comp.Holding || args.Cancelled || args.Impact.Delivery != DamageImpactDelivery.Projectile ||
            args.Origin is not { } shooter || shooter == target || !Exists(shooter) ||
            !CanAim(ent, target, ent.Comp.Gun) || !Grabbed(ent, target) ||
            HasComp<CMUHostageHoldComponent>(target))
            return;

        var position = _transform.GetWorldPosition(ent.Owner);
        var front = _transform.GetWorldPosition(target) - position;
        var incoming = _transform.GetWorldPosition(shooter) - position;
        if (front.LengthSquared() < 0.01f || incoming.LengthSquared() < front.LengthSquared() ||
            Vector2.Dot(Vector2.Normalize(front), Vector2.Normalize(incoming)) < 0.7071f)
            return;

        args.Cancelled = true;
        _damage.TryChangeDamage(target, args.Damage, origin: shooter, tool: args.Source, impact: args.Impact);
    }
}

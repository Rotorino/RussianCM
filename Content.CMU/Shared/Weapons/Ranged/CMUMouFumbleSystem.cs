using Content.Shared._RMC14.Weapons.Ranged;
using Content.Shared.CMU14.Weapons.Safety;
using Content.Shared.Hands.EntitySystems;
using Content.Shared.IdentityManagement;
using Content.Shared.Popups;
using Content.Shared.Random.Helpers;
using Content.Shared.Weapons.Ranged.Events;
using Content.Shared.Weapons.Ranged.Systems;
using Robust.Shared.Containers;
using Robust.Shared.Network;
using Robust.Shared.Random;
using Robust.Shared.Timing;

namespace Content.Shared.CMU14.Weapons.Ranged;

public sealed partial class CMUMouFumbleSystem : EntitySystem
{
    [Dependency] private SharedGunSystem _guns = default!;
    [Dependency] private SharedHandsSystem _hands = default!;
    [Dependency] private INetManager _net = default!;
    [Dependency] private SharedPopupSystem _popup = default!;
    [Dependency] private IRobustRandom _random = default!;
    [Dependency] private IGameTiming _timing = default!;
    [Dependency] private SharedTransformSystem _transform = default!;

    public override void Initialize()
    {
        SubscribeLocalEvent<CMUMouFumbleComponent, GunShotEvent>(OnShot);
        SubscribeLocalEvent<CMUMouFumbleComponent, EntInsertedIntoContainerMessage>(OnInserted);
        SubscribeLocalEvent<CMUMouFumbleComponent, AttemptShootEvent>(OnAttempt,
            after: [typeof(BreechLoadedSystem), typeof(CMUGunSafetySystem), typeof(CMGunSystem)]);
    }

    private void OnInserted(Entity<CMUMouFumbleComponent> gun, ref EntInsertedIntoContainerMessage args)
    {
        if (_timing.ApplyingState || args.Container.ID != "ballistic-ammo" || gun.Comp.Reloaded)
            return;

        gun.Comp.Reloaded = true;
        Dirty(gun);
    }

    // Only confirmed shots advance a streak. Firing the other barrels doesn't count as a reload.
    private void OnShot(Entity<CMUMouFumbleComponent> gun, ref GunShotEvent args)
    {
        var state = gun.Comp;
        if (state.LastShooter != args.User || _timing.CurTime - state.LastShot >= SafeInterval)
            state.RushedCycles = 0;
        else if (state.Reloaded)
            state.RushedCycles = Math.Min(3, state.RushedCycles + 1);

        state.LastShooter = args.User;
        state.LastShot = _timing.CurTime;
        state.Reloaded = false;
        Dirty(gun);
    }

    private static readonly TimeSpan SafeInterval = TimeSpan.FromSeconds(2);

    public static float Chance(TimeSpan elapsed, int priorCycles)
    {
        // Two 1.1s toggles minus the 0.5s spent firing all three barrels.
        var speed = Math.Clamp((SafeInterval - elapsed).TotalSeconds / 0.3, 0, 1);
        return (float) (speed * 0.2 * Math.Min(priorCycles + 1, 4));
    }

    private void OnAttempt(Entity<CMUMouFumbleComponent> gun, ref AttemptShootEvent args)
    {
        var state = gun.Comp;
        if (args.Cancelled || args.ToCoordinates == null || !state.Reloaded || state.LastShooter != args.User)
            return;

        var chance = Chance(_timing.CurTime - state.LastShot, state.RushedCycles);
        if (chance <= 0 || !_hands.IsHolding(args.User, gun.Owner) || _guns.GetAmmoCount(gun) == 0 ||
            !SharedRandomExtensions.PredictedProb(_timing, chance, GetNetEntity(gun), GetNetEntity(args.User)))
            return;

        args.Cancelled = true;
        if (_net.IsClient)
            return;

        if (!_hands.TryDrop(args.User, gun.Owner, checkActionBlocker: false))
            return;

        state.LastShooter = null;
        state.Reloaded = false;
        state.RushedCycles = 0;
        Dirty(gun);

        var ground = Transform(gun).Coordinates;
        var take = new TakeAmmoEvent(_guns.GetAmmoCount(gun), [], ground, args.User);
        RaiseLocalEvent(gun, take);
        _guns.UpdateAmmoCount(gun);

        var angle = _random.NextAngle();
        foreach (var (shell, _) in take.Ammo)
        {
            if (shell is { } uid)
                _transform.SetCoordinates(uid, ground.Offset(angle.ToVec() * _random.NextFloat(0.3f, 0.5f)));

            angle += Angle.FromDegrees(360d / take.Ammo.Count);
        }

        _popup.PopupEntity(Loc.GetString("cmu-mou-fumble-self", ("gun", gun.Owner)),
            Loc.GetString("cmu-mou-fumble-others", ("user", Identity.Entity(args.User, EntityManager)), ("gun", gun.Owner)),
            args.User, args.User, PopupType.MediumCaution);
    }
}

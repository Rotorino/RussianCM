using System.Numerics;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Stun;
using Content.Shared._RMC14.Vehicle;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Rest;
using Content.Shared.DoAfter;
using Content.Shared.Stunnable;
using Content.Shared.Vehicle.Components;
using VehicleSystem = Content.Shared.Vehicle.Systems.VehicleSystem;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMUCasteCoordinationComponent
{
    public EntityUid? VehicleTarget;
    public TimeSpan NextVehicleScan;
}

public sealed partial class CMURunnerCombatSystem
{
    [Dependency] private VehicleSystem _vehicles = default!;
    [Dependency] private RMCSizeStunSystem _sizes = default!;

    private bool EngageVehicle(EntityUid uid, CMURunnerCombatComponent brain,
        CMUCasteCoordinationComponent a, TimeSpan now)
    {
        if (a.Withdrawing || a.Builder || a.Bombarding || a.BatteryDuty || a.Guarding != null ||
            a.StagingGas || a.Strike != null || a.Finish != null || a.Pincer != null ||
            brain.EscapePoint != null || brain.Disengaging || brain.Target != null || brain.TookHit)
        {
            a.VehicleTarget = null;
            return false;
        }
        if (now < a.NextVehicleScan) return a.VehicleTarget != null;
        var previous = a.VehicleTarget;
        a.VehicleTarget = null;
        a.NextVehicleScan = now + TimeSpan.FromSeconds(.45);
        if (WoundFraction(uid) > .35f || HasComp<ActiveDoAfterComponent>(uid) ||
            HasComp<XenoRestingComponent>(uid) || HasComp<XenoLeapingComponent>(uid) ||
            HasComp<StunnedComponent>(uid) || !_melee.TryGetWeapon(uid, out var weaponId, out var weapon))
            return false;
        var here = _xform.GetMoverCoordinates(uid);
        var origin = _xform.ToMapCoordinates(here);
        var best = 121f;
        var melee = false;
        TryComp<CMUCasteCombatComponent>(uid, out var kit);
        foreach (var candidate in _lookup.GetEntitiesInRange<VehicleComponent>(origin, 10))
        {
            var id = candidate.Owner;
            if (Transform(id).GridUid != here.EntityId || !TryComp<HardpointIntegrityComponent>(id, out var frame) ||
                frame.DestroyedBeyondRepair || frame.Integrity <= 0 || HasComp<VehicleTotaledComponent>(id) ||
                _vehicles.GetOperatorOrNull((id, candidate.Comp)) is not {} driver ||
                !HasComp<MarineComponent>(driver) || !_mob.IsAlive(driver) ||
                _coordinationHive.FromSameHiveOrAlly(uid, driver) ||
                !_interaction.InRangeUnobstructed(uid, id, 10)) continue;
            var canClaw = !TryComp<VehicleXenoSizeComponent>(id, out var armor) ||
                          !_sizes.TryGetSize(uid, out var size) || size >= armor.MinimumSize;
            if (!canClaw && kit?.FiringDistance is not > 0) continue;
            var score = Vector2.DistanceSquared(origin.Position, _xform.GetWorldPosition(id));
            if (score >= best) continue;
            best = score;
            a.VehicleTarget = id;
            melee = canClaw;
        }
        if (a.VehicleTarget is not {} vehicle)
        {
            if (previous != null) _steering.Unregister(uid);
            return false;
        }
        var target = _xform.GetMapCoordinates(vehicle);
        var gap = Vector2.Distance(origin.Position, target.Position);
        a.NextVehicleScan = now + TimeSpan.FromSeconds(.15);
        if (kit is { FiringDistance: > 0 } && now >= kit.NextAbility)
        {
            foreach (var (action, range) in kit.Attacks)
            {
                if (gap > range || action.Id is not ("ActionXenoSpit" or "ActionXenoSprayAcid" or
                    "ActionXenoSpitPraetorian" or "ActionXenoSprayAcidPraetorian" or "ActionXenoSprayAcidBoiler") ||
                    !TryCasteAction(uid, brain, vehicle, action)) continue;
                kit.NextAbility = now + TimeSpan.FromSeconds(.45);
                _steering.Unregister(uid);
                brain.Decision = RunnerDecision.UsingCasteAbility;
                brain.PlanReason = "Fire acid at the occupied vehicle";
                return true;
            }
        }
        if (melee && _interaction.InRangeUnobstructed(uid, vehicle,
                _range.GetUserLightAttackRange(uid, vehicle, weapon)))
        {
            _steering.Unregister(uid);
            _combat.SetInCombatMode(uid, true);
            if (weapon.NextAttack <= now) _melee.AttemptLightAttack(uid, weaponId, weapon, vehicle);
            brain.Decision = RunnerDecision.Pressing;
            brain.PlanReason = "Claw the occupied vehicle";
            return true;
        }
        // Avoid the swept front of the hull. Pick an exposed side of its
        // actual footprint and let ordinary steering and collision apply.
        var box = _lookup.GetWorldAABB(vehicle);
        var velocity = _physics.GetMapLinearVelocity(vehicle);
        var forward = Bearing(velocity);
        if (forward == Vector2.Zero && TryComp<GridVehicleMoverComponent>(vehicle, out var grid))
            forward = Bearing(grid.CurrentDirection);
        var posts = NearbyPosts(uid, here);
        var scoreBest = float.MaxValue;
        var goal = here;
        var (layer, mask) = _physics.GetHardCollision(uid);
        for (var i = 0; i < 12; i++)
        {
            var dir = new Vector2(MathF.Cos(i * MathF.Tau / 12), MathF.Sin(i * MathF.Tau / 12));
            var front = Vector2.Dot(dir, forward);
            if (front > .65f && velocity.LengthSquared() > 1) continue;
            var radius = Math.Min(box.Width / Math.Max(.01f, Math.Abs(dir.X)),
                box.Height / Math.Max(.01f, Math.Abs(dir.Y))) * .5f;
            var step = _xform.ToCoordinates(here.EntityId, target.Offset(dir * (radius + (melee ? 1.05f : 3))));
            var cost = Vector2.Distance(here.Position, step.Position) + 4 * Math.Max(0, front) +
                       Crowding(posts, step.Position);
            if (cost >= scoreBest || !ClearReturnStep(uid, here, step, layer, mask)) continue;
            goal = step;
            scoreBest = cost;
        }
        if (scoreBest == float.MaxValue)
        {
            a.VehicleTarget = null;
            return false;
        }
        Move(uid, goal, .16f);
        brain.Decision = RunnerDecision.Flanking;
        brain.PlanReason = "Approach the vehicle from the side";
        return true;
    }
}

using System.Numerics;
using Content.Shared._RMC14.Areas;
using Content.Shared._RMC14.Xenonids.Burrow;
using Content.Shared.Actions.Components;
using Content.Shared.DoAfter;
using Content.Shared.NPC;
using Content.Shared.Stunnable;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    [Dependency] private AreaSystem _areas = default!;

    // Tremor doesn't stop incoming shots until it actually stuns the marine.
    // Once it does, use that window before retreating on an old damage sample.
    private bool StrikeDuringTremor(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        Vector2 velocity, float gap, float reach, TimeSpan now)
    {
        if (!HasComp<StunnedComponent>(target) || !_melee.TryGetWeapon(uid, out var weaponId, out var weapon))
            return false;
        if (brain.Decision != RunnerDecision.Pressing || brain.EscapePoint != null)
            StartAttackManeuver(uid, brain, RunnerDecision.Pressing);
        brain.Exchange = ExchangeDecision.Continue;
        brain.TookHit = false;
        brain.PlanReason = "Strike while Tremor holds the marine";
        brain.NextThink = now + _time.TickPeriod * 2;
        if (weapon.NextAttack <= now)
        {
            if (gap <= reach)
                Slash(uid, brain, target, weaponId, weapon);
            else if (gap <= 2.3f)
                TryCasteAction(uid, brain, target, "ActionXenoTailStab");
        }
        if (_mob.IsAlive(target))
            PositionForContact(uid, brain, target, velocity, reach, 0, now, true);
        return true;
    }

    // Plan both stages before giving up the walking exit. Digging breaks on movement.
    // The native action owns all channel times, anchoring, damage and resurfacing.
    private bool TryStartTunnel(EntityUid uid, CMURunnerCombatComponent brain, MapCoordinates threat, TimeSpan now)
    {
        if (now - brain.SeenAt > TimeSpan.FromSeconds(2) ||
            !TryComp<XenoBurrowComponent>(uid, out var dig) || dig.Active || dig.NextBurrowAt > now ||
            dig.NextTunnelAt > now || ReadyAction(uid, "ActionXenoBurrow") is not {} action)
            return false;

        var here = _xform.GetMoverCoordinates(uid);
        // The first screened tile can be exposed again in a single step.
        // Get some depth before committing to the stationary channel.
        if (_xform.ToMapCoordinates(here).InRange(threat, 3.5f) && now - brain.SeenAt < TimeSpan.FromSeconds(0.5))
            return false;
        brain.NextDig = now + TimeSpan.FromSeconds(1);
        if (!_areas.TryGetArea(here, out var area, out _) || area.Value.Comp.NoTunnel)
            return false;

        var origin = _xform.ToMapCoordinates(here);
        var (layer, mask) = _physics.GetHardCollision(uid);
        var targeting = Comp<WorldTargetActionComponent>(action.Owner);
        var best = float.NegativeInfinity;
        EntityCoordinates? destination = null;
        // A tunnel may cross walls. Only the exit needs walkable floor.
        for (var x = -8; x <= 8; x++)
        for (var y = -8; y <= 8; y++)
        {
            var tile = new EntityCoordinates(here.EntityId, MathF.Floor(here.X) + x + 0.5f,
                MathF.Floor(here.Y) + y + 0.5f);
            var distance = Vector2.Distance(tile.Position, here.Position);
            if (distance < 3 || distance > MathF.Min(8, dig.MaxTunnelingDistance) ||
                _path.GetPoly(tile) is not {} floor || !floor.IsValid() ||
                (floor.Data.Flags & (PathfindingBreadcrumbFlag.Space | PathfindingBreadcrumbFlag.Climb)) != 0 ||
                (floor.Data.CollisionLayer & mask) != 0 || (floor.Data.CollisionMask & layer) != 0 ||
                floor.Box.Width < 0.6f || floor.Box.Height < 0.6f ||
                !_areas.TryGetArea(tile, out var exitArea, out _) || exitArea.Value.Comp.NoTunnel)
                continue;
            var goal = _xform.ToMapCoordinates(tile);
            var separation = Vector2.Distance(threat.Position, goal.Position);
            // Favour the outside of the search area. A second long tunnel
            // back towards the last contact can surface in the same lane.
            var score = distance * 0.65f + MathF.Min(14, separation);
            if (score <= best || separation < 4 || CoverAt(threat, goal) < 3 || CoverAt(origin, goal) < 3 ||
                _examine.InRangeUnOccluded(origin, goal, 10, null) ||
                !_actions.ValidateWorldTarget(uid, tile, (action.Owner, targeting)))
                continue;
            score -= OpenApproaches(goal) * 1.75f;
            if (_examine.InRangeUnOccluded(threat, goal, 12, null)) score -= 4;
            if (score <= best) continue;
            best = score;
            destination = tile;
        }

        if (destination == null) return false;
        StartAttackManeuver(uid, brain, RunnerDecision.Burrowing);
        if (!TryCasteAction(uid, brain, uid, "ActionXenoBurrow"))
            return false;
        brain.PlanReason = "Dig behind cover before the pursuer rounds the corner";
        brain.TunnelExit = destination;
        return true;
    }

    private bool ContinueTunnel(EntityUid uid, CMURunnerCombatComponent brain, TimeSpan now)
    {
        if (TryComp<XenoBurrowComponent>(uid, out var dig))
        {
            if (dig.Tunneling || HasComp<ActiveDoAfterComponent>(uid)) return true;
            if (dig.Active)
            {
                if (now >= brain.NextDig)
                {
                    brain.NextDig = now + TimeSpan.FromSeconds(1);
                    if (TryCasteAction(uid, brain, uid, "ActionXenoBurrow", brain.TunnelExit))
                    {
                        brain.Decision = RunnerDecision.Tunneling;
                        brain.PlanReason = "Tunnel to a concealed exit beyond the pursuer";
                    }
                }
                return true;
            }
            // Keep the new pocket while hidden. A new sighting can trigger another exit.
            if (brain.Decision == RunnerDecision.Tunneling)
            {
                brain.LastExposed = null;
                brain.Refuge = null;
                brain.NextScreenedExit = now + brain.BreakContactTime;
                brain.NextDig = now + dig.BurrowCooldown;
            }
        }
        brain.TunnelExit = null;
        return false;
    }
}

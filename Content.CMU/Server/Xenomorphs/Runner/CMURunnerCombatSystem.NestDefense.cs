using System.Numerics;
using Content.Shared.NPC;
using Content.Shared._RMC14.Xenonids.Rest;
using Robust.Shared.Map;
using Robust.Shared.Player;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    private bool IsBackliner(EntityUid id) =>
        IsRunner(id) || TryComp<CMUCasteCombatComponent>(id, out var kit) && kit.FiringDistance > 0;

    private string? RangedResponse(EntityUid id, EntityUid enemy, float gap)
    {
        if (HasBallisticCover(_xform.GetMapCoordinates(id), _xform.GetMapCoordinates(enemy))) return null;
        if (IsRunner(id))
            return gap <= 7 && ReadyAction(id, "ActionXenoBoneChips") != null ? "ActionXenoBoneChips" : null;
        if (!TryComp<CMUCasteCombatComponent>(id, out var kit) || kit.FiringDistance <= 0) return null;
        bool ReadyVolley(string action) => IsVolley(action) && ReadyAction(id, action) != null &&
            (action != "ActionXenoAcidBall" || TryComp<CMURunnerCombatComponent>(id, out var brain) &&
             CanChargeBall(id, brain));
        // Follow the caste's configured opener when several shots have
        // overlapping range, regardless of dictionary iteration order.
        if (kit.Opener is {} opener && kit.Attacks.TryGetValue(opener, out var reach) &&
            gap <= reach && ReadyVolley(opener.Id)) return opener.Id;
        foreach (var (action, range) in kit.Attacks)
            if (action != kit.Opener && gap <= range && ReadyVolley(action.Id)) return action.Id;
        return null;
    }

    // Keep the last observed shot origin separate from the combat target.
    // Normal retreat clears the target, but should not erase the alarm.
    private void WarnNest(EntityUid uid, CMUCasteCoordinationComponent member, EntityUid shooter, TimeSpan now)
    {
        if (member.Nest is not {} node || TerminatingOrDeleted(node) || HasComp<ActorComponent>(uid) ||
            TerminatingOrDeleted(shooter) || !_mob.IsAlive(shooter) ||
            !_xform.GetMapCoordinates(uid).InRange(_xform.GetMapCoordinates(node), 3.5f) ||
            HasBallisticCover(_xform.GetMapCoordinates(shooter), _xform.GetMapCoordinates(uid))) return;
        var origin = _xform.GetMoverCoordinates(shooter);
        foreach (var friend in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.GetMapCoordinates(node), 5))
        {
            var ally = friend.Comp;
            if (ally.Nest != node || HasComp<ActorComponent>(friend.Owner) || !_coordinationHive.FromSameHive(uid, friend.Owner))
                continue;
            ally.NestAttacker = shooter;
            ally.AttackOrigin = origin;
            ally.AlarmUntil = now + TimeSpan.FromSeconds(1.5);
            ally.NextSupport = ally.NextAura = now;
        }
    }

    private bool RespondAtNest(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        float wounds, EntityCoordinates home, TimeSpan now)
    {
        if (wounds >= 0.40f || !AvailableFighter(uid, a, a.Nest) || _flames.IsOnFire(uid) ||
            a.NestAttacker is not {} enemy || TerminatingOrDeleted(enemy) || !_mob.IsAlive(enemy) ||
            a.AttackOrigin is not {} origin || origin.EntityId != home.EntityId ||
            now - a.Departed < TimeSpan.FromSeconds(0.7)) return false;
        var here = _xform.GetMapCoordinates(uid);
        // Take an immediate shot from the weeds if the muzzle is clear.
        if (now >= a.NextPeel && CanHunt(uid, enemy) && _interaction.InRangeUnobstructed(uid, enemy, 10) &&
            RangedResponse(uid, enemy, Vector2.Distance(here.Position, _xform.GetWorldPosition(enemy))) is {} response)
        {
            LeaveRest(uid, brain);
            if (brain.RestingInCover) return true;
            a.NextPeel = now + TimeSpan.FromSeconds(0.45);
            if (TryCasteAction(uid, brain, enemy, response))
            {
                brain.Decision = RunnerDecision.FollowingUp;
                brain.PlanReason = "Return fire from the rear weeds";
                brain.Target = enemy;
                return true;
            }
        }

        EntityUid? partner = null;
        var best = float.MaxValue;
        foreach (var friend in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.ToMapCoordinates(home), 5))
        {
            var id = friend.Owner;
            var mate = friend.Comp;
            if (id == uid || !AvailableFighter(id, mate, a.Nest) || !_coordinationHive.FromSameHive(uid, id)) continue;
            if (mate.Strike is { Broken: false } active && active.Report.EntityId == origin.EntityId &&
                Vector2.DistanceSquared(active.Report.Position, origin.Position) <= 4) return false;
            if (!mate.Withdrawing || mate.NestAttacker != enemy || now >= mate.AlarmUntil ||
                _flames.IsOnFire(id) || now - mate.Departed < TimeSpan.FromSeconds(0.7) ||
                !_thresholds.TryGetIncapThreshold(id, out var limit)) continue;
            var hurt = _damage.GetTotalDamage(id).Float() / limit.Value.Float();
            var score = hurt + (IsBackliner(id) == IsBackliner(uid) ? 0.1f : 0);
            if (hurt >= 0.4f || score >= best) continue;
            best = score;
            partner = id;
        }
        if (partner is not {} buddy) return false;
        var other = Comp<CMURunnerCombatComponent>(buddy);
        LeaveRest(uid, brain);
        LeaveRest(buddy, other);
        if (HasComp<XenoRestingComponent>(uid) || HasComp<XenoRestingComponent>(buddy)) return true;
        var lead = IsBackliner(uid) && !IsBackliner(buddy) ? buddy : uid;
        StartStrike(lead, lead == uid ? buddy : uid, origin, now);
        brain.PlanReason = other.PlanReason = "Interrupt fire into the recovery area together";
        return true;
    }

    private bool RecallIdleFighter(EntityUid uid, CMUCasteCoordinationComponent a, CMURunnerCombatComponent brain,
        EntityCoordinates home, TimeSpan now)
    {
        if (brain.Decision != RunnerDecision.Searching || brain.Target != null || brain.SearchOrigin != null ||
            a.Strike != null || a.Opening != null || a.CheckIdle > now) return false;
        a.CheckIdle = now + TimeSpan.FromSeconds(0.5);
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.ToMapCoordinates(home), 3))
        {
            var mate = ally.Comp;
            if (!mate.ReadyAtNest || !mate.Withdrawing || mate.ReturnReport is not {} site ||
                !AvailableFighter(ally.Owner, mate, a.Nest) || !_coordinationHive.FromSameHive(uid, ally.Owner)) continue;
            a.ReturnReport = site;
            return true;
        }
        return false;
    }

    private bool SeekProtectedWeeds(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        EntityCoordinates here, EntityCoordinates home, EntityCoordinates threat, TimeSpan now)
    {
        var from = _xform.ToMapCoordinates(threat);
        if (here.EntityId != home.EntityId || threat.EntityId != home.EntityId ||
            CoverAt(from, _xform.ToMapCoordinates(here)) == 3) return false;
        if (now >= a.NextShelter)
        {
            a.NextShelter = now + TimeSpan.FromSeconds(0.35);
            a.Shelter = null;
            var posts = NearbyPosts(uid, here);
            var best = float.MaxValue;
            for (var x = -2; x <= 2; x++)
            for (var y = -2; y <= 2; y++)
            {
                var point = home.Offset(new Vector2(x, y));
                var cost = Vector2.DistanceSquared(here.Position, point.Position) + Crowding(posts, point.Position);
                if (x*x + y*y > 6 || cost >= best || _weeds.GetWeedsOnFloor(point) is not {} weed ||
                    !_coordinationHive.FromSameHive(uid, weed) || _path.GetPoly(point) is not {} poly ||
                    !poly.IsValid() || (poly.Data.Flags & PathfindingBreadcrumbFlag.Hazard) != 0) continue;
                var world = _xform.ToMapCoordinates(point);
                cost += RecoveryRisk(from, world);
                if (cost >= best || CoverAt(from, world) < 3 || !_steering.CanMoveStraightTo(uid, world)) continue;
                a.Shelter = point;
                best = cost;
            }
        }
        if (a.Shelter is not {} goal || CoverAt(from, _xform.ToMapCoordinates(goal)) < 3 ||
            !_steering.CanMoveStraightTo(uid, _xform.ToMapCoordinates(goal))) return false;
        LeaveRest(uid, brain);
        if (brain.RestingInCover) return true;
        a.ReadyAtNest = false;
        a.LastProgress = now;
        brain.Decision = RunnerDecision.MovingBehindCover;
        brain.PlanReason = "Break the shooter's line of fire on sheltered weeds";
        Move(uid, goal, 0.15f, immediate: true);
        return true;
    }
}

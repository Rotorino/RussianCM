using System.Numerics;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Rest;
using Content.Shared.DoAfter;
using Content.Shared.Stunnable;
using Content.Shared.Movement.Components;
using Robust.Shared.Map;
using Robust.Shared.Player;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    // Compare the final exposed approach and the return trip with the
    // damage we actually took last time. Use remembered origins only.
    private bool RiskyMeleePass(EntityUid id, CMUCasteCoordinationComponent member,
        EntityCoordinates site, TimeSpan now)
    {
        if (!TryComp<CMUCasteCombatComponent>(id, out var kit) || !kit.PressMelee ||
            kit.FiringDistance > 0 || member.Builder || !site.IsValid(EntityManager) ||
            !_thresholds.TryGetIncapThreshold(id, out var threshold)) return false;
        var here = _xform.GetMoverCoordinates(id);
        if (here.EntityId != site.EntityId) return false;
        var offset = here.Position - site.Position;
        var length = Math.Min(5, offset.Length());
        var step = Bearing(offset);
        var speed = Math.Max(1, Comp<MovementSpeedModifierComponent>(id).CurrentSprintSpeed);
        var exposure = 0f;
        foreach (var (_, at, seen) in member.RecentRifles)
        {
            if (now - seen > TimeSpan.FromSeconds(35)) continue;
            for (var tile = 0.5f; tile < length; tile += 1)
            {
                var sample = _xform.ToMapCoordinates(site.Offset(step * tile));
                if (!at.InRange(sample, 10) || HasBallisticCover(at, sample)) continue;
                // The last tile is spent striking from melee reach.
                exposure += tile < 1 ? 0.35f : 2 / speed;
            }
        }
        // Approximate sustained rifle damage per exposed second. Keep a
        // reserve for the next burst, even if the first attack misses.
        var projected = exposure * 90 / Math.Max(1, threshold.Value.Float());
        return projected >= 0.58f || member.ExitCost >= 0.32f || member.KnownOpposition >= 4 ||
               member.KnownOpposition >= 3 && member.ExitCost >= 0.15f;
    }

    private static bool NeedsFullRest(CMUCasteCoordinationComponent member, float wounds, TimeSpan now)
    {
        // Once the last burst is stale, rotate sooner on a cheap exit.
        // A costly retreat keeps the larger reserve for the next run.
        var allowance = Math.Clamp(0.18f - member.ExitCost * 0.4f, 0.08f, 0.16f);
        return wounds > 0 && (wounds > allowance || now - member.Departed < TimeSpan.FromSeconds(5) ||
            member.RecentRifles.Exists(s => now - s.Seen < TimeSpan.FromSeconds(5)));
    }

    private bool CanRotate(EntityUid id, CMUCasteCoordinationComponent member, float wounds, TimeSpan now)
    {
        if (now - member.Departed < TimeSpan.FromSeconds(1.2) || _flames.IsOnFire(id))
            return false;
        if (IsArtillery(id)) return wounds <= 0.12f;
        if (member.Builder || member.ReturnReport is not {} destination) return wounds <= 0.09f;
        member.RecoverFully = RiskyMeleePass(id, member, destination, now);
        if (member.RecoverFully)
        {
            // A dangerous lane still needs a full reserve. Don't hold two
            // healthy fighters for the last scratch after the guns moved.
            if (NeedsFullRest(member, wounds, now)) return false;
            member.RecoverFully = false;
            return true;
        }

        // Budget for another exchange plus the observed cost of escaping
        // this lane. A covered exit allows a much earlier second pass.
        var reserve = Math.Min(6, member.KnownOpposition) * 0.022f + member.ExitCost * 0.45f;
        return wounds <= Math.Clamp((IsRunner(id) ? 0.34f : 0.38f) - reserve, 0.12f, 0.34f);
    }

    // Keep the faster resting regeneration until there is a plausible
    // partner or an active pair that may need relief. Two resting fighters
    // can qualify together without either having to stand up first.
    private bool HasRotationOpportunity(EntityUid uid, CMUCasteCoordinationComponent member, TimeSpan now)
    {
        foreach (var friend in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.GetMapCoordinates(uid), 9))
        {
            var id = friend.Owner;
            var mate = friend.Comp;
            if (id == uid || !AvailableFighter(id, mate, member.Nest) || !_coordinationHive.FromSameHive(uid, id)) continue;
            if (mate.Strike is { Broken: false }) return true;
            if (mate.Withdrawing && _weeds.IsOnFriendlyWeeds(id) && _thresholds.TryGetIncapThreshold(id, out var limit) &&
                CanRotate(id, mate, _damage.GetTotalDamage(id).Float() / limit.Value.Float(), now)) return true;
        }
        return false;
    }

    // Swap on the way out, while the wing can still cover the join.
    // Do not reserve a body that is guarding, player-controlled, in a
    // different pocket, or unable to survive this particular approach.
    private bool TryRelief(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent member,
        CasteStrike previous, EntityCoordinates home, float wounds, TimeSpan now, bool early = false)
    {
        var leaving = previous.Partner(uid);
        var here = _xform.GetMoverCoordinates(uid);
        if (wounds > 0.3f || brain.EscapePoint != null || brain.Disengaging ||
            !AvailableFighter(uid, member, member.Nest) || HasComp<XenoLeapingComponent>(uid) ||
            TerminatingOrDeleted(leaving) || !TryComp<CMUCasteCoordinationComponent>(leaving, out var departed) ||
            previous.Report.EntityId != home.EntityId || IsArtillery(uid) ||
            !early && (!departed.Withdrawing || now - departed.Departed > TimeSpan.FromSeconds(2)) ||
            early && (!HasBackup(uid, previous) || departed.Finish != null || departed.Opening != null ||
                departed.Guarding != null || !AvailableFighter(leaving, departed, member.Nest) ||
                HasComp<XenoLeapingComponent>(leaving) || WoundFraction(leaving) < wounds + 0.15f)) return false;

        var exposed = brain.TookHit || VisibleRifle(uid, 8, out _);
        EntityUid? best = null;
        var cost = float.MaxValue;
        foreach (var candidate in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.ToMapCoordinates(here), 8))
        {
            var id = candidate.Owner;
            var mate = candidate.Comp;
            if (id == uid || id == leaving || mate.Strike != null || mate.Finish != null || mate.Opening != null ||
                mate.Pincer != null || mate.Escort != null || mate.StagingGas || mate.BreakApproach || IsArtillery(id) ||
                !AvailableFighter(id, mate, member.Nest) || !_coordinationHive.FromSameHive(uid, id) ||
                _flames.IsOnFire(id) || HasComp<XenoLeapingComponent>(id) ||
                !TryComp<CMURunnerCombatComponent>(id, out var other) || other.TookHit || other.Disengaging ||
                other.EscapePoint != null || other.TackleTarget != null) continue;
            var at = _xform.GetMoverCoordinates(id);
            if (at.EntityId != here.EntityId) continue;
            var hurt = WoundFraction(id);
            var joining = mate.FrontGuard == uid || mate.FrontGuard == leaving;
            if (joining && hurt < 0.33f && !mate.Withdrawing && mate.PassContacts == 0 &&
                Vector2.DistanceSquared(at.Position, here.Position) <= 12.25f &&
                _steering.CanMoveStraightTo(id, _xform.ToMapCoordinates(here)))
            {
                best = id;
                break;
            }
            var reserve = ReadyReserve(id, mate, hurt, now);
            if (mate.Withdrawing)
            {
                if (!reserve && (!CanRotate(id, mate, hurt, now) ||
                    !(mate.Sortie != null && mate.SortieUntil > now && hurt <= 0.20f) &&
                    (!_weeds.IsOnFriendlyWeeds(id) || !mate.ReadyAtNest && !HasComp<XenoRestingComponent>(id)))) continue;
            }
            else if (hurt > 0.15f || mate.PassContacts > 0 || other.Target != null && other.Target != brain.Target)
                continue;
            // A fighter exiting after a short hit is often still healthy.
            // Don't send a heavily wounded relief and swap them straight back.
            if (hurt > 0.16f && hurt > WoundFraction(leaving) ||
                early && hurt + 0.1f >= WoundFraction(leaving) ||
                !reserve && NeedsFullRest(mate, hurt, now) && RiskyMeleePass(id, mate, previous.Report, now)) continue;
            var distance = Vector2.Distance(at.Position, here.Position);
            var canShoot = brain.Target is {} target && !TerminatingOrDeleted(target) && _mob.IsAlive(target) &&
                           _interaction.InRangeUnobstructed(id, target, 10) && CanFireFromHere(id, target);
            if (!canShoot)
            {
                // Allow an extra stride for a fresh replacement when
                // the current partner can safely hold the corner.
                var reach = wounds < 0.15f && !brain.TookHit ? 4.5f : 3f;
                if (exposed && distance > reach ||
                    distance > 2.5f && !_steering.CanMoveStraightTo(id, _xform.ToMapCoordinates(here))) continue;
            }
            var score = distance + 6 * hurt - (canShoot ? 3 : 0);
            if (score >= cost) continue;
            best = id;
            cost = score;
        }
        if (best is not {} relief) return false;
        if (HasComp<XenoRestingComponent>(relief))
        {
            LeaveRest(relief, Comp<CMURunnerCombatComponent>(relief));
            if (HasComp<XenoRestingComponent>(relief)) return false;
        }
        var replacement = Comp<CMUCasteCoordinationComponent>(relief);
        replacement.Relieving = leaving;
        replacement.ReliefAt = now;
        if (early)
        {
            departed.BreakApproach = true;
            departed.NextSupport = now;
            departed.ReturnReport = previous.Report;
        }
        CancelPincer(member);
        EndStrike(member);
        StartStrike(uid, relief, previous.Report, now);
        if (previous.Screen is {} cloud && now - cloud.Started < TimeSpan.FromSeconds(12))
            member.Strike!.Screen = cloud;
        brain.PlanReason = "Keep pressure while the fresh wing rotates in";
        return true;
    }

    private bool RotateBeforeBreak(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        EntityCoordinates home, float wounds, TimeSpan now)
    {
        if (a.Strike is not { Broken: false } strike || a.Withdrawing || a.Finish != null || a.Opening != null ||
            a.PassContacts > 0 || a.Guarding != null || now < a.NextRotation ||
            now - strike.Started < TimeSpan.FromSeconds(1) ||
            strike.Screen != null && now - strike.Started < TimeSpan.FromSeconds(3.5)) return false;
        a.NextRotation = now + TimeSpan.FromSeconds(0.3);
        var wing = strike.Partner(uid);
        if (!HasBackup(uid, strike) || WoundFraction(wing) < 0.16f ||
            !TryComp<CMURunnerCombatComponent>(wing, out var other) || other.TackleTarget != null ||
            other.Target is {} target && CanPickOff(wing, target, now)) return false;
        return TryRelief(uid, brain, a, strike, home, wounds, now, early: true);
    }
}

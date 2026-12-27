using System.Numerics;
using Content.Shared._RMC14.Xenonids.Crest;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Rest;
using Content.Shared._RMC14.Xenonids.ScissorCut;
using Content.Shared.DoAfter;
using Robust.Shared.Map;
using Robust.Shared.Player;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMUCasteCoordinationComponent
{
    public TimeSpan NextReserveCheck;
    public TimeSpan LastReserveLaunch;
    public EntityCoordinates? EmptyPost;
    public TimeSpan AvoidPostUntil;
}

public sealed partial class CMURunnerCombatSystem
{
    // Readiness for a short supported pass is distinct from readiness
    // for a full assault. Never let an old bad crossing prevent a healthy
    // pair from looking for a new angle. The landing still needs an exit.
    private bool ReadyReserve(EntityUid id, CMUCasteCoordinationComponent a, float wounds, TimeSpan now,
        bool pairedEntry = false)
    {
        if (!a.Withdrawing || a.Strike != null || a.Escort != null || a.Opening != null ||
            a.Finish != null || a.StagingGas || a.BreakApproach || a.Sortie != null || a.Peek != null ||
            a.FrontGuard != null || a.WaitingForMeleeUntil > now ||
            now - a.Departed < TimeSpan.FromSeconds(1.25) ||
            a.LastReserveLaunch != default && now - a.LastReserveLaunch < TimeSpan.FromSeconds(3) ||
            a.RecentRifles.Exists(s => now - s.Seen < TimeSpan.FromSeconds(1.25)) ||
            IsArtillery(id) || _flames.IsOnFire(id) || HasComp<XenoLeapingComponent>(id) ||
            !_weeds.IsOnFriendlyWeeds(id) || !TryComp<CMURunnerCombatComponent>(id, out var brain) ||
            brain.TookHit || brain.TackleTarget != null || brain.Disengaging || brain.EscapePoint != null)
            return false;
        // For a supported entry the caller budgets the combined wounds.
        // The landing forecast still checks the current exit individually.
        if (pairedEntry) return wounds <= 0.30f;
        var margin = IsBackliner(id) ? 0.27f : 0.25f - Math.Min(0.09f, a.ExitCost * 0.2f);
        return wounds <= margin;
    }

    // Acid Ball immobilizes the shooter for the windup. A call for
    // support must not make the replacement stand still in crossfire.
    private bool CanChargeBall(EntityUid uid, CMURunnerCombatComponent brain)
    {
        if (!TryComp<CMUCasteCoordinationComponent>(uid, out var a) || a.Nest == null) return true;
        var now = _time.CurTime;
        if (a.Withdrawing && !_weeds.IsOnFriendlyWeeds(uid)) return false;
        if (!_thresholds.TryGetIncapThreshold(uid, out var limit)) return false;
        var incoming = IncomingRate(brain.IncomingHits, now);
        if (WoundFraction(uid) + incoming * 1.5f / Math.Max(1, limit.Value.Float()) >= 0.58f) return false;
        return EstimateOpposition(uid, brain, now) < 3;
    }

    // A returning shooter can cover a teammate without stopping to
    // channel or turning back into the lane. Use only mobile attacks,
    // and leave all movement to the existing withdrawal planner.
    private void FireWhileLeaving(EntityUid uid, CMURunnerCombatComponent brain,
        CMUCasteCoordinationComponent a, TimeSpan now)
    {
        if (now < a.NextPeel || a.RecentRifles.Count == 0 || a.Guarding != null ||
            a.Bombarding || !TryComp<CMUCasteCombatComponent>(uid, out var kit) || kit.FiringDistance <= 0 ||
            WoundFraction(uid) > 0.42f || HasComp<XenoLeapingComponent>(uid) ||
            HasComp<XenoRestingComponent>(uid) || HasComp<ActiveDoAfterComponent>(uid)) return;
        for (var i = a.RecentRifles.Count - 1; i >= 0; i--)
        {
            var (gun, _, seen) = a.RecentRifles[i];
            if (now - seen > TimeSpan.FromSeconds(2)) break;
            if (TerminatingOrDeleted(gun) || !_mob.IsAlive(gun) ||
                !CanHunt(uid, gun) || !_interaction.InRangeUnobstructed(uid, gun, 10)) continue;
            var gap = Vector2.Distance(_xform.GetWorldPosition(uid), _xform.GetWorldPosition(gun));
            var spit = RangedResponse(uid, gun, gap);
            if (spit is not ("ActionXenoSpit" or "ActionXenoSpitPraetorian")) continue;
            if (!TryCasteAction(uid, brain, gun, spit)) continue;
            a.NextPeel = now + TimeSpan.FromSeconds(0.45);
            a.ReturnReport = _xform.GetMoverCoordinates(gun);
            return;
        }
    }

    // Run from the weeds, including while both candidates are still
    // resting. Choose one local replacement team, leaving the hurt
    // fighters on native healing and keeping the next reserve in place.
    private bool TryRecoveryShift(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        EntityCoordinates here, EntityCoordinates home, float wounds, TimeSpan now)
    {
        if (now < a.NextReserveCheck || wounds > 0.27f || !AvailableFighter(uid, a, a.Nest)) return false;
        a.NextReserveCheck = now + TimeSpan.FromSeconds(0.35);
        var ordinary = ReadyReserve(uid, a, wounds, now);
        if (!ordinary && (!IsFrontliner(uid) && !HasComp<XenoCrestComponent>(uid) ||
            !ReadyReserve(uid, a, wounds, now, pairedEntry: true))) return false;

        var origin = _xform.ToMapCoordinates(here);
        var report = a.ReturnReport;
        var latest = now - TimeSpan.FromSeconds(12);
        EntityUid? patient = null;
        var worst = Math.Max(0.16f, wounds + 0.07f);
        var idle = true;
        var allies = _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(origin, 9);
        foreach (var ally in allies)
        {
            var id = ally.Owner;
            var mate = ally.Comp;
            if (!SharedRally(a.Nest, mate.Nest) || !_coordinationHive.FromSameHive(uid, id) ||
                !_mob.IsAlive(id) || HasComp<ActorComponent>(id) || mate.Builder) continue;
            if (mate.Strike is { Broken: false } || mate.Sortie != null) return false;
            if (mate.Peek != null || mate.Guarding != null || mate.StagingGas ||
                now - mate.LastContact < TimeSpan.FromSeconds(3) ||
                now - mate.Departed < TimeSpan.FromSeconds(3) ||
                now - mate.VolleyUntil < TimeSpan.FromSeconds(2.25)) idle = false;
            // Share snapshots, never a hidden target's current position.
            foreach (var (_, at, seen) in mate.RecentRifles)
            {
                if (seen <= latest || at.MapId != origin.MapId) continue;
                report = _xform.ToCoordinates(here.EntityId, at);
                latest = seen;
            }
            if (id == uid || !mate.Withdrawing) continue;
            var hurt = WoundFraction(id);
            if (hurt > worst)
            {
                worst = hurt;
                patient = id;
            }
        }
        if (patient is not {} replacing) return false;
        report ??= Comp<CMUCasteCoordinationComponent>(replacing).ReturnReport;

        // Select the casualty first. A lightly injured shooter may qualify
        // for either role, but must not be assigned to both in one pass.
        EntityUid? partner = null;
        var best = float.MaxValue;
        foreach (var ally in allies)
        {
            var id = ally.Owner;
            var mate = ally.Comp;
            if (id == uid || id == replacing || !mate.Withdrawing ||
                !_coordinationHive.FromSameHive(uid, id) || !AvailableFighter(id, mate, a.Nest)) continue;
            var hurt = WoundFraction(id);
            var paired = IsFrontliner(uid) && IsFrontliner(id) &&
                HasComp<XenoScissorCutComponent>(uid) != HasComp<XenoScissorCutComponent>(id) &&
                hurt + wounds <= 0.38f && Math.Max(hurt, wounds) <= 0.25f;
            // An idle Defender can lead a short cut while the Warrior
            // recovers. Never pull one off the Boiler or into a solo dive.
            var guardedCut = idle && hurt + wounds <= 0.38f && Math.Max(hurt, wounds) <= 0.24f &&
                (HasComp<XenoCrestComponent>(uid) && HasComp<XenoScissorCutComponent>(id) ||
                 HasComp<XenoScissorCutComponent>(uid) && HasComp<XenoCrestComponent>(id));
            if (!ordinary && !paired && !guardedCut || hurt + 0.05f >= worst ||
                !ReadyReserve(id, mate, hurt, now, pairedEntry: paired || guardedCut)) continue;
            var atMate = _xform.GetMoverCoordinates(id);
            var distance = Vector2.Distance(atMate.Position, here.Position);
            if (atMate.EntityId != here.EntityId || distance > 8 ||
                !_interaction.InRangeUnobstructed(uid, id, 8)) continue;
            // Prefer a healthy melee / ranged combination. Don't pull
            // two shooters out of recovery together to do a single peek.
            if (IsBackliner(uid) && IsBackliner(id)) continue;
            // A complementary pair can stage behind cover while the
            // shooters heal. Both still need a real exit before entering.
            if (!paired && !guardedCut && !IsBackliner(uid) && !IsBackliner(id) &&
                (a.KnownOpposition >= 3 || mate.KnownOpposition >= 3)) continue;
            var cost = 12 * hurt + distance * 0.3f +
                (paired ? -3 : IsBackliner(id) == IsBackliner(uid) ? 2 : 0);
            if (cost >= best) continue;
            best = cost;
            partner = id;
            report ??= mate.ReturnReport;
        }

        if (report is not {} site || site.EntityId != here.EntityId ||
            !site.IsValid(EntityManager) || Vector2.DistanceSquared(site.Position, here.Position) < 4)
            return false;
        if (partner is not {} buddy)
        {
            if (!ordinary || !LaunchSortie(uid, brain, a, home, now, site)) return false;
            RecordRelief(a);
            return true;
        }

        var other = Comp<CMURunnerCombatComponent>(buddy);
        LeaveRest(uid, brain);
        if (brain.RestingInCover) return false;
        LeaveRest(buddy, other);
        if (other.RestingInCover) return false;
        var wing = Comp<CMUCasteCoordinationComponent>(buddy);
        a.ReturnReport = wing.ReturnReport = site;
        var lead = IsBackliner(uid) || !IsBackliner(buddy) && WoundFraction(buddy) < wounds ? buddy : uid;
        if (HasComp<XenoCrestComponent>(uid) && HasComp<XenoScissorCutComponent>(buddy)) lead = uid;
        if (HasComp<XenoCrestComponent>(buddy) && HasComp<XenoScissorCutComponent>(uid)) lead = buddy;
        StartStrike(lead, lead == uid ? buddy : uid, site, now);
        RecordRelief(a);
        RecordRelief(wing);
        return true;

        void RecordRelief(CMUCasteCoordinationComponent relief)
        {
            relief.Relieving = replacing;
            relief.ReliefAt = relief.LastReserveLaunch = now;
        }
    }
}

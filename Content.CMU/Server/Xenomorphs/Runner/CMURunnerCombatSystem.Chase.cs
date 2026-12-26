using System.Numerics;
using Content.Server.NPC.Components;
using Content.Shared._RMC14.Slow;
using Content.Shared.NPC;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    // Sample each marine independently. A focus swap must not turn the distance
    // between two people into one enormous velocity.
    private static void TrackPursuer(RunnerSighting track, MapCoordinates position, TimeSpan now)
    {
        track.Position = position;
        track.Seen = now;
        var elapsed = (float) (now - track.Sample).TotalSeconds;
        if (elapsed < 0.13f)
            return;
        var velocity = (position.Position - track.Previous.Position) / elapsed;
        track.Tracked = elapsed < 0.5f && velocity.LengthSquared() < 64;
        track.Velocity = track.Tracked ? velocity : Vector2.Zero;
        track.Sample = now;
        track.Previous = position;
    }

    private void SetTactic(RunnerAmbush plan, RunnerTactic tactic, EntityCoordinates? point, TimeSpan now)
    {
        if (plan.Tactic != tactic)
        {
            plan.Changes++;
            plan.Commitment = now + TimeSpan.FromSeconds(0.36);
        }
        plan.Tactic = tactic;
        plan.FightPoint = point;
    }

    private void ReviewChase(EntityUid uid, CMURunnerCombatComponent brain, RunnerAmbush plan,
        EntityUid target, bool observed, MapCoordinates threat, MapCoordinates here, TimeSpan now, bool hit)
    {
        if (plan.Second || plan.Phase == AmbushPhase.Intercept && plan.Pass == null)
            return;
        if (plan.Partner?.Marine == target)
            (plan.Lead, plan.Partner) = (plan.Partner, plan.Lead);
        if (observed)
        {
            if (plan.Lead?.Marine != target)
                plan.Lead = new RunnerSighting(target, threat, now);
            TrackPursuer(plan.Lead, threat, now);
        }
        // During a pass a remembered partner can clear the edge of a wall
        // between broad scans. Refresh only on an actual sighting.
        var observer = brain.SupportingMarine ?? (plan.Pass != null ? plan.Partner?.Marine : null);
        if (observer is {} ally && ally != target && !TerminatingOrDeleted(ally) && _mob.IsAlive(ally))
        {
            var location = _xform.GetMapCoordinates(ally);
            if (here.InRange(location, 10) && _examine.InRangeUnOccluded(here, location, 10, null))
            {
                if (plan.Partner?.Marine != ally)
                    plan.Partner = new RunnerSighting(ally, location, now);
                TrackPursuer(plan.Partner, location, now);
            }
        }
        if (plan.Pass != null || now - plan.Started < TimeSpan.FromSeconds(0.32) || now < plan.NextReview && !hit)
            return;
        plan.NextReview = now + TimeSpan.FromSeconds(0.16);
        var active = plan.Approach != null;
        // Steering can report NoPath during the native post-leap root. There
        // has been no chance to try the exit yet. Allow a short run after release.
        if (active && plan.Tactic == RunnerTactic.Skirmish && TryComp<RMCRootedComponent>(uid, out var root))
        {
            var release = root.ExpiresAt + TimeSpan.FromSeconds(0.45);
            if (release > plan.Commitment)
                plan.Commitment = release;
            return;
        }
        var expired = active && now >= plan.OpportunityUntil;
        var failed = active && now >= plan.Commitment && TryComp<NPCSteeringComponent>(uid, out var steering) &&
                     steering.Status == SteeringStatus.NoPath;
        if (active && (expired || failed || hit && plan.Tactic != RunnerTactic.Skirmish))
        {
            AbandonApproach(plan, now);
            return;
        }
        if (plan.Lead is not { Tracked: true } lead || plan.Partner is not { Tracked: true } partner ||
            now - lead.Seen > TimeSpan.FromSeconds(0.85) || now - partner.Seen > TimeSpan.FromSeconds(1.1))
            return;

        // Compare observations at the same instant. Seeing one pursuer for a few
        // more ticks through a doorway otherwise looks just like a split.
        var common = lead.Seen < partner.Seen ? lead.Seen : partner.Seen;
        var separation = partner.Position.Position - lead.Position.Position
            + partner.Velocity * (float) (common - partner.Seen).TotalSeconds
            - lead.Velocity * (float) (common - lead.Seen).TotalSeconds;
        var spread = separation.Length();
        var divergence = Vector2.Dot(partner.Velocity - lead.Velocity, Bearing(separation));
        var retreating = Vector2.Dot(lead.Velocity, Bearing(here.Position - lead.Position.Position)) < -1;
        var heldBack = partner.Velocity.LengthSquared() < 0.36f && lead.Velocity.LengthSquared() > 1.2f;
        var splitting = spread > 3.5f || spread > 1.22f && (divergence > 1.6f || heldBack);
        var rejoined = spread < 2.6f && divergence < 0.3f && !retreating;
        if (active && rejoined && now >= plan.Commitment)
        {
            AbandonApproach(plan, now);
            return;
        }
        if (plan.Tactic == RunnerTactic.Skirmish || now < plan.Commitment || !splitting && !retreating || !observed && active ||
            plan.Tactic == RunnerTactic.BreakContact && common < plan.Commitment ||
            ReadyLeap(uid) == null)
            return;

        var tactic = retreating ? RunnerTactic.Pursue : RunnerTactic.Intercept;
        var projected = lead.Position.Offset(lead.Velocity * 0.65f);
        if (CoverAt(lead.Position, projected) == 3)
            projected = lead.Position;
        if (active && plan.Tactic == tactic && plan.FightPoint is {} predicted &&
            _xform.ToMapCoordinates(predicted).InRange(projected, 1.5f))
            return;

        var approach = FindApproach(uid, projected, partner.Position, tactic);
        if (approach == null)
            return;
        SetTactic(plan, tactic, _xform.ToCoordinates(plan.Corner.EntityId, projected), now);
        plan.Approach = approach;
        plan.OpportunityUntil = now + TimeSpan.FromSeconds(1.75);
    }

    private void AbandonApproach(RunnerAmbush plan, TimeSpan now)
    {
        plan.Approach = null;
        if (plan.Phase != AmbushPhase.DrawPursuit)
            plan.Phase = AmbushPhase.CrossEntrance;
        SetTactic(plan, RunnerTactic.BreakContact, plan.Pocket, now);
        plan.Commitment = now + TimeSpan.FromSeconds(0.9);
    }

    // Draw the pursuer off the partner's lane without rooting ourselves
    // on a leap. Keep the next turn close enough to reverse on contact.
    private EntityCoordinates? FindPassExit(EntityUid uid, MapCoordinates here, MapCoordinates lead,
        MapCoordinates support)
    {
        var origin = _xform.GetMoverCoordinates(uid);
        var (layer, mask) = _physics.GetHardCollision(uid);
        var best = float.PositiveInfinity;
        EntityCoordinates? exit = null;
        foreach (var (poly, cost) in ReachableFloor(origin, layer, mask))
        {
            if (cost is < 1.5f or > 5 || poly.Box.Width < 0.6f || poly.Box.Height < 0.6f)
                continue;
            var point = _xform.ToMapCoordinates(poly.Coordinates);
            var gap = Vector2.Distance(point.Position, lead.Position);
            var score = MathF.Abs(gap - 5.5f) + 0.3f * cost;
            if (score >= best || gap < 3 || here.InRange(point, 1.4f) ||
                CoverAt(support, point) < 3 || CoverAt(lead, point) < 3 || !_steering.CanMoveStraightTo(uid, point))
                continue;
            best = score;
            exit = poly.Coordinates;
        }
        return exit;
    }

    // Score a location to meet a moving contact. A near pass favors ground
    // already within reach. Chasing a retreat favors cutting across its path.
    private EntityCoordinates? FindApproach(EntityUid uid, MapCoordinates projected,
        MapCoordinates partner, RunnerTactic tactic)
    {
        var origin = _xform.GetMoverCoordinates(uid);
        var (layer, mask) = _physics.GetHardCollision(uid);
        var best = float.PositiveInfinity;
        EntityCoordinates? result = null;
        foreach (var (poly, cost) in ReachableFloor(origin, layer, mask))
        {
            if (cost > 8 || poly.Box.Width < 0.55f || poly.Box.Height < 0.55f)
                continue;
            var point = _xform.ToMapCoordinates(poly.Coordinates);
            var distance = Vector2.Distance(point.Position, projected.Position);
            if (distance is < 1.5f or > 7.5f || point.InRange(partner, 2.5f))
                continue;
            var score = 0.32f * cost + MathF.Abs(distance - (tactic == RunnerTactic.Pursue ? 3 : 5.4f));
            if (score >= best || point.InRange(partner, 10) && CoverAt(partner, point) < 3)
                continue;
            if (CoverAt(projected, point) < 3)
                score += tactic == RunnerTactic.Pursue ? -0.5f : 2;
            if (!_steering.CanMoveStraightTo(uid, point))
                score += 1.5f;
            if (score >= best)
                continue;
            result = poly.Coordinates;
            best = score;
        }
        return result;
    }
}

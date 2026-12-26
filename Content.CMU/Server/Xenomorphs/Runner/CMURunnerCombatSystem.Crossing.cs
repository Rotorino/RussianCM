using System.Linq;
using System.Numerics;
using Content.Server.NPC.Pathfinding;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Xenonids.Rest;
using Content.Shared.Movement.Components;
using Content.Shared.Stunnable;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    // null resumes ordinary pair movement, false releases the individual
    // combat evaluator, true means this tick already issued movement.
    private bool? PrepareCrossing(EntityUid uid, CMURunnerCombatComponent brain,
        CMUCasteCoordinationComponent member, CasteStrike strike, EntityCoordinates here, TimeSpan now)
    {
        var lead = strike.Lead;
        var wing = strike.Wing;
        if (!TryComp<CMUCasteCombatComponent>(lead, out var attacker) ||
            attacker.Opener?.Id is not ("ActionXenoLunge" or "ActionXenoScissorCut") ||
            !TryComp<CMUCasteCombatComponent>(wing, out var ranged) || ranged.FiringDistance <= 0 ||
            !TryComp<CMUCasteCoordinationComponent>(wing, out var support) ||
            !TryComp<CMUCasteCoordinationComponent>(lead, out var front) ||
            member.BreakApproach || member.PassContacts > 0 || brain.Disengaging ||
            HasComp<StunnedComponent>(uid) || HasComp<XenoRestingComponent>(uid)) return null;

        var report = strike.Report;
        var origin = _xform.GetMoverCoordinates(lead);
        var shooter = _xform.GetMoverCoordinates(wing);
        var distance = Vector2.Distance(origin.Position, report.Position);
        var target = strike.Focus;
        var visible = target is {} enemy && !TerminatingOrDeleted(enemy) && _mob.IsAlive(enemy) &&
                      CanHunt(uid, enemy) && _interaction.InRangeUnobstructed(uid, enemy, 10) &&
                      !HasBallisticCover(_xform.ToMapCoordinates(here), _xform.ToMapCoordinates(report));
        var point = _xform.ToMapCoordinates(report);
        var fired = target != null && support.VolleyTarget == target && support.VolleyUntil > now;
        if (visible && target is {} contact)
        {
            if (CanPickOff(uid, contact, now) || _interaction.InRangeUnobstructed(uid, contact, 2)) return false;
            brain.Target = contact;
            if (uid == wing)
            {
                strike.FiringPoint = null;
                // A clear shot should not wait for the melee partner to
                // emerge. Never aim at a report through a wall.
                if (!fired && distance <= 8 && now >= front.NextVolley && now >= support.NextPeel &&
                    AvailableFighter(uid, support, front.Nest) && support.Guarding == null &&
                    RangedResponse(uid, contact, Vector2.Distance(here.Position, report.Position)) is {} shot)
                {
                    front.NextVolley = now + TimeSpan.FromSeconds(0.35);
                    FireOpening(new CasteOpening(lead, wing, contact, "CoverAdvance", shot, now), front, now);
                    return true;
                }
                return false;
            }

            // Do not stand in the open waiting for an ally that has just
            // fired and taken a step behind the jamb.
            if (distance <= 4.05f || CanStrikeNow(uid, contact, now) && strike.Approach.Count == 0)
            {
                strike.Approach.Clear();
                if (brain.Decision is RunnerDecision.Flanking or RunnerDecision.AdvancingTogether or RunnerDecision.WaitingForOpening)
                    brain.NextThink = now;
                return false;
            }
            // A shot is not a stun. Budget for fire from the other visible
            // rifles, including the time to get back behind the corner.
            var speed = Math.Max(1, Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed);
            var seconds = (distance - 3.9f) / speed;
            var step = here.Offset(Bearing(report.Position - here.Position) * (distance - 3.8f));
            var screened = false;
            if (seconds <= 0.7f && strike.Approach.Count == 0)
            {
                // A cloud has to cover the last step as well as the launch
                // tile. A fresh shot still overrides the visibility discount.
                var smoke = NearbyGas(here);
                screened = BoilerGas.Obscures(smoke, here.Position, report.Position) &&
                           BoilerGas.Obscures(smoke, step.Position, report.Position);
            }
            if (strike.Approach.Count == 0 && seconds > 0.2f && (screened || fired || brain.TookHit) &&
                _thresholds.TryGetIncapThreshold(uid, out var hp))
            {
                var rifles = EstimateOpposition(uid, brain, now);
                var rate = Math.Max(IncomingRate(brain.IncomingHits, now), (rifles - (screened ? 0.65f : 0)) * 90);
                var projected = _damage.GetTotalDamage(uid).Float() + rate * (seconds + 0.4f);
                if (front.BreachTarget != contact && rifles >= 3 && projected > hp.Value.Float() * 0.5f)
                {
                    if (now >= strike.NextAngle)
                    {
                        strike.NextAngle = now + TimeSpan.FromSeconds(0.8f);
                        FindCoveredApproach(uid, strike, front, here, point, now);
                    }
                    if (strike.Approach.Count == 0)
                    {
                        front.BreakApproach = true;
                        front.NextSupport = now;
                        _steering.Unregister(uid);
                        brain.PlanReason = "Abort the crossing before the next rifle burst";
                        return true;
                    }
                }
            }
            if ((screened || fired) && strike.Approach.Count == 0)
            {
                // Close just the remaining distance to ability range while
                // the shooter repositions. Re-evaluate damage every tick.
                if (seconds <= 0.7f && _thresholds.TryGetIncapThreshold(uid, out var limit) &&
                    _damage.GetTotalDamage(uid).Float() + IncomingRate(brain.IncomingHits, now) *
                    (seconds + 0.35f) < limit.Value.Float() * 0.55f)
                {
                    var (layer, mask) = _physics.GetHardCollision(uid);
                    if (ClearReturnStep(uid, here, step, layer, mask))
                    {
                        brain.Decision = RunnerDecision.ClosingToStrike;
                        brain.PlanReason = screened ? "Close to ability range through Boiler gas" :
                            "Close to ability range during allied fire";
                        brain.NextThink = now;
                        Move(uid, step, 0.06f, immediate: true);
                        return true;
                    }
                }
                return false;
            }
        }

        if (distance > 11 || now - strike.Started > TimeSpan.FromSeconds(6)) return null;
        if (uid == wing)
        {
            if (support.ChargingBall != null || brain.TookHit || fired || support.VolleyUntil > now ||
                Vector2.DistanceSquared(shooter.Position, origin.Position) > 36) return null;
            // Move to the first usable edge of cover, not the back of the
            // melee fighter. The caster still needs its own sighting to fire.
            if (now >= strike.NextFiringPoint)
            {
                strike.NextFiringPoint = now + TimeSpan.FromSeconds(0.55);
                strike.FiringPoint = null;
                var posts = NearbyPosts(uid, here);
                var (layer, mask) = _physics.GetHardCollision(uid);
                var best = float.MaxValue;
                foreach (var (poly, travel) in ReachableFloor(here, layer, mask))
                {
                    var at = poly.Coordinates;
                    var range = Vector2.Distance(at.Position, report.Position);
                    if (travel > 5 || range < 3 || range > 8.5f ||
                        Vector2.DistanceSquared(at.Position, origin.Position) > 36) continue;
                    var cost = travel + Math.Abs(range - ranged.FiringDistance) * 0.4f + Crowding(posts, at.Position);
                    if (cost >= best || HasBallisticCover(point, _xform.ToMapCoordinates(at)) ||
                        !ClearReturnStep(uid, here, at, layer, mask)) continue;
                    strike.FiringPoint = at;
                    best = cost;
                }
            }
            if (strike.FiringPoint is not {} post || Vector2.DistanceSquared(post.Position, here.Position) < 0.09f)
                return null;
            brain.Decision = RunnerDecision.AdvancingTogether;
            brain.PlanReason = "Take a firing angle for the melee partner";
            Move(uid, post, 0.18f, immediate: true);
            return true;
        }

        if (strike.FlankTarget is {} old && Vector2.DistanceSquared(old.Position, report.Position) > 4 ||
            now >= strike.AngleUntil || brain.TookHit && WoundFraction(uid) > 0.35f) strike.Approach.Clear();
        if (strike.Approach.Count == 0 && now >= strike.NextAngle &&
            (visible || front.ShortPass) && distance > 4)
        {
            strike.NextAngle = now + TimeSpan.FromSeconds(1.25);
            FindCoveredApproach(uid, strike, front, here, point, now);
        }

        // A flank planned in shelter can be exposed by a moving squad.
        // Give up a long crossing when a new crossfire actually reaches us.
        if (strike.Approach.Count > 0 && distance > 4.5f && brain.TookHit &&
            front.RecentRifles.Count(s => now - s.Seen < TimeSpan.FromSeconds(0.6f)) >= 2 &&
            EstimateOpposition(uid, brain, now) >= 3)
        {
            strike.Approach.Clear();
            front.BreakApproach = true;
            front.NextSupport = now;
            _steering.Unregister(uid);
            brain.PlanReason = "Abort the crossing before the next rifle burst";
            return true;
        }
        while (strike.Approach.TryPeek(out var next))
        {
            if (Vector2.DistanceSquared(here.Position, next.Position) <= 0.14f)
            {
                strike.Approach.Dequeue();
                continue;
            }
            var (layer, mask) = _physics.GetHardCollision(uid);
            if (!ClearReturnStep(uid, here, next, layer, mask))
            {
                strike.Approach.Clear();
                break;
            }
            brain.Decision = RunnerDecision.Flanking;
            brain.PlanReason = "Flank behind cover to avoid supporting rifles";
            Move(uid, next, 0.15f, immediate: true);
            return true;
        }

        if (!visible && !brain.TookHit && !fired && front.ShortPass && distance <= 8 &&
            strike.FiringPoint != null && HasBallisticCover(point, _xform.ToMapCoordinates(here)))
        {
            if (!strike.Staged)
            {
                strike.Staged = true;
                strike.StageUntil = now + TimeSpan.FromSeconds(0.65);
            }
            if (now < strike.StageUntil && strike.FiringPoint is {} edge)
            {
                // Come up to the last protected stride behind the shooter.
                // If the wing has already arrived, move with it immediately.
                var toward = edge.Position - here.Position;
                var extraTravel = Vector2.Distance(shooter.Position, edge.Position) -
                               toward.Length();
                if (extraTravel > 0.4f)
                {
                    var (layer, mask) = _physics.GetHardCollision(uid);
                    var step = here.Offset(Bearing(toward) * Math.Min(0.55f, toward.Length()));
                    if (toward.Length() > 0.75f && HasBallisticCover(point, _xform.ToMapCoordinates(step)) &&
                        ClearReturnStep(uid, here, step, layer, mask))
                        Move(uid, step, 0.08f, immediate: true);
                    else
                        _steering.Unregister(uid);
                    brain.Decision = RunnerDecision.WaitingForOpening;
                    brain.PlanReason = "Stay behind cover until the ranged partner peeks";
                    return true;
                }
            }
        }
        // A visible shooter must not get free shots because the partner
        // is more than one tile back. Use the normal combat or evasion logic.
        if (visible && (brain.TookHit || support.VolleyUntil > now || distance <= 5.5f)) return false;
        if (!visible && support.VolleyUntil > now && now - strike.Seen < TimeSpan.FromSeconds(0.75) &&
            distance > 4 && Vector2.DistanceSquared(here.Position, shooter.Position) < 16)
        {
            Move(uid, report, 3.6f, immediate: true);
            brain.Decision = RunnerDecision.AdvancingTogether;
            brain.PlanReason = "Round the corner with the opening shot";
            return true;
        }
        return null;
    }

    private void FindCoveredApproach(EntityUid uid, CasteStrike strike, CMUCasteCoordinationComponent front,
        EntityCoordinates here, MapCoordinates target, TimeSpan now)
    {
        var guns = new List<MapCoordinates>(4);
        foreach (var rifle in _lookup.GetEntitiesInRange<MarineComponent>(_xform.GetMapCoordinates(uid), 10))
        {
            var id = rifle.Owner;
            if (!_mob.IsAlive(id) || HasComp<StunnedComponent>(id) || !CanHunt(uid, id) ||
                !_interaction.InRangeUnobstructed(uid, id, 10) && !_interaction.InRangeUnobstructed(strike.Wing, id, 10))
                continue;
            guns.Add(_xform.GetMapCoordinates(id));
            if (guns.Count == 4) break;
        }
        foreach (var (_, at, seen) in front.RecentRifles)
        {
            if (guns.Count == 4) break;
            if (now - seen < TimeSpan.FromSeconds(25) && at.MapId == target.MapId &&
                !guns.Exists(g => g.InRange(at, 1))) guns.Add(at);
        }
        if (guns.Count < 2) return;

        var gas = NearbyGas(here);
        float Exposure(EntityCoordinates tile)
        {
            var position = _xform.ToMapCoordinates(tile);
            var count = 0f;
            foreach (var gun in guns)
                if (gun.InRange(position, 10) && !HasBallisticCover(gun, position))
                    count += gas.Count > 0 && BoilerGas.Obscures(gas, _xform.ToCoordinates(here.EntityId, gun).Position,
                        tile.Position) ? 0.35f : 1f;
            return count;
        }

        var report = strike.Report.Position;
        var direct = Bearing(report - here.Position);
        var side = new Vector2(-direct.Y, direct.X);
        var straight = here.Offset(report - here.Position - direct * 3.6f);
        var directGuns = Exposure(straight);
        if (directGuns < 2) return;
        var (layer, mask) = _physics.GetHardCollision(uid);
        var parents = new Dictionary<PathPoly, PathPoly>();
        var floor = ReachableFloor(here, layer, mask, parents, report, target, 2.6f);
        PathPoly? choice = null;
        var best = float.PositiveInfinity;
        foreach (var (poly, cost) in floor)
        {
            var pos = poly.Coordinates;
            var gap = Vector2.Distance(report, pos.Position);
            if (gap < 2.6f || gap > 5 || cost > 16 ||
                Math.Abs(Vector2.Dot(pos.Position - here.Position, side)) < 1.25f ||
                HasBallisticCover(target, _xform.ToMapCoordinates(pos))) continue;
            var risk = Exposure(pos);
            var score = cost + 3 * risk + 4 * Math.Max(0, gap - 4);
            if (risk >= directGuns || score >= best) continue;
            // A safer endpoint is useless if reaching it means crossing
            // a longer stretch of concentrated fire than the direct route.
            var exposed = 0f;
            var cell = poly;
            while (parents.TryGetValue(cell, out var prev))
            {
                var meters = Vector2.Distance(cell.Box.Center, prev.Box.Center);
                if (Exposure(cell.Coordinates) >= 3) exposed += meters;
                cell = prev;
            }
            if (exposed > Math.Max(1, Vector2.Distance(here.Position, straight.Position))) continue;
            score += 2 * exposed;
            if (score >= best) continue;
            best = score;
            choice = poly;
        }
        if (choice == null) return;
        var steps = new Stack<EntityCoordinates>();
        while (parents.TryGetValue(choice, out var parent))
        {
            steps.Push(choice.Coordinates);
            choice = parent;
        }
        if (steps.Count == 0 || steps.Count > 10) return;
        foreach (var step in steps) strike.Approach.Enqueue(step);
        strike.FlankTarget = strike.Report;
        strike.AngleUntil = now + TimeSpan.FromSeconds(2.5);
    }
}

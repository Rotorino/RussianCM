using System.Linq;
using System.Numerics;
using Content.Shared._RMC14.Attachable.Components;
using Content.Shared.CMU14.Expeditions;
using Content.Shared.Movement.Components;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Expeditions;

public sealed partial class CMUExpeditionAgentSystem
{
    private bool UpdateExposedMovement(EntityUid uid, CMUExpeditionAgentComponent agent, TimeSpan now)
    {
        var start = Transform(uid).Coordinates;
        if (agent.ExposedStepUntil != TimeSpan.Zero)
        {
            if (now >= agent.ExposedStepUntil || agent.SpacingDestination is not { } active ||
                agent.RushTarget != null || agent.Target is not { } target || agent.HoldPosition || agent.Entrench ||
                !_guns.TryGetGun(uid, out var activeGun) || activeGun.Owner != agent.LastFiredWeapon || WeaponAmmo(activeGun) <= 0 ||
                !Visible(uid, target, WeaponFireRange(uid, agent)) || !TrafficPassageClear(uid, start, active) ||
                !KnownDangerPassage(uid, agent, start, active) || _transform.InRange(start, active, 0.3f))
            {
                StopSpacing(uid, agent);
                agent.ExposureMovementDecision = "settling-to-fire";
                return false;
            }
            // The existing spacing controller preserves the destination while ordinary
            // gun control keeps shooting. A new aim every tick would throw away each volley.
            KeepCombatSpacing(uid, agent, now);
            return true;
        }
        if (now < agent.NextExposedStep || agent.SpacingDestination != null || now < agent.SpacingUntil ||
            agent.Target is not { } enemy || agent.RushTarget != null || agent.ContactFromRadio ||
            agent.State is not (CMUExpeditionAgentState.Guard or CMUExpeditionAgentState.Watch or
                CMUExpeditionAgentState.Aim or CMUExpeditionAgentState.Engage or CMUExpeditionAgentState.HoldAngle or CMUExpeditionAgentState.Recover) ||
            agent.Action != null || agent.Treatment != null || agent.PendingWeapon != null || agent.AimedWeapon != null ||
            agent.FlareItem != null || agent.WorkItem != null || agent.PreparingWork || agent.ScavengeTarget != null ||
            agent.HoldPosition || agent.Entrench || agent.CoveringShooter != null || agent.LastDamage >= agent.RetreatDamage ||
            agent.AssaultBoundDestination != null || agent.CornerHolding || agent.ContactDestination != null ||
            !Visible(uid, enemy, WeaponFireRange(uid, agent)) ||
            !_guns.TryGetGun(uid, out var gun) || WeaponAmmo(gun) <= 0 || agent.LastFiredWeapon != gun.Owner ||
            TryComp<CMUExpeditionWeaponRoleComponent>(gun, out var role) && role.Rocket ||
            !TryAimPoint(uid, agent, gun, out var aim) || !SafeShot(uid, agent, gun, aim))
            return false;

        // Repeated steps must leave the planner a turn between bursts, especially
        // when two opponents are visible together during the opening exchange.
        if (agent.PlanningEnabled && now >= agent.NextPlan && now >= agent.NextGrenade &&
            (agent.VisibleThreats.Count >= 2 || NeedsWithdrawalScreen(agent, agent.LastDamage, now)) &&
            agent.State is CMUExpeditionAgentState.HoldAngle or CMUExpeditionAgentState.Recover)
            return false;

        var underFire = now < agent.IncomingFireUntil || now < agent.SuppressedUntil || now - agent.LastHit < TimeSpan.FromSeconds(2);
        var braced = agent.ActiveBipod is { } bipod &&
            TryComp<AttachableToggleableComponent>(bipod, out var toggle) && toggle.Active;
        if (!CMUCombatMovementPolicy.ShouldStrafe(underFire, agent.CoverAnchor != null || ShelteredFromKnownThreats(uid, agent, start),
                HasCoverCommitment(uid, agent, now), braced, (now - agent.FirstContact).TotalSeconds, (now - agent.LastShotAt).TotalSeconds))
            return false;
        // Reserve actual destinations and firing lanes. Independent shooters can move
        // simultaneously, including when another squadmate is already stepping.
        agent.NextExposedStep = now + TimeSpan.FromSeconds(0.5);
        var speed = TryComp<MovementSpeedModifierComponent>(uid, out var movement) ? movement.CurrentSprintSpeed : 2f;
        if (speed < 0.9f)
            return false;
        var toEnemy = _transform.ToCoordinates(start.EntityId, _transform.GetMapCoordinates(enemy)).Position - start.Position;
        var distance = toEnemy.Length();
        if (distance < 0.1f)
            return false;
        var forward = toEnemy / distance;
        var melee = IsMeleeThreat(enemy);
        var preferred = PreferredGunRange(uid, agent, gun);
        if (melee)
            preferred = Math.Max(preferred, agent.MeleeStandoffRange);
        var closing = !melee && distance > preferred + 1;
        var side = new Vector2(-forward.Y, forward.X) * (uid.Id % 2 == 0 ? 1 : -1);
        var exposure = ExposureScore(uid, agent, start);
        var crowding = FriendlyCrowding(uid, start);
        var origin = _transform.ToMapCoordinates(start).Position;
        // A covering shooter's readiness includes a full shot check. Evaluate it once
        // per buddy for this decision, not once for every possible step.
        var lanes = SquadLanes(uid, agent).ToArray();
        // All candidate cones are evaluated synchronously, after Observe has finished
        // with its scratch set. Native shot execution always takes a fresh snapshot.
        var nearby = _observationShotNeighbors;
        nearby.Clear();
        CollectShotNeighbors(uid, agent, nearby);
        var options = new List<CMUCombatStepOption>(14);
        var stride = Math.Clamp(speed * 0.75f, 1.05f, 1.6f);
        foreach (var length in new[] { stride, Math.Max(0.95f, stride * 0.7f) })
        foreach (var direction in new[] { side, -side, Vector2.Normalize(side - forward * 0.65f),
                     Vector2.Normalize(-side - forward * 0.65f), Vector2.Normalize(side + forward),
                     Vector2.Normalize(-side + forward), closing ? forward : -forward })
        {
            var offset = direction * length;
            var candidate = start.Offset(offset);
            var middle = start.Offset(offset * 0.5f);
            var safe = agent.Home is { } home && _transform.InRange(home, candidate, agent.LeashRange) &&
                !(agent.LastExposedStepOrigin is { } previous && Exists(previous.EntityId) && now < agent.AvoidExposedStepOriginUntil &&
                    _transform.InRange(previous, candidate, 0.65f)) &&
                !(agent.FailedPosition is { } failed && now < agent.AvoidPositionUntil && _transform.InRange(failed, candidate, 0.8f)) &&
                !Reserved(uid, candidate) && TraversablePassage(uid, start, candidate, allowVault: false) &&
                TrafficPassageClear(uid, start, candidate) && KnownDangerPassage(uid, agent, start, candidate) &&
                MeleeClearance(agent, candidate) >= Math.Min(agent.MeleeStandoffRange, MeleeClearance(agent, start)) &&
                ExposureScore(uid, agent, middle) <= exposure + 0.25f &&
                !CrossesSquadLane(origin, _transform.ToMapCoordinates(candidate).Position, lanes) &&
                SafeShot(uid, agent, gun, aim, middle, nearby) && SafeShot(uid, agent, gun, aim, candidate, nearby);
            options.Add(new CMUCombatStepOption(offset, (toEnemy - offset).Length(),
                safe ? ExposureScore(uid, agent, candidate) : exposure,
                safe ? FriendlyCrowding(uid, candidate) : crowding, safe));
        }
        var selected = CMUCombatMovementPolicy.SelectStep(options, forward, distance, preferred,
            Math.Min(distance, Math.Min(agent.MinimumFireRange, preferred)), WeaponFireRange(uid, agent), exposure, crowding);
        if (selected < 0)
        {
            agent.ExposureMovementDecision = "no-safe-firing-step";
            return false;
        }
        var destination = start.Offset(options[selected].Offset);
        var state = agent.State;
        var fireAt = agent.FireAt;
        var resumeVolley = agent.ResumeVolley;
        BeginCombatSpacing(uid, agent, now);
        // Preserve both unfinished volleys and their pauses; changing position alone does
        // not grant a fresh shot budget or skip a previously scheduled recovery.
        agent.State = state;
        agent.FireAt = fireAt;
        agent.ResumeVolley = resumeVolley;
        var duration = Math.Clamp(options[selected].Offset.Length() / speed + 0.35f, 0.75f, 1.6f);
        agent.SpacingDestination = destination;
        agent.SpacingUntil = agent.SpacingMoveUntil = agent.ExposedStepUntil = now + TimeSpan.FromSeconds(duration);
        // The deadline above is a stall timeout. Base the next step on expected travel
        // time so an early arrival doesn't force the shooter to stand in the open.
        agent.NextExposedStep = now + TimeSpan.FromSeconds(options[selected].Offset.Length() / speed +
            CMUCombatMovementPolicy.SettleSeconds(underFire, closing) + uid.Id % 4 * 0.05);
        agent.LastExposedStepOrigin = start;
        agent.AvoidExposedStepOriginUntil = now + TimeSpan.FromSeconds(8);
        agent.ExposedSteps++;
        agent.SpacingDecision = agent.ExposureMovementDecision = closing ? "closing-while-firing" : "exposed-firing-step";
        agent.FightingPosition = null;
        Move(uid, destination, precise: true, validated: true);
        return true;
    }

    private bool CrossesCoveringFire(EntityUid uid, CMUExpeditionAgentComponent agent,
        EntityCoordinates start, EntityCoordinates destination) =>
        CrossesSquadLane(_transform.ToMapCoordinates(start).Position, _transform.ToMapCoordinates(destination).Position,
            SquadLanes(uid, agent));

    private IEnumerable<(Vector2 Origin, Vector2 End, bool Moving)> SquadLanes(EntityUid uid, CMUExpeditionAgentComponent agent)
    {
        foreach (var (other, buddy, transform) in ReservationAgents(uid))
        {
            if (buddy.Deleted || transform.Deleted || !LocalSquadMember(uid, agent, other, buddy))
                continue;
            var origin = _transform.GetWorldPosition(other);
            if (buddy.SpacingDestination is { } step && buddy.SpacingUntil > _timing.CurTime
                && Exists(step.EntityId))
                yield return (origin, _transform.ToMapCoordinates(step).Position, true);
            else if (CoveringFireReady(other, buddy, out var target))
                yield return (origin, _transform.GetWorldPosition(target), false);
        }
    }

    private static bool CrossesSquadLane(Vector2 from, Vector2 to, IEnumerable<(Vector2 Origin, Vector2 End, bool Moving)> lanes)
    {
        foreach (var (origin, end, moving) in lanes)
        {
            if (CorridorsConflict(from, to, origin, end) &&
                (moving || SegmentDistance(to, origin, end) < SegmentDistance(from, origin, end) + 0.4f))
                return true;
        }
        return false;
    }
}

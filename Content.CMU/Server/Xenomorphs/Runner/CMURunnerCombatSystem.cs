using System.Numerics;
using Content.Server.CMU14.Xenomorphs.Lurker;
using Content.Server.CMU14.Xenomorphs.Swarm;
using Content.Server.Ghost.Roles.Components;
using Content.Server.NPC.Components;
using Content.Server.NPC.Pathfinding;
using Content.Server.NPC.Systems;
using Content.Server._RMC14.Weapons.Melee;
using Content.Shared._RMC14.Input;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Xenonids.AcidSlash;
using Content.Shared._RMC14.Xenonids.JoinXeno;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Projectile.Bone;
using Content.Shared._RMC14.Xenonids.Projectile.Spit;
using Content.Shared._RMC14.Xenonids.Projectile.Spit.Ball;
using Content.Shared.Actions;
using Content.Shared.Actions.Components;
using Content.Shared.CombatMode;
using Content.Shared.Damage.Systems;
using Content.Shared.Examine;
using Content.Shared.GameTicking;
using Content.Shared.Interaction;
using Content.Shared.Mobs;
using Content.Shared.Mobs.Systems;
using Content.Shared.Physics;
using Content.Shared.Movement.Events;
using Content.Shared.Movement.Systems;
using Content.Shared.Weapons.Melee;
using Robust.Shared.Map;
using Robust.Shared.Random;
using Robust.Shared.Physics.Systems;
using Robust.Shared.Player;
using Robust.Shared.Timing;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem : EntitySystem
{
    [Dependency] private IGameTiming _time = default!;
    [Dependency] private SharedTransformSystem _xform = default!;
    [Dependency] private SharedInteractionSystem _interaction = default!;
    [Dependency] private ExamineSystemShared _examine = default!;
    [Dependency] private EntityLookupSystem _lookup = default!;
    [Dependency] private MovementSpeedModifierSystem _speed = default!;
    [Dependency] private NPCSteeringSystem _steering = default!;
    [Dependency] private PathfindingSystem _path = default!;
    [Dependency] private IRobustRandom _random = default!;
    [Dependency] private SharedPhysicsSystem _physics = default!;
    [Dependency] private MobThresholdSystem _thresholds = default!;
    [Dependency] private MobStateSystem _mob = default!;
    [Dependency] private DamageableSystem _damage = default!;
    [Dependency] private SharedActionsSystem _actions = default!;
    [Dependency] private SharedMeleeWeaponSystem _melee = default!;
    [Dependency] private RMCMeleeWeaponSystem _range = default!;
    [Dependency] private SharedCombatModeSystem _combat = default!;

    public override void Initialize()
    {
        SubscribeLocalEvent<CMURunnerCombatComponent, RefreshMovementSpeedModifiersEvent>(OnSpeed);
        SubscribeLocalEvent<RoundRestartCleanupEvent>(_ => ClearTraces());
        SubscribeLocalEvent<CMURunnerCombatComponent, ComponentInit>(OnNpcInit);
        SubscribeLocalEvent<CMUCasteCombatComponent, MapInitEvent>(OnCasteMapInit);
        SubscribeLocalEvent<CMURunnerCombatComponent, DamageChangedEvent>(OnInjured);
        SubscribeLocalEvent<MarineComponent, DamageChangedEvent>(OnMarineHurt);
        SubscribeLocalEvent<CMURunnerCombatComponent, PlayerAttachedEvent>(OnPossessed);
        SubscribeLocalEvent<CMUCasteCoordinationComponent, XenoAcidBallDoAfterEvent>(OnBallReleased,
            after: [typeof(XenoSpitSystem)]);
    }

    private void OnSpeed(Entity<CMURunnerCombatComponent> ent, ref RefreshMovementSpeedModifiersEvent args)
    {
        if (ent.Comp.Decision == RunnerDecision.AdjustingCover)
            args.ModifySpeed(0.28f, 0.28f);
    }

    // Strip the playable parent's join hooks before component startup can
    // register a role or offer this NPC to the hive's larva queue.
    private void OnNpcInit(Entity<CMURunnerCombatComponent> ent, ref ComponentInit args)
    {
        RemComp<GhostRoleComponent>(ent);
        RemComp<GhostTakeoverAvailableComponent>(ent);
        RemComp<LarvaQueueableComponent>(ent);
        RemComp<RMCActiveInputMoverComponent>(ent);
    }

    private void OnCasteMapInit(Entity<CMUCasteCombatComponent> ent, ref MapInitEvent args)
    {
        if (TryComp<CMURunnerCombatComponent>(ent, out var brain) &&
            _thresholds.TryGetThresholdForState(ent, MobState.Critical, out var critical))
            brain.ShortPassDamage = critical.Value.Float() * (ent.Comp.PressMelee ? 0.45f : 0.30f);
    }

    private void OnPossessed(Entity<CMURunnerCombatComponent> ent, ref PlayerAttachedEvent args)
    {
        if (TryComp<CMUCasteCoordinationComponent>(ent.Owner, out var a))
        {
            if (a.Guarding is {} duty) ReleaseEscort(duty);
            if (a.Escort is {} escort) ReleaseEscort(escort);
        }
        Stop(ent.Owner, ent.Comp);
    }

    private void OnInjured(Entity<CMURunnerCombatComponent> ent, ref DamageChangedEvent args)
    {
        if (!args.DamageIncreased || args.Origin is not {} attacker || !HasComp<MarineComponent>(attacker))
            return;
        if (ent.Comp.Target == null && CanHunt(ent, attacker))
        {
            ent.Comp.Target = attacker;
            ent.Comp.LastSeen = _xform.GetMoverCoordinates(attacker);
            ent.Comp.SeenAt = _time.CurTime;
            ent.Comp.NextThink = _time.CurTime;
        }
        else if (ent.Comp.Target is {} target && attacker != target)
        {
            ent.Comp.SupportingMarine = attacker;
            ent.Comp.SupportPosition = _xform.GetMapCoordinates(attacker);
            ent.Comp.SupportSeenUntil = _time.CurTime + TimeSpan.FromSeconds(2.5);
        }
        var amount = args.DamageDelta?.GetTotal().Float() ?? 0;
        ent.Comp.TraceIncoming += amount;
        RecordDamage(ent.Comp.IncomingHits, _time.CurTime, amount);
        if (!ent.Comp.IncomingByMarine.TryGetValue(attacker, out var source))
            ent.Comp.IncomingByMarine[attacker] = source = new();
        RecordDamage(source, _time.CurTime, amount);
        ent.Comp.TookHit = true;
        if (TryComp<CMUCasteCoordinationComponent>(ent.Owner, out var member))
        {
            member.LastRifleHit = _time.CurTime;
            if (amount > 0)
            {
                RememberRifle(ent.Owner, member, attacker, _time.CurTime);
                WarnNest(ent.Owner, member, attacker, _time.CurTime);
            }
            if (source.Count >= 2) CallPartner(ent.Owner, attacker, "UnderFire");
        }
        var recover = _time.CurTime + TimeSpan.FromSeconds(0.55);
        if (ent.Comp.NextCounter < recover)
            ent.Comp.NextCounter = recover;
        ent.Comp.CounterWindowUntil = default;
    }

    public event Action<EntityUid, EntityUid, float>? MarineDamaged;
    private void OnMarineHurt(Entity<MarineComponent> marine, ref DamageChangedEvent args)
    {
        if (!args.DamageIncreased || args.Origin is not {} attacker || !TryComp<CMURunnerCombatComponent>(attacker, out var brain))
            return;
        brain.DamageEvents++;
        if (TryComp<CMUCasteCoordinationComponent>(attacker, out var raider) &&
            raider.Nest != null && !raider.Withdrawing && !raider.Builder)
            RecordContact(attacker, marine.Owner, raider);
        if (raider?.VolleyTarget == marine.Owner && !brain.Slashing && _time.CurTime <= raider.VolleyUntil)
            raider.VolleyHit = true;
        var amount = args.DamageDelta?.GetTotal().Float() ?? 0;
        brain.TraceOutgoing += amount;
        MarineDamaged?.Invoke(attacker, marine.Owner, amount);
        if (!brain.OutgoingHits.TryGetValue(marine.Owner, out var hits))
            brain.OutgoingHits[marine.Owner] = hits = new();
        RecordDamage(hits, _time.CurTime, amount);
        if (brain.Slashing && brain.Target == marine.Owner)
        {
            brain.LastClaw = (marine.Owner, _time.CurTime, args.DamageDelta?.GetTotal().Float() ?? 0);
            if (brain.PassHits == 0)
            {
                var offset = _xform.GetWorldPosition(attacker) - _xform.GetWorldPosition(marine.Owner);
                brain.PreviousAttackBearing = brain.LastAttackBearing;
                brain.LastAttackBearing = brain.PassBearing != Vector2.Zero ? brain.PassBearing : Bearing(offset);
            }
            brain.LandedSlashes++;
            brain.PassHits++;
            if (HasComp<CMUCasteCoordinationComponent>(attacker))
                CallPartner(attacker, marine.Owner, "Claw");
        }
    }

    public override void Update(float frameTime)
    {
        var now = _time.CurTime;
        // Read everyone's intentions before any fighter splits off, spends
        // its opener or changes focus. Processing order must not split a push.
        var fronts = EntityQueryEnumerator<CMURunnerCombatComponent, CMUCasteCoordinationComponent>();
        while (fronts.MoveNext(out var fighter, out var plan, out var front))
            if ((plan.Target != null || front.BreachTarget != null) && !HasComp<ActorComponent>(fighter))
                AssessBreach(fighter, plan, front, now);

        var query = EntityQueryEnumerator<CMURunnerCombatComponent>();
        while (query.MoveNext(out var uid, out var brain))
        {
            if (HasComp<ActorComponent>(uid))
                continue;
            var alive = _mob.IsAlive(uid);
            if (brain.TraceAlive != alive || alive && now >= brain.NextTrace)
                TraceDecision(uid, brain, now, alive);
            if (!alive)
            {
                if (TryComp<CMUCasteCoordinationComponent>(uid, out var fallen))
                {
                    fallen.ReadyAtNest = false;
                    if (fallen.Guarding is {} duty) ReleaseEscort(duty);
                    if (fallen.Escort is {} escort) ReleaseEscort(escort);
                    EndStrike(fallen);
                }
                if (brain.Target != null || brain.SearchOrigin != null)
                {
                    // Keep a location through incapacitation, never a live target
                    // or a pending ability. Stop clears both along with steering.
                    if (TryComp<CMUCasteCoordinationComponent>(uid, out var down))
                        down.RecoverySearch = brain.LastSeen ?? brain.SearchOrigin;
                    Stop(uid, brain);
                }
                continue;
            }
            if (brain.SupportingMarine != null || brain.BrokePair)
            {
                while (brain.RecentMovement.TryPeek(out var sample) && now - sample.Time > TimeSpan.FromSeconds(0.35))
                    brain.RecentMovement.Dequeue();
                brain.RecentMovement.Enqueue((now, _xform.GetMapCoordinates(uid)));
            }
            else
                brain.RecentMovement.Clear();
            // Resolve arrivals at the physics tick rate. A sprinting Runner can cross a tile between decisions.
            if (brain.Decision == RunnerDecision.AdjustingCover)
                AdvanceAdjustment(uid, brain, now);
            else if (brain.EscapePoint != null)
                AdvanceManeuver(uid, brain, now);
            if (TryComp<CMUCasteCoordinationComponent>(uid, out var ally))
            {
                if (TryComp<Xenomorphs.Packs.CMUAdminXenoComponent>(uid, out var admin) && admin.Pack.Zone is {} zone)
                    ChooseZoneRecovery(uid, brain, ally, admin, zone, now);
                if (ClearPassage(uid, brain, ally, now)) continue;
                if (admin?.Pack.Order != Content.Shared.CMU14.Expeditions.CMUXenoOrder.FallBack &&
                    EngageVehicle(uid, brain, ally, now)) continue;
                if (ally.ScatterStep == null && (ally.Burst is not {} burst || now - burst.Time > TimeSpan.FromSeconds(.7)) &&
                    TryComp<Xenomorphs.Packs.CMUXenoMarchComponent>(uid, out var march) &&
                    MarchToSector(uid, brain, ally, march, now))
                    continue;
                if (ally.RecoverySearch is {} report)
                {
                    ally.RecoverySearch = null;
                    if (brain.Target == null && brain.SearchOrigin == null && report.IsValid(EntityManager) &&
                        _xform.ToMapCoordinates(report).MapId == _xform.GetMapCoordinates(uid).MapId)
                    {
                        brain.SearchOrigin = report;
                        brain.PlanReason = "Recovered. Check the last known contact";
                        brain.NextThink = now;
                    }
                }
                if (ally.OfferVolley) OfferAssault(uid, ally, now);
                CoverBrokenAssault(uid, brain, ally, now);
                SwipeInPassing(uid, brain, ally, now);
                if (BreakFiringLane(uid, brain, ally, now) ||
                    RunWeedTactics(uid, brain, ally, now) ||
                    ally.Strike is { Assault: {} push } strike && ExploitVolley(uid, brain, ally, strike, push, now) ||
                    CoordinateFront(uid, brain, ally, now) ||
                    AdvanceStrike(uid, brain, ally, now))
                    continue;
                if (ally.Opening is {} call && now > call.Issued && RespondToOpening(uid, brain, ally, call, now))
                    continue;
                ReviewCoverWait(uid, brain, ally, now);
            }
            if (now < brain.NextThink)
                continue;
            brain.NextThink = now + TimeSpan.FromSeconds(ally == null ? 0.15 : 0.1);
            Think(uid, brain, now);
        }
    }

    private void Stop(EntityUid uid, CMURunnerCombatComponent brain)
    {
        if (TryComp<CMUCasteCoordinationComponent>(uid, out var coordination))
        {
            CancelPincer(coordination);
            coordination.Finish = null;
            coordination.Opening = null;
            coordination.FocusUntil = default;
            coordination.FiringLanes.Clear();
            coordination.WaitingSince = null;
        }
        StopAmbush(uid, brain);
        brain.NextAmbush = default;
        if (brain.RestingInCover)
            LeaveRest(uid, brain);
        if (brain.StartedFrenzy)
            _pheromones.DeactivatePheromones(uid);
        brain.StartedFrenzy = false;
        brain.NextFrenzy = default;
        brain.TackleTarget = null;
        brain.DownedMarine = null;
        brain.HoldCornerUntil = default;
        _steering.Unregister(uid);
        _combat.SetInCombatMode(uid, false);
        brain.RegroupUntil = brain.NextPositionReview = default;
        brain.ClosePassUntil = default;
        brain.LastSidestep = Vector2.Zero;
        brain.NextShelterCheck = default;
        brain.RecentMovement.Clear();
        brain.CombatPosition = null;
        brain.FightingCorner = null;
        brain.CornerReview = brain.CornerDeadline = default;
        brain.UnderPressure = brain.BrokePair = false;
        brain.Disengaging = false;
        brain.LastExposed = null;
        brain.Refuge = null;
        brain.TunnelExit = null;
        brain.PlanReason = "";
        brain.Exchange = ExchangeDecision.Assessing;
        brain.IncomingDps = brain.SurvivalSeconds = brain.FinishSeconds = 0;
        brain.OutgoingHits.Clear();
        brain.LastClaw = null;
        brain.IncomingHits.Clear();
        brain.IncomingByMarine.Clear();
        brain.Target = null;
        brain.SupportingMarine = null;
        brain.ScreenedExit = null;
        if (TryComp<CMUCasteCombatComponent>(uid, out var kit))
        {
            if (kit.StartedResinWalker)
                UpdateResinWalker(uid, brain, kit, false, _time.CurTime);
            kit.ReloadCover = kit.PeekPoint = null;
            kit.MineTarget = null;
            kit.SnarePoint = null;
            kit.FiringUntil = default;
        }
        brain.LastSeen = null;
        ClearManeuver(brain);
        brain.PreviousRetreat = null;
        brain.RejectedFlanks.Clear();
        brain.PursuitUntil = default;
        brain.ClosingTravel = 0;
        brain.CounterWindowUntil = brain.NextCounter = default;
        brain.VacatedCover = null;
        brain.HoldAfterFailedPassUntil = default;
        brain.NextDirectApproach = brain.RetreatUntil = default;
        brain.SearchOrigin = brain.SearchGoal = null;
        brain.Searched.Clear();
        brain.LastAttackBearing = brain.PreviousAttackBearing = brain.PassBearing = Vector2.Zero;
        brain.NeedsNewApproach = false;
        var adjusting = brain.Decision == RunnerDecision.AdjustingCover;
        brain.Decision = RunnerDecision.Searching;
        if (adjusting)
            _speed.RefreshMovementSpeedModifiers(uid);
        brain.TookHit = false;
        brain.PassHits = 0;
    }

    private void Think(EntityUid uid, CMURunnerCombatComponent brain, TimeSpan now)
    {
        if (brain.RestingInCover && brain.Target == null)
            LeaveRest(uid, brain);
        if (brain.Ambush is {} pending && now >= pending.Deadline)
            StopAmbush(uid, brain);
        if (brain.TunnelExit != null && ContinueTunnel(uid, brain, now))
            return;
        var here = _xform.GetMapCoordinates(uid);
        // A Vampire can still headbite a critical marine. In a pair the
        // upright partner takes priority, with the same cover and damage
        // history as a normal handoff. Keep solo headbites available.
        if (brain.Target is {} old && (TerminatingOrDeleted(old) || !CanHunt(uid, old) ||
            !_mob.IsAlive(old) && brain.SupportingMarine is {} survivor && brain.SupportSeenUntil >= now &&
            !TerminatingOrDeleted(survivor) && _mob.IsAlive(survivor)))
        {
            // The partner may have been behind a wall long enough that its
            // sighting expired. Keep the ambush site, never a hidden target.
            var ambush = brain.Ambush;
            var watch = ambush is { Phase: AmbushPhase.Intercept, Second: false } &&
                        !TerminatingOrDeleted(old) && !_mob.IsAlive(old);
            StopAmbush(uid, brain);
            if (brain.SupportingMarine is {} pursuer && !TerminatingOrDeleted(pursuer) && _mob.IsAlive(pursuer) &&
                brain.SupportSeenUntil >= now)
            {
                // The other marine is still a threat when the first one goes down, including during an escape.
                brain.BrokePair = true;
                brain.DownedMarine = !TerminatingOrDeleted(old) && !_mob.IsAlive(old) ? old : null;
                // Hold a solid corner briefly if the survivor loses sight of us.
                brain.HoldCornerUntil = now + TimeSpan.FromSeconds(2.4);
                // A shot from the downed marine no longer predicts the next exchange.
                // Keep the partner's measured cadence, including shots in the same tick.
                brain.IncomingHits.Clear();
                if (brain.IncomingByMarine.TryGetValue(pursuer, out var incoming))
                    brain.IncomingHits.AddRange(incoming);
                brain.IncomingByMarine.Remove(old);
                brain.OutgoingHits.Remove(old);
                brain.PassHits = 0;
                brain.FightingCorner = null;
                brain.CornerReview = default;
                brain.Exchange = ExchangeDecision.Assessing;
                brain.ClosePassUntil = default;
                brain.CombatPosition = null;
                brain.NextPositionReview = default;
                brain.Target = pursuer;
                brain.SupportingMarine = null;
                brain.LastSeen = _xform.ToCoordinates(_xform.GetMoverCoordinates(uid).EntityId, brain.SupportPosition);
                brain.SeenAt = now;
                brain.CounterWindowUntil = default;
                brain.ClosingTravel = 0;
                if (brain.EscapePoint == null)
                    StartAttackManeuver(uid, brain, RunnerDecision.Closing);
            }
            else
                Stop(uid, brain);
            if (watch && ambush != null)
            {
                ambush.Second = true;
                ambush.Pass = null;
                ambush.FreeFight = false;
                ambush.Tactic = RunnerTactic.Duel;
                ambush.Approach = ambush.ReturnPoint = null;
                ambush.FightPoint = null;
                ambush.Pulled = ambush.Pinned = null;
                ambush.Deadline = now + TimeSpan.FromSeconds(5);
                ambush.Phase = AmbushPhase.WatchEntrance;
                brain.Ambush = ambush;
                brain.Decision = RunnerDecision.AmbushingCorner;
                brain.PlanReason = "Watch for the remaining marine";
            }
        }
        if (brain.Target == null)
        {
            var nearest = 10f;
            foreach (var marine in _lookup.GetEntitiesInRange<MarineComponent>(here, nearest))
            {
                var distance = Vector2.Distance(here.Position, _xform.GetWorldPosition(marine.Owner));
                if (!CanHunt(uid, marine.Owner) || distance >= nearest ||
                    !_interaction.InRangeUnobstructed(uid, marine.Owner, nearest) &&
                    !_examine.InRangeUnOccluded(here, _xform.GetMapCoordinates(marine.Owner), nearest, null))
                    continue;
                nearest = distance;
                brain.Target = marine.Owner;
            }
        }
        if (brain.Target is not {} target)
        {
            // The final target can disappear during the toggle's use delay.
            // Stop tries immediately. Retry on idle decisions until it clears.
            if (TryComp<CMUCasteCombatComponent>(uid, out var idleKit) && idleKit.StartedResinWalker)
                UpdateResinWalker(uid, brain, idleKit, false, now);
            if (brain.SearchOrigin is {} origin)
                Investigate(uid, brain, origin, now);
            return;
        }

        ObserveSupport(uid, brain, target, now);
        if (brain.SupportingMarine != null)
        {
            brain.BrokePair = false;
            brain.DownedMarine = null;
            brain.Disengaging = false;
            brain.LastExposed = null;
            brain.Refuge = null;
        }
        if (brain.TackleTarget != target || now >= brain.TackleUntil ||
            !_interaction.InRangeUnobstructed(uid, target, brain.BrokePair ? 6f : 3.5f))
            brain.TackleTarget = null;
        var split = ShareContact(uid, brain, target, here, now, out var keep);
        if ((!TryComp<CMUCasteCoordinationComponent>(uid, out var team) || team.BreachTarget != target) &&
            brain.TackleTarget == null && brain.SupportingMarine is {} second &&
            (split || !keep && PreferContact(uid, target, second, here)))
        {
            var oldSighting = _interaction.InRangeUnobstructed(uid, target, 12)
                ? _xform.GetMoverCoordinates(target) : brain.LastSeen;
            brain.Target = second;
            brain.ClosePassUntil = default;
            brain.SupportingMarine = oldSighting == null ? null : target;
            if (oldSighting is {} position) brain.SupportPosition = _xform.ToMapCoordinates(position);
            brain.LastSeen = null;
            brain.ClosingTravel = 0;
            brain.CounterWindowUntil = default;
            brain.NextDirectApproach = now;
            brain.CombatPosition = null;
            brain.NextPositionReview = default;
            brain.PassHits = 0;
            brain.PassBearing = Vector2.Zero;
            target = second;
        }
        var there = _xform.GetMapCoordinates(target);
        var offset = here.Position - there.Position;
        var visible = _interaction.InRangeUnobstructed(uid, target, 12f);
        // A Solaris pane blocks movement and bullets even when the moving marine can be seen through it.
        var observed = visible || _examine.InRangeUnOccluded(here, there, 12f, null);
        var marineVelocity = Vector2.Zero;
        if (observed)
        {
            brain.SearchOrigin = brain.SearchGoal = null;
            brain.Searched.Clear();
            var elapsed = (now - brain.SeenAt).TotalSeconds;
            if (brain.LastSeen is {} previous && elapsed is > 0 and <= 0.4 &&
                offset.LengthSquared() < (brain.BrokePair ? 81f : 42.25f))
            {
                var motion = there.Position - _xform.ToMapCoordinates(previous).Position;
                marineVelocity = motion / (float) elapsed;
                var advance = Vector2.Dot(motion, Bearing(offset));
                // A close diagonal pass can cross the Runner between ordinary decisions,
                // before the marine has accumulated enough closing distance to force a retreat.
                var heading = Bearing(motion);
                var along = Vector2.Dot(offset, heading);
                var closeApproach = marineVelocity.LengthSquared() > 2.25f && offset.LengthSquared() < 12.25f && along > 0.1f;
                brain.ClosingTravel = advance > 1.2f * elapsed ? brain.ClosingTravel + advance : 0;
                var pursuing = brain.ClosingTravel >= 0.65f;
                if (pursuing)
                {
                    brain.PursuitUntil = now + TimeSpan.FromSeconds(1.2);
                    brain.ClosingTravel = 0;
                }
                else if (advance < -1.2f * elapsed)
                    brain.PursuitUntil = now;
                if ((pursuing || closeApproach) && now >= brain.NextCounter &&
                    brain.Decision is not (RunnerDecision.Countering or RunnerDecision.LettingMarinePass or RunnerDecision.TakingOpening))
                {
                    brain.ChaseHeading = heading;
                    brain.CounterWindowUntil = now + TimeSpan.FromSeconds(1.2);
                }
            }
            else
                brain.ClosingTravel = 0;
            brain.LastSeen = _xform.GetMoverCoordinates(target);
            brain.LastSeenFacing = _xform.GetWorldRotation(target).ToWorldVec();
            brain.SeenAt = now;
        }
        if (brain.RestingInCover && (observed || brain.TookHit || !brain.Disengaging ||
            !_weeds.IsOnWeeds(uid) || brain.SupportingMarine != null))
            LeaveRest(uid, brain);
        if (visible && PressBreach(uid, brain, target, offset, marineVelocity, now))
            return;
        if (visible && CoordinateEntry(uid, brain, target, offset, now))
            return;
        if (visible && BreakCrossfire(uid, brain, target, offset.Length(), now))
            return;
        if (PlanContact(uid, brain, target, offset, marineVelocity, visible, observed, now))
            return;
        var finishing = brain.Exchange == ExchangeDecision.Finish;
        var escaping = brain.Decision is RunnerDecision.EvadingHit or RunnerDecision.EvadingTurn or
            RunnerDecision.EndingBurst or RunnerDecision.SeekingCover;
        if (TryComp<CMUCasteCombatComponent>(uid, out var kit) &&
            HandleCasteContact(uid, brain, kit, target, offset, marineVelocity, visible, now))
            return;
        if (TryComp<CMULurkerCombatComponent>(uid, out var hunter) &&
            HandleLurkerContact(uid, hunter, brain, target, offset, marineVelocity, visible, now))
            return;
        if (brain.Decision == RunnerDecision.RetreatPounce)
        {
            FinishRetreatPounce(uid, brain, target, offset, visible, now);
            return;
        }
        if (brain.Decision is RunnerDecision.ClosingForRetreatPounce or RunnerDecision.ClosingForFlankPounce)
        {
            if (now >= brain.CounterDeadline || brain.TookHit || !visible || IsWatching(target, offset) ||
                !TryOpeningPounce(uid, brain, target, offset, brain.Decision == RunnerDecision.ClosingForRetreatPounce, now))
                BreakAfterOpening(uid, brain, target, now);
            return;
        }
        // A hit during an existing retreat delays the next attack. Consume it here so
        // an old hit cannot suppress a later opening for the entire trip to cover.
        if (escaping || brain.Decision == RunnerDecision.BreakingPursuit)
            brain.TookHit = false;
        if (HandleCornerCounter(uid, brain, target, offset, marineVelocity, visible, escaping, now))
            return;
        if ((escaping || brain.Decision is RunnerDecision.BreakingPursuit or RunnerDecision.TakingOpening) &&
            HandleRetreatOpening(uid, brain, target, offset, visible, now))
            return;
        if (!observed && brain.LastSeen is {} last && now - brain.SeenAt > TimeSpan.FromSeconds(2) &&
            (brain.FlankDestination == null || now - brain.SeenAt > TimeSpan.FromSeconds(5)) &&
            now >= brain.RetreatUntil && !HasComp<XenoLeapingComponent>(uid))
        {
            Stop(uid, brain);
            brain.SearchOrigin = last;
            Investigate(uid, brain, last, now);
            return;
        }
        if (visible && (escaping || brain.Decision == RunnerDecision.BreakingPursuit) &&
            brain.RetreatUntil != default && now >= brain.RetreatUntil && now >= brain.NextCounter &&
            TryDirectEngagement(uid, brain, target, offset, marineVelocity, now))
            return;
        if (now < brain.PursuitUntil && (escaping || brain.Decision is RunnerDecision.HoldingCover or
            RunnerDecision.AdjustingCover or RunnerDecision.WaitingForOpening or RunnerDecision.Recovering))
        {
            var adjusting = brain.Decision == RunnerDecision.AdjustingCover;
            brain.NeedsNewApproach = true;
            BeginManeuver(uid, brain, target, now);
            if (adjusting)
                _speed.RefreshMovementSpeedModifiers(uid);
            return;
        }
        if (brain.Decision == RunnerDecision.BreakingPursuit)
            return;
        if (escaping)
        {
            if (brain.DestinationHasCover && brain.EscapePoint is {} end &&
                CoverFromThreats(brain, _xform.GetMapCoordinates(target), _xform.ToMapCoordinates(end)) == 0)
                BeginManeuver(uid, brain, target, now);
            return;
        }
        if (brain.Decision == RunnerDecision.AdjustingCover)
            return;
        if (brain.Decision == RunnerDecision.HoldingCover && !brain.TookHit)
        {
            var threat = _xform.GetMapCoordinates(target);
            var protection = CoverFromThreats(brain, threat, here);
            if (protection == 0)
            {
                brain.Decision = RunnerDecision.SeekingCover;
                BeginManeuver(uid, brain, target, now);
                return;
            }
            if (now < brain.ReassessAt)
            {
                if (protection < 3 && now >= brain.NextAdjustment)
                    TryAdjustCover(uid, brain, threat, now);
                return;
            }
        }
        if (brain.Decision == RunnerDecision.Recovering && !brain.TookHit && now < brain.ReassessAt)
            return;
        if (!finishing && brain.Exchange != ExchangeDecision.Continue && (brain.TookHit || visible && brain.PassHits > 0))
        {
            var watchingPass = visible && IsWatching(target, offset);
            var hurt = _damage.GetTotalDamage(uid).Float() >= brain.ShortPassDamage;
            if (brain.TookHit || hurt || watchingPass && kit?.PressMelee != true)
            {
                brain.Decision = brain.TookHit ? RunnerDecision.EvadingHit :
                    hurt ? RunnerDecision.EndingBurst : RunnerDecision.EvadingTurn;
                brain.NeedsNewApproach = true;
                brain.PassBearing = Vector2.Zero;
                brain.PassHits = 0;
                brain.TookHit = false;
                BeginManeuver(uid, brain, target, now);
                return;
            }
        }
        if (!finishing && !HasComp<XenoLeapingComponent>(uid) && (brain.NeedsNewApproach ||
            observed && (!visible || IsWatching(target, offset)) || brain.Decision == RunnerDecision.ClosingToStrike))
        {
            if (visible && TryDirectEngagement(uid, brain, target, offset, marineVelocity, now))
                return;
            brain.NeedsNewApproach = true;
            if (!FindOpening(uid, brain, target, here, visible, observed, now))
                return;
        }
        if (!visible)
        {
            if (brain.LastSeen is {} seen && now - brain.SeenAt < TimeSpan.FromSeconds(6) &&
                !_xform.ToMapCoordinates(seen).InRange(here, 0.65f))
            {
                ClearManeuver(brain);
                Move(uid, seen);
                brain.Decision = RunnerDecision.Closing;
            }
            else
            {
                var origin = brain.LastSeen;
                Stop(uid, brain);
                if (origin is {} sighting)
                {
                    brain.SearchOrigin = sighting;
                    Investigate(uid, brain, sighting, now);
                }
            }
            return;
        }
        if (HasComp<XenoLeapingComponent>(uid))
            return;
        ClearManeuver(brain);
        if (brain.PassBearing == Vector2.Zero)
            brain.PassBearing = Bearing(offset);
        if (_melee.TryGetWeapon(uid, out var weaponUid, out var weapon) &&
            offset.Length() <= _range.GetUserLightAttackRange(uid, target, weapon))
        {
            _steering.Unregister(uid);
            brain.Decision = RunnerDecision.Pressing;
            if (weapon.NextAttack > now) return;
            Slash(uid, brain, target, weaponUid, weapon);
            return;
        }
        if (TryComp<XenoLeapComponent>(uid, out var leap) && offset.Length() <= (float) leap.Range &&
            Launch(uid, brain, target, offset, false))
            return;
        CloseToContact(uid, brain, target, marineVelocity, 0.45f);
        brain.Decision = RunnerDecision.Closing;
    }

    private bool IsWatching(EntityUid target, Vector2 offset) =>
        offset.LengthSquared() > 0.001f &&
        Vector2.Dot(_xform.GetWorldRotation(target).ToWorldVec(), Vector2.Normalize(offset)) > 0.55f;

    private void Slash(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target, EntityUid weaponUid, MeleeWeaponComponent weapon)
    {
        var lurker = TryComp<CMULurkerCombatComponent>(uid, out var hunter) && !hunter.Vampire;
        var reset = lurker && (brain.SupportingMarine != null || brain.BrokePair);
        if (lurker && !reset)
            TryCasteAction(uid, brain, target, "ActionXenoCripplingStrike");
        var before = brain.LandedSlashes;
        _combat.SetInCombatMode(uid, true);
        brain.Slashing = true;
        try { _melee.AttemptLightAttack(uid, weaponUid, weapon, target); }
        finally { brain.Slashing = false; }
        // The Lurker's native reset is valuable after a confirmed hit. Let the
        // next decision validate reach again before spending the buffed swing.
        if (reset && brain.LandedSlashes > before && _mob.IsAlive(target) &&
            TryCasteAction(uid, brain, target, "ActionXenoCripplingStrike"))
            brain.NextThink = _time.CurTime + _time.TickPeriod;
    }

    private Entity<ActionComponent>? ReadyLeap(EntityUid uid) => ReadyAction(uid, Comp<CMURunnerCombatComponent>(uid).LeapAction);

    private Entity<ActionComponent>? ReadyAction(EntityUid uid, string actionId)
    {
        foreach (var action in _actions.GetActions(uid))
        {
            if (MetaData(action.Owner).EntityPrototype?.ID == actionId && _actions.ValidAction(action))
                return action;
        }
        return null;
    }

    private bool Launch(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target, Vector2 offset, bool retreat)
    {
        // Walk the last few steps to a short strike. Keep Assault for
        // the return unless a reachable kill justifies spending it now.
        if (!retreat && brain.LeapAction.Id == "ActionXenoAssault" &&
            TryComp<CMUCasteCoordinationComponent>(uid, out var raider) && raider.ShortPass &&
            offset.LengthSquared() <= 3.75f * 3.75f && raider.Finish == null &&
            !CanPressScreen(uid, brain, raider, _xform.GetMoverCoordinates(uid), _time.CurTime) &&
            !CanPickOff(uid, target, _time.CurTime) && _steering.CanMoveStraightTo(uid, _xform.GetMapCoordinates(target)))
            return false;

        // Praetorian Dash crosses the entire firing lane. Save it for a
        // supported landing or a pick when several rifles cover the street.
        if (!retreat && brain.LeapAction.Id == "ActionXenoDash" &&
            TryComp<CMUCasteCoordinationComponent>(uid, out var ranged) && ranged.Nest != null &&
            offset.LengthSquared() > 4 && !CanPickOff(uid, target, _time.CurTime) &&
            (brain.SupportingMarine != null || EstimateOpposition(uid, brain, _time.CurTime) >= 2) &&
            !MeleeAtLanding(uid, target, ranged)) return false;
        if (!retreat && TryComp<CMUCasteCoordinationComponent>(uid, out var member) &&
            member.Strike is {} strike && !SupportedLeap(uid, target, strike))
            return false;
        if (ReadyLeap(uid) is not {} action || _actions.GetEvent(action) is not WorldTargetActionEvent ev ||
            !HasPounceLane(uid, target))
            return false;
        if (!retreat && !CanReturnFromAttack(uid, brain, target)) return false;
        ev.Target = _xform.GetMoverCoordinates(target);
        var origin = _xform.GetMoverCoordinates(uid);
        _actions.PerformAction(uid, action, ev);
        if (!ev.Handled)
            return false;
        CountAbility(brain, brain.LeapAction);
        if (!retreat) CallPartner(uid, target, brain.LeapAction);
        StartAttackManeuver(uid, brain, retreat ? RunnerDecision.RetreatPounce : RunnerDecision.Leaping);
        brain.NeedsNewApproach = false;
        brain.LastLeapOrigin = origin;
        brain.LeapStartedAt = _time.CurTime;
        brain.PassBearing = Bearing(offset);
        return true;
    }

    // Native leap flight also stops at anchored barricades, even across a visible lane.
    private bool HasPounceLane(EntityUid uid, EntityUid target) =>
        _interaction.InRangeUnobstructed(_xform.GetMapCoordinates(uid), _xform.GetMapCoordinates(target),
            0, CollisionGroup.BarricadeImpassable, e => !Transform(e).Anchored);

    private bool IsRunner(EntityUid uid) => HasComp<XenoBoneChipsComponent>(uid);

    private bool IsAcider(EntityUid uid) => HasComp<XenoAcidSlashComponent>(uid);

    private void Move(EntityUid uid, EntityCoordinates goal, float range = 0.45f, bool immediate = false)
    {
        if (TryComp<NPCSteeringComponent>(uid, out var old) && old.Status == SteeringStatus.NoPath)
            _steering.Unregister(uid);
        var steering = _steering.Register(uid, goal);
        steering.Range = range;
        steering.ImmediateContactStep = immediate;
        if (HasComp<CMUCasteCombatComponent>(uid))
        {
            CMUQueenSwarmSystem.ConfigureSteering(steering);
            if (!HasComp<Content.Shared.Prying.Components.PryingComponent>(uid))
                steering.Flags &= ~PathFlags.Prying;
            if (!HasComp<Content.Shared.Climbing.Components.ClimbingComponent>(uid))
                steering.Flags &= ~PathFlags.Climbing;
            steering.PreviewCorridor = true;
        }
        else
        {
            // Both base forms use their own combat components. Apply
            // checked direct steering to their short contact steps too.
            steering.PreviewCorridor = immediate && (IsRunner(uid) ||
                TryComp<CMULurkerCombatComponent>(uid, out var lurker) && !lurker.Vampire);
            steering.Flags = PathFlags.Interact | PathFlags.Climbing | PathFlags.Prying;
        }
    }

}

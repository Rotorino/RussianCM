using Content.Shared._RMC14.Xenonids.CriticalGrace;
using System.Numerics;
using System.Linq;
using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.Xenomorphs.Runner;
using Content.Server.NPC.Components;
using Content.Server.NPC.Systems;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Xenonids.Projectile.Spit.Charge;
using Content.Shared.Actions;
using Content.Shared.Interaction;
using Content.Shared.Physics;
using Content.Shared.Movement.Components;
using Content.Shared.Movement.Systems;
using Content.Shared.Damage;
using Content.Shared.Damage.Systems;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Map;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.Xenomorphs;

[TestFixture]
public sealed class CMURunnerCombatTest : GameTest
{
    [TestCase(16.5f, false)]
    [TestCase(18.5f, false)]
    [TestCase(16.5f, true)]
    public async Task ReconsiderFightAsFireteamAdvances(float partnerX, bool split)
    {
        EntityUid map = default, grid = default, runner = default, lead = default, partner = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
            });
            await Pair.RunSeconds(1);
            await Server.WaitAssertion(() =>
            {
                runner = SSpawnAtPosition("CMUXenoRunnerNPC", new EntityCoordinates(grid, 9.5f, 16.5f));
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 15.5f, 16.5f));
                partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, partnerX, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(partner);
                SEntMan.GetComponent<CMURunnerCombatComponent>(runner).Target = lead;
            });
            await Pair.RunTicksSync(3);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                Assert.That(brain.Ambush, Is.Not.Null, brain.PlanReason);
                var plan = brain.Ambush!;
                Assert.That(plan.Phase, Is.EqualTo(AmbushPhase.BreakSight));
                Assert.That(plan.Tactic, Is.EqualTo(RunnerTactic.DrawPair));
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoLeap"), Is.Zero);
                var xform = Server.System<SharedTransformSystem>();
                var cover = xform.ToMapCoordinates(plan.Corner);
                foreach (var shooter in new[] { lead, partner })
                    Assert.That(Server.System<CMURunnerCombatSystem>().CoverAt(xform.GetMapCoordinates(shooter), cover), Is.EqualTo(3));
            });
            // The same starting position should produce a different meeting point
            // if only the lead moves. Stop moving both once the Runner loses sight.
            for (var step = 1; step <= 3; step++)
            {
                await Server.WaitAssertion(() =>
                {
                    var xform = Server.System<SharedTransformSystem>();
                    xform.SetCoordinates(lead, new EntityCoordinates(grid, 15.5f - step * 0.33f, 16.5f));
                    if (!split)
                        xform.SetCoordinates(partner, new EntityCoordinates(grid, partnerX - step * 0.33f, 16.5f));
                });
                await Pair.RunTicksSync(3);
            }
            await Server.WaitAssertion(() =>
            {
                var plan = SEntMan.GetComponent<CMURunnerCombatComponent>(runner).Ambush!;
                Assert.That(plan.Tactic, Is.EqualTo(split ? RunnerTactic.Intercept : RunnerTactic.DrawPair));
                if (split)
                {
                    Assert.That(plan.Approach, Is.Not.Null);
                    Assert.That(plan.FightPoint, Is.Not.EqualTo(plan.Pocket));
                }
            });
            await Pair.RunSeconds(4);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                Assert.That(brain.Decision, Is.EqualTo(RunnerDecision.AmbushingCorner), brain.PlanReason);
                Assert.That(brain.Ambush?.Phase, Is.EqualTo(AmbushPhase.DrawPursuit));
                if (split)
                {
                    Assert.That(brain.Ambush!.Approach, Is.Null, "An expired intercept must not hold the Runner in place");
                    Assert.That(brain.Ambush.Tactic, Is.EqualTo(RunnerTactic.BreakContact));
                }
                var xform = Server.System<SharedTransformSystem>();
                Assert.That(xform.GetMapCoordinates(runner).InRange(xform.ToMapCoordinates(brain.Ambush!.Pocket), 0.6f), Is.True);
                xform.SetCoordinates(lead, new EntityCoordinates(grid, 5.5f, 6.2f));
            });
            await Pair.RunSeconds(2);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoLeap"), Is.EqualTo(1), brain.PlanReason);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoTackleAttempt"), Is.GreaterThanOrEqualTo(2));
                Assert.That(brain.Ambush?.Pulled, Is.EqualTo(lead));
                Assert.That(Server.System<SharedTransformSystem>().GetMoverCoordinates(lead).Y, Is.LessThan(5));
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase(false)]
    [TestCase(true)]
    public async Task ArrivingBehindCoverEndsPassTravelUntilPursuerAppears(bool riskyReturn)
    {
        EntityUid map = default, grid = default, runner = default, lead = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
            });
            await Pair.RunSeconds(1);
            var corner = riskyReturn
                ? new EntityCoordinates(grid, 3.5f, 13.5f)
                : new EntityCoordinates(grid, 5.6f, 13.55f);
            await Server.WaitAssertion(() =>
            {
                // The pursuer is on the far side of the wall. The travel
                // deadline has expired but the corner still screens both rifles.
                runner = SSpawnAtPosition("CMUXenoRunnerNPC", corner);
                if (riskyReturn)
                {
                    Server.System<DamageableSystem>().TryChangeDamage(runner,
                        new DamageSpecifier { DamageDict = new() { ["Blunt"] = 160 } }, ignoreResistances: true);
                }
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 8.24f, 13.31f));
                var partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 13.65f, 16.46f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(partner);
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                var now = Server.Resolve<Robust.Shared.Timing.IGameTiming>().CurTime;
                var xform = Server.System<SharedTransformSystem>();
                brain.Target = lead;
                brain.LastSeen = new EntityCoordinates(grid, 10, 16.7f);
                brain.SeenAt = now - TimeSpan.FromSeconds(3);
                if (riskyReturn)
                {
                    brain.IncomingByMarine[lead] = new()
                    {
                        (brain.SeenAt - TimeSpan.FromSeconds(0.25), 40),
                        (brain.SeenAt, 40),
                    };
                }
                brain.Ambush = new RunnerAmbush(corner, corner, corner, now)
                {
                    Phase = AmbushPhase.Intercept,
                    Tactic = RunnerTactic.Relocate,
                    Partner = new RunnerSighting(partner, xform.GetMapCoordinates(partner), brain.SeenAt),
                    Pass = new RunnerPass(corner, Vector2.UnitY, brain.SeenAt)
                    {
                        Contact = xform.ToMapCoordinates(brain.LastSeen.Value),
                        MoveUntil = now,
                        Cleared = true,
                    },
                };
            });
            await Pair.RunTicksSync(40);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                var xform = Server.System<SharedTransformSystem>();
                Assert.That(brain.Ambush?.Tactic, Is.EqualTo(RunnerTactic.Reassess), brain.PlanReason);
                Assert.That(xform.GetMapCoordinates(runner).InRange(xform.ToMapCoordinates(corner), 0.25f), Is.True);
                Assert.That(brain.LandedSlashes, Is.Zero);
                xform.SetCoordinates(lead, riskyReturn
                    ? new EntityCoordinates(grid, 7.6f, 12.6f)
                    : corner.Offset(new Vector2(0, -0.85f)));
            });
            if (riskyReturn)
            {
                await Pair.RunTicksSync(3);
                await Server.WaitAssertion(() =>
                {
                    var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                    Assert.That(brain.Ambush?.Tactic, Is.EqualTo(RunnerTactic.Bait), brain.PlanReason);
                    Assert.That(brain.Ambush?.Pass?.StrikeTarget, Is.Null);
                });
                await Pair.RunTicksSync(18);
                await Server.WaitAssertion(() =>
                {
                    var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                    var xform = Server.System<SharedTransformSystem>();
                    Assert.That(brain.LandedSlashes, Is.Zero, brain.PlanReason);
                    Assert.That(Server.System<CMURunnerCombatSystem>().CoverAt(xform.GetMapCoordinates(lead),
                        xform.GetMapCoordinates(runner)), Is.EqualTo(3), brain.PlanReason);
                });
                return;
            }
            await Pair.RunTicksSync(8);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                Assert.That(brain.LandedSlashes, Is.EqualTo(1), brain.PlanReason);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [Test]
    public async Task DriveByCarriesThroughContactAndRejectsCoveredReturn()
    {
        EntityUid map = default, grid = default, runner = default, lead = default, partner = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
            });
            await Pair.RunSeconds(1);
            await Server.WaitAssertion(() =>
            {
                var start = new EntityCoordinates(grid, 10.6f, 13.4f);
                runner = SSpawnAtPosition("CMUXenoRunnerNPC", start);
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 10.9f, 16.5f));
                partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 19.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(partner);
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                var now = Server.Resolve<Robust.Shared.Timing.IGameTiming>().CurTime;
                var xform = Server.System<SharedTransformSystem>();
                // Start at the doorway after the rear marine has peeled off.
                brain.Target = lead;
                brain.Ambush = new RunnerAmbush(start, start, start, now)
                {
                    Phase = AmbushPhase.DrawPursuit,
                    Tactic = RunnerTactic.Pursue,
                    Approach = start,
                    OpportunityUntil = now + TimeSpan.FromSeconds(2),
                    Partner = new RunnerSighting(partner, xform.GetMapCoordinates(partner), now),
                };
            });
            await Pair.RunTicksSync(17);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                Assert.That(brain.LandedSlashes, Is.EqualTo(1), brain.PlanReason);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoLeap"), Is.Zero);
                Assert.That(brain.Ambush?.Pass, Is.Not.Null, brain.PlanReason);
                var xform = Server.System<SharedTransformSystem>();
                var position = xform.GetMoverCoordinates(runner);
                Assert.That(position.Y > 16.5f || position.X < 9.5f, Is.True, $"{position} {brain.PlanReason}");
                xform.SetCoordinates(partner, new EntityCoordinates(grid, 13.5f, 16.5f));
            });
            await Pair.RunTicksSync(38);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                Assert.That(brain.LandedSlashes, Is.EqualTo(1), brain.PlanReason);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoLeap"), Is.Zero);
                Assert.That(brain.Ambush?.Pass?.Cleared, Is.True, brain.PlanReason);
                var xform = Server.System<SharedTransformSystem>();
                Assert.That(xform.GetMapCoordinates(runner).InRange(xform.GetMapCoordinates(lead), 2), Is.False);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase("CMUXenoRunnerNPC", true)]
    [TestCase("CMUXenoRunnerAciderNPC", false)]
    public async Task CrossFireOnFootAndCounterTheSurvivor(string prototype, bool hasLeap)
    {
        EntityUid map = default, grid = default, xeno = default, lead = default, partner = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
            });
            // As in the browser encounter, allow the grid to build its
            // navigation mesh before asking for a checked contact step.
            await Pair.RunSeconds(1);
            await Server.WaitAssertion(() =>
            {
                xeno = SSpawnAtPosition(prototype, new EntityCoordinates(grid, 9.5f, 16.5f));
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 14.5f, 16.5f));
                partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 16.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(partner);
                SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).Target = lead;
            });
            await Pair.RunTicksSync(3);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.SupportingMarine, Is.EqualTo(partner));
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoLeap"), Is.Zero);
                var steering = SEntMan.GetComponent<NPCSteeringComponent>(xeno);
                Assert.That(steering.ImmediateContactStep, Is.True, brain.PlanReason);
                Assert.That(steering.PreviewCorridor, Is.True, brain.PlanReason);
                if (hasLeap)
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoBoneChips"), Is.Positive);
            });
            await Pair.RunSeconds(2);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.LandedSlashes, Is.Positive, brain.PlanReason);
                if (!hasLeap)
                    Assert.That(SEntMan.HasComponent<UserAcidedComponent>(lead), Is.True);
                // This scenario starts after the one-second human injury grace has expired.
                SEntMan.RemoveComponent<CriticalGraceTimeComponent>(lead);
                Server.System<DamageableSystem>().TryChangeDamage(lead,
                    new DamageSpecifier { DamageDict = new() { ["Blunt"] = 220 } },
                    ignoreResistances: true, origin: xeno);
            });
            await Pair.RunSeconds(2);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.DownedMarine, Is.EqualTo(lead));
                Assert.That(brain.Target, Is.EqualTo(partner));
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoTackleAttempt"), Is.Zero, brain.PlanReason);
                if (hasLeap)
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoLeap"), Is.Positive);
                Assert.That(Server.System<DamageableSystem>().GetTotalDamage(partner).Float(), Is.Positive, brain.PlanReason);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase(true)]
    [TestCase(false)]
    public async Task PounceInContactWithoutBackingOutToLaunch(bool partnerStunned)
    {
        EntityUid map = default, runner = default, lead = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                var grid = insert!.Value.Owner;
                runner = SSpawnAtPosition("CMUXenoRunnerNPC", new EntityCoordinates(grid, 9.5f, 16.5f));
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 9.9f, 16.5f));
                var partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 14.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(partner);
                if (partnerStunned)
                    Assert.That(Server.System<Content.Shared.Stunnable.SharedStunSystem>().TryParalyze(
                        partner, TimeSpan.FromSeconds(6), true), Is.True);
                SEntMan.GetComponent<CMURunnerCombatComponent>(runner).Target = lead;
            });
            await Pair.RunTicksSync(10);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoLeap"), Is.EqualTo(1), brain.PlanReason);
                Assert.That(SEntMan.HasComponent<Content.Shared.Stunnable.StunnedComponent>(lead), Is.True);
                var transform = Server.System<SharedTransformSystem>();
                Assert.That(transform.GetMapCoordinates(runner).InRange(transform.GetMapCoordinates(lead), 1), Is.True);
            });
            // With the second marine firing, use the first pin for damage.
            // Otherwise chain the tackle before another leap can clear it.
            await Pair.RunSeconds(partnerStunned ? 4 : 1);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoLeap"), Is.EqualTo(1), brain.PlanReason);
                Assert.That(brain.LandedSlashes, Is.Positive, brain.PlanReason);
                if (!partnerStunned)
                {
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoTackleAttempt"), Is.Zero);
                    return;
                }
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoTackleAttempt"), Is.InRange(4, 5));
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoKnockdown"), Is.EqualTo(1));
                Assert.That(SEntMan.HasComponent<Content.Shared.Stunnable.StunnedComponent>(lead), Is.True);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [Test]
    public async Task SearchAfterLosingContactAndReacquire()
    {
        EntityUid map = default, grid = default, xeno = default, marine = default;
        var xform = Server.System<SharedTransformSystem>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
            });
            await Pair.RunSeconds(1);
            await Server.WaitPost(() =>
            {
                marine = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 13.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(marine);
                xeno = SSpawnAtPosition("CMUXenoLurkerNPC", new EntityCoordinates(grid, 9.5f, 16.5f));
            });
            await Pair.RunTicksSync(8);
            await Server.WaitAssertion(() =>
            {
                Assert.That(SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).Target, Is.EqualTo(marine));
                xform.SetCoordinates(marine, new EntityCoordinates(grid, 50.5f, 50.5f));
            });
            await Pair.RunSeconds(6);
            var start = Vector2.Zero;
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.Decision, Is.EqualTo(RunnerDecision.Investigating));
                Assert.That(brain.Target, Is.Null);
                Assert.That(brain.SearchGoal, Is.Not.Null);
                start = xform.GetWorldPosition(xeno);
            });
            var traveled = 0f;
            for (var i = 0; i < 24 && traveled < 1.5f; i++)
            {
                await Pair.RunTicksSync(5);
                await Server.WaitPost(() => traveled = Vector2.Distance(start, xform.GetWorldPosition(xeno)));
            }
            Assert.That(traveled, Is.GreaterThanOrEqualTo(1.5f), "Search must actually move through the ward.");
            await Server.WaitPost(() => xform.SetCoordinates(marine, xform.GetMoverCoordinates(xeno)));
            await Pair.RunTicksSync(10);
            await Server.WaitAssertion(() => Assert.That(SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).Target,
                Is.EqualTo(marine)));
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase("CMUXenoRunnerNPC")]
    [TestCase("CMUXenoLurkerNPC")]
    [TestCase("CMUXenoLurkerVampireNPC")]
    public async Task CloseOnFootWhenLeapIsUnavailable(string caste)
    {
        EntityUid map = default, grid = default, xeno = default, marine = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
            });
            await Pair.RunSeconds(1);
            await Server.WaitPost(() =>
            {
                marine = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 13.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(marine);
                Server.System<SharedTransformSystem>().SetWorldRotation(marine, Angle.FromWorldVec(Vector2.UnitX));
                xeno = SSpawnAtPosition(caste, new EntityCoordinates(grid, 9.5f, 16.5f));
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                brain.Target = marine;
                brain.NeedsNewApproach = true;
                brain.LastAttackBearing = -Vector2.UnitX;
                var actions = Server.System<SharedActionsSystem>();
                var jump = actions.GetActions(xeno).Single(a => SEntMan.GetComponent<MetaDataComponent>(a.Owner).EntityPrototype?.ID == brain.LeapAction);
                actions.SetCooldown(jump.AsNullable(), TimeSpan.FromSeconds(15));
            });
            await Pair.RunTicksSync(3);
            await Server.WaitAssertion(() =>
                Assert.That(SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).Decision, Is.EqualTo(RunnerDecision.ClosingToStrike)));
            await Pair.RunTicksSync(45);
            await Server.WaitAssertion(() => Assert.That(
                Server.System<DamageableSystem>().GetTotalDamage(marine).Float(), Is.Positive,
                "A clear walk to contact should produce a real hit during the leap cooldown."));
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase(RunnerDecision.SeekingCover, false, 2.1f)]
    [TestCase(RunnerDecision.BreakingPursuit, false, 2.1f)]
    [TestCase(RunnerDecision.BreakingPursuit, true, 2.1f)]
    [TestCase(RunnerDecision.SeekingCover, false, 4.5f)]
    [TestCase(RunnerDecision.BreakingPursuit, false, 7f)]
    [TestCase(RunnerDecision.SeekingCover, true, 7f)]
    [TestCase(RunnerDecision.Flanking, false, 4.5f)]
    [TestCase(RunnerDecision.Flanking, false, 7f)]
    public async Task ReconsiderRouteWhenMarineTurns(RunnerDecision route, bool turnBack, float gap)
    {
        EntityUid map = default, grid = default, runner = default, marine = default;
        var xform = Server.System<SharedTransformSystem>();
        var time = Server.Resolve<Robust.Shared.Timing.IGameTiming>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
            });
            await Pair.RunSeconds(1);
            await Server.WaitPost(() =>
            {
                var marineX = gap > 3 ? 15.5f : 13.5f;
                marine = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, marineX, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(marine);
                xform.SetWorldRotation(marine, Angle.FromWorldVec(-Vector2.UnitX));
                var from = new EntityCoordinates(grid, marineX - gap, 16.5f);
                runner = SSpawnAtPosition("CMUXenoRunnerNPC", from);
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                brain.Target = marine;
                brain.Decision = route;
                var goal = from.Offset(new Vector2(-3f, 0));
                if (route == RunnerDecision.Flanking)
                {
                    goal = from.Offset(gap > 6 ? new Vector2(1.75f, 0) : new Vector2(0, 1.75f));
                    brain.NeedsNewApproach = true;
                    brain.LastAttackBearing = -Vector2.UnitX;
                    brain.FlankDestination = goal;
                    brain.ProgressDeadline = time.CurTime + TimeSpan.FromSeconds(2);
                }
                else
                    brain.EscapePoint = goal;
                brain.ReassessAt = time.CurTime + TimeSpan.FromSeconds(4);
                Server.System<NPCSteeringSystem>().Register(runner, goal);
            });
            // Open the longer flank before its existing steering leg carries it inside leap range.
            if (route != RunnerDecision.Flanking || gap <= 6)
                await Pair.RunTicksSync(3);
            await Server.WaitAssertion(() =>
            {
                Assert.That(SEntMan.GetComponent<CMURunnerCombatComponent>(runner).Decision, Is.EqualTo(route));
                xform.SetWorldRotation(marine, Angle.FromWorldVec(Vector2.UnitX));
            });
            var attempted = false;
            var brokeAway = false;
            var pounced = false;
            var stepped = false;
            var trace = new List<string>();
            for (var i = 0; i < 45 && !brokeAway; i++)
            {
                await Pair.RunTicksSync(1);
                await Server.WaitAssertion(() =>
                {
                    var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                    if (i % 4 == 0)
                        trace.Add($"{i} {brain.Decision} at {xform.GetMoverCoordinates(runner).Position}");
                    stepped |= brain.Decision is RunnerDecision.ClosingForRetreatPounce or
                        RunnerDecision.ClosingForFlankPounce or RunnerDecision.ClosingToStrike;
                    if (brain.Decision is RunnerDecision.RetreatPounce or RunnerDecision.Leaping)
                    {
                        pounced = attempted = true;
                        Assert.That(xform.ToMapCoordinates(brain.LastLeapOrigin).InRange(xform.GetMapCoordinates(marine), 6.01f), Is.True);
                    }
                    if (brain.Decision is RunnerDecision.TakingOpening or RunnerDecision.ClosingForRetreatPounce)
                    {
                        attempted = true;
                        if (turnBack)
                            xform.SetWorldRotation(marine, Angle.FromWorldVec(-Vector2.UnitX));
                    }
                    brokeAway = attempted && (route == RunnerDecision.Flanking ? brain.LandedSlashes > 0 : brain.Decision == RunnerDecision.BreakingPursuit);
                });
            }
            Assert.That(brokeAway, Is.True, $"Finish the pass. Stepped {stepped}, pounced {pounced}. {string.Join(" | ", trace)}");
            Assert.That(stepped, Is.EqualTo(gap > 6));
            Assert.That(pounced, Is.EqualTo(gap > 3 && !turnBack));
            await Pair.RunTicksSync(8);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                Assert.That(brain.LandedSlashes, Is.EqualTo(turnBack ? 0 : 1));
                Assert.That(brain.RetreatSlashes, Is.EqualTo(route == RunnerDecision.Flanking ? 0 : brain.LandedSlashes));
                Assert.That(brain.CounterSlashes, Is.Zero, "This marine never ran past.");
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase(true, false)]
    [TestCase(false, false)]
    [TestCase(true, true)]
    [TestCase(false, true)]
    public async Task CounterRequiresThePursuerToRunPast(bool runPast, bool flanking)
    {
        EntityUid map = default, grid = default, runner = default, marine = default;
        var xform = Server.System<SharedTransformSystem>();
        var movement = Server.System<SharedMoverController>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
                SSpawnAtPosition("CMWindowSolaris", new EntityCoordinates(grid, 12.5f, 15.5f));
            });
            await Pair.RunSeconds(1);
            await Server.WaitPost(() =>
            {
                marine = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 11.75f, 16.65f));
                SEntMan.EnsureComponent<MarineComponent>(marine);
                xform.SetWorldRotation(marine, Angle.FromWorldVec(Vector2.UnitX));
                runner = SSpawnAtPosition("CMUXenoRunnerNPC", new EntityCoordinates(grid, 13.5f, flanking ? 15.3f : 15.7f));
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                brain.Target = marine;
                brain.Decision = RunnerDecision.Recovering;
                brain.NeedsNewApproach = true;
                brain.ReassessAt = Server.Resolve<Robust.Shared.Timing.IGameTiming>().CurTime + brain.BreakContactTime;
                if (flanking)
                {
                    // Begin on a live flank leg as the marine comes around the window.
                    brain.Decision = RunnerDecision.Flanking;
                    brain.LastSeen = xform.GetMoverCoordinates(marine);
                    brain.SeenAt = Server.Resolve<Robust.Shared.Timing.IGameTiming>().CurTime;
                    brain.NextThink = brain.SeenAt + TimeSpan.FromSeconds(0.3);
                    brain.FlankDestination = new EntityCoordinates(grid, 13.5f, 18.5f);
                    var leg = new EntityCoordinates(grid, 13.5f, 15.7f);
                    brain.FlankRoute.Enqueue(leg);
                    Server.System<NPCSteeringSystem>().Register(runner, leg).Range = 0.1f;
                }
                movement.SetVelocityDirection((marine, SEntMan.EnsureComponent<InputMoverComponent>(marine)), Direction.East, 0, true);
            });

            var stopped = false;
            var armed = false;
            var hitTick = -1;
            var hitAt = Vector2.Zero;
            var exitDistance = 0f;
            for (var i = 0; i < 60; i++)
            {
                await Pair.RunTicksSync(1);
                await Server.WaitAssertion(() =>
                {
                    var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                    var position = xform.GetMoverCoordinates(runner).Position;
                    var marineX = xform.GetMoverCoordinates(marine).X;
                    if (!stopped && marineX >= (runPast ? 15.4f : 12.99f))
                    {
                        movement.SetVelocityDirection((marine, SEntMan.GetComponent<InputMoverComponent>(marine)), Direction.East, 0, false);
                        stopped = true;
                    }
                    armed |= brain.CounterWindowUntil > TimeSpan.Zero;
                    if (brain.CounterSlashes == 0) return;
                    Assert.That(runPast, Is.True, "Stopping short should never trigger the counter.");
                    Assert.That(brain.CounterSlashes, Is.EqualTo(1));
                    if (hitTick < 0)
                    {
                        hitTick = i;
                        hitAt = position;
                        Assert.That(marineX, Is.GreaterThan(13.5f));
                        Assert.That(brain.Decision, Is.EqualTo(RunnerDecision.BreakingPursuit));
                    }
                    if (i - hitTick < 24)
                    {
                        Assert.That(brain.LandedSlashes, Is.EqualTo(1), "Do not continue pressing after the counter.");
                        exitDistance = MathF.Max(exitDistance, Vector2.Distance(hitAt, position));
                    }
                });
            }
            Assert.That(armed, Is.True, "The Runner must first observe a closing pursuer.");
            Assert.That(stopped, Is.True);
            if (runPast)
            {
                Assert.That(hitTick, Is.InRange(1, 35));
                Assert.That(exitDistance, Is.GreaterThan(1.5f));
            }
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [Test]
    public async Task BrokenSolarisWindowDoesNotShelterRunner()
    {
        var map = await Pair.CreateTestMap();
        MapCoordinates marine = default, runner = default;
        await Server.WaitAssertion(() =>
        {
            var window = SSpawnAtPosition("CMWindowSolaris", map.GridCoords);
            var center = Server.System<SharedTransformSystem>().GetMapCoordinates(window);
            marine = center.Offset(-2f, 0);
            runner = center.Offset(2f, 0);
            Assert.That(Server.System<CMURunnerCombatSystem>().CoverAt(marine, runner), Is.EqualTo(3));
            Server.System<DamageableSystem>().TryChangeDamage(window,
                new DamageSpecifier { DamageDict = new() { ["Blunt"] = 45 } }, ignoreResistances: true);
        });
        await Pair.RunTicksSync(5);
        await Server.WaitAssertion(() =>
        {
            Assert.That(Server.System<EntityLookupSystem>().GetEntitiesInRange(
                Server.System<SharedTransformSystem>().ToMapCoordinates(map.GridCoords), 1f)
                .Any(e => SEntMan.GetComponent<MetaDataComponent>(e).EntityPrototype?.ID == "RMCWindowFrameSolaris"), Is.True);
            Assert.That(Server.System<CMURunnerCombatSystem>().CoverAt(marine, runner), Is.Zero);
        });
    }

    [TestCase("shoulder")]
    [TestCase("shatter")]
    [TestCase("shatter-during-step")]
    [TestCase("pursuit")]
    public async Task RunnerRespondsWhileSheltering(string scenario)
    {
        EntityUid map = default, grid = default, runner = default, marine = default, window = default;
        var start = new Vector2(10.5f, 16.7f);
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
                window = SSpawnAtPosition("CMWindowSolaris", new EntityCoordinates(grid, 12.5f, 16.5f));
            });
            await Pair.RunSeconds(1);
            var xform = Server.System<SharedTransformSystem>();
            var combat = Server.System<CMURunnerCombatSystem>();
            await Server.WaitAssertion(() =>
            {
                marine = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 15.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(marine);
                runner = SSpawnAtPosition("CMUXenoRunnerNPC", new EntityCoordinates(grid, start));
                xform.SetWorldRotation(marine, Angle.FromWorldVec(-Vector2.UnitX));
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                brain.Target = marine;
                brain.Decision = RunnerDecision.HoldingCover;
                brain.ReassessAt = Server.Resolve<Robust.Shared.Timing.IGameTiming>().CurTime + brain.BreakContactTime;
                Assert.That(Protection(), Is.EqualTo(3));
                if (scenario == "shatter")
                    BreakPane();
                else if (scenario != "pursuit")
                {
                    xform.SetCoordinates(marine, new EntityCoordinates(grid, 15.5f, 17.5f));
                    Assert.That(Protection(), Is.EqualTo(2));
                }
            });

            if (scenario == "pursuit")
            {
                var brokeAway = false;
                var clearedPocket = false;
                await Pair.RunTicksSync(6);
                await Server.WaitPost(() =>
                {
                    var mover = SEntMan.EnsureComponent<InputMoverComponent>(marine);
                    Server.System<SharedMoverController>().SetVelocityDirection((marine, mover), Direction.West, 0, true);
                });
                var trace = new List<string>();
                for (var tick = 0; tick < 80 && !clearedPocket; tick++)
                {
                    await Pair.RunTicksSync(1);
                    await Server.WaitAssertion(() =>
                    {
                        var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                        if (tick % 6 == 0)
                            trace.Add($"{tick}: {brain.Decision} marine {xform.GetMoverCoordinates(marine).Position} runner {xform.GetMoverCoordinates(runner).Position} observed {brain.LastSeen}");
                        brokeAway |= brain.Decision == RunnerDecision.BreakingPursuit;
                        if (!brokeAway) return;
                        var travelled = Vector2.Distance(start, xform.GetMoverCoordinates(runner).Position);
                        if (travelled < 2.75f)
                            Assert.That(brain.Decision, Is.Not.EqualTo(RunnerDecision.HoldingCover));
                        clearedPocket = travelled >= 3f;
                    });
                }
                Assert.That(clearedPocket, Is.True, $"Leave the window and open distance when the marine closes. {string.Join(" | ", trace)}");
                return;
            }

            var adjusted = false;
            var relocated = false;
            var broken = scenario == "shatter";
            var settledTicks = 0;
            var settled = Vector2.Zero;
            for (var i = 0; i < 100 && settledTicks < 14; i++)
            {
                await Pair.RunTicksSync(1);
                await Server.WaitAssertion(() =>
                {
                    var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                    var position = xform.GetMoverCoordinates(runner).Position;
                    if (brain.Decision == RunnerDecision.AdjustingCover)
                    {
                        adjusted = true;
                        if (!broken && scenario == "shatter-during-step")
                        {
                            BreakPane();
                            broken = true;
                        }
                    }
                    relocated |= brain.Decision == RunnerDecision.SeekingCover;
                    if (scenario == "shoulder")
                    {
                        Assert.That(MathF.Floor(position.X), Is.EqualTo(MathF.Floor(start.X)));
                        Assert.That(MathF.Floor(position.Y), Is.EqualTo(MathF.Floor(start.Y)));
                    }
                    if (brain.Decision != RunnerDecision.HoldingCover || Protection() != 3 ||
                        !(broken ? relocated : adjusted))
                    {
                        settledTicks = 0;
                        return;
                    }
                    Assert.That(SEntMan.HasComponent<NPCSteeringComponent>(runner), Is.False);
                    Assert.That(Vector2.Distance(position, start), broken ? Is.GreaterThan(1f) : Is.LessThan(0.75f));
                    if (++settledTicks == 6)
                        settled = position;
                    if (settledTicks > 6)
                        Assert.That(Vector2.Distance(settled, position), Is.LessThan(0.08f));
                });
            }
            Assert.That(settledTicks, Is.EqualTo(14), "The Runner should regain full cover and stop.");
            if (scenario == "shoulder")
                Assert.That(relocated, Is.False);

            int Protection() => combat.CoverAt(xform.GetMapCoordinates(marine), xform.GetMapCoordinates(runner));
            void BreakPane() => Server.System<DamageableSystem>().TryChangeDamage(window,
                new DamageSpecifier { DamageDict = new() { ["Blunt"] = 45 } }, ignoreResistances: true);
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase("exposed")]
    [TestCase("turn")]
    [TestCase("hit")]
    [TestCase("wounded")]
    [TestCase("flank")]
    [TestCase("guarded")]
    [TestCase("spotted")]
    [TestCase("tracking")]
    [TestCase("blocked-angle")]
    public async Task SoloRunnerRespondsToContact(string response)
    {
        EntityUid map = default, grid = default, runner = default, marine = default;
        var tracking = response == "tracking";
        var spotted = response == "spotted" || tracking;
        var flank = spotted || response is "flank" or "blocked-angle";
        var guarded = response == "guarded";
        EntityUid rearWall = default;
        var expected = response switch
        {
            "turn" => RunnerDecision.EvadingTurn,
            "hit" => RunnerDecision.EvadingHit,
            "wounded" => RunnerDecision.EndingBurst,
            _ => RunnerDecision.Pressing,
        };
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
                if (guarded)
                {
                    // The marine watches the only entrance. Opening the rear wall later creates a new lane.
                    for (var x = 11.5f; x <= 14.5f; x++)
                    {
                        SSpawnAtPosition("CMWallSolaris", new EntityCoordinates(grid, x, 15.5f));
                        SSpawnAtPosition("CMWallSolaris", new EntityCoordinates(grid, x, 17.5f));
                    }
                    rearWall = SSpawnAtPosition("CMWallSolaris", new EntityCoordinates(grid, 14.5f, 16.5f));
                }
            });
            await Pair.RunSeconds(1);
            await Server.WaitPost(() =>
            {
                marine = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 13.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(marine);
                Server.System<SharedTransformSystem>().SetWorldRotation(marine, Angle.FromWorldVec(flank ? -Vector2.UnitX : Vector2.UnitX));
                runner = SSpawnAtPosition("CMUXenoRunnerNPC", new EntityCoordinates(grid, flank ? 17.5f : 9.5f, 16.5f));
                if (flank || response == "wounded")
                    Hurt(55, null);
            });

            EntityCoordinates? oldLane = null;
            EntityCoordinates? pinnedAt = null;
            var initialLegs = 0;
            var sightTick = -1;
            var abortTick = -1;
            var hiddenTurn = false;
            var exposedTicks = 0;
            var waitingTicks = 0;
            var rearOpen = false;
            var bearings = new List<Vector2>();
            var wideApproach = false;
            var reacted = false;
            var leaped = false;
            var success = false;
            var distanceAtHit = 0f;
            var slashTick = 0;
            var retreatObserved = false;
            var heldTicks = 0;
            var consecutiveHeldTicks = 0;
            var settledPosition = Vector2.Zero;
            var previous = RunnerDecision.Searching;
            for (var i = 0; i < (flank || guarded ? 660 : 360) && !success; i++)
            {
                await Pair.RunTicksSync(1);
                await Server.WaitPost(() =>
                {
                    var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(runner);
                    var xform = Server.System<SharedTransformSystem>();
                    var offset = xform.GetWorldPosition(runner) - xform.GetWorldPosition(marine);
                    leaped |= brain.Decision == RunnerDecision.Leaping;
                    previous = brain.Decision;
                    if (response == "blocked-angle")
                    {
                        if (brain.LandedSlashes == 1 && !reacted)
                        {
                            reacted = true;
                            xform.SetWorldRotation(marine, Angle.FromWorldVec(offset));
                        }
                        if (oldLane == null && brain.FlankDestination is {} goal)
                        {
                            oldLane = goal;
                            pinnedAt = xform.GetMoverCoordinates(runner);
                            sightTick = i;
                        }
                        if (oldLane == null) return;
                        // Model a blocked approach while native steering continues to request movement.
                        if (abortTick < 0 && brain.RejectedFlanks.Count == 0)
                        {
                            Assert.That(i - sightTick, Is.LessThan(55), "Abandon the stalled leg promptly.");
                            xform.SetCoordinates(runner, pinnedAt!.Value);
                            return;
                        }
                        if (abortTick < 0) abortTick = i;
                        if (brain.FlankDestination is {} retry)
                        {
                            var enemy = xform.GetWorldPosition(marine);
                            var rejected = Vector2.Normalize(xform.ToMapCoordinates(oldLane.Value).Position - enemy);
                            var candidate = Vector2.Normalize(xform.ToMapCoordinates(retry).Position - enemy);
                            Assert.That(Vector2.Dot(rejected, candidate), Is.LessThanOrEqualTo(0.83f));
                        }
                        success = i - abortTick >= 90;
                        return;
                    }
                    if (guarded)
                    {
                        if (brain.LandedSlashes == 1 && !reacted)
                        {
                            reacted = true;
                            xform.SetWorldRotation(marine, Angle.FromWorldVec(offset));
                        }
                        if (!rearOpen)
                        {
                            Assert.That(brain.LandedSlashes, Is.LessThanOrEqualTo(1));
                            if (brain.Decision == RunnerDecision.WaitingForOpening && ++waitingTicks >= 12)
                            {
                                SEntMan.DeleteEntity(rearWall);
                                rearOpen = true;
                            }
                        }
                        else if (brain.LandedSlashes >= 2)
                        {
                            Assert.That(brain.LastAttackBearing.X, Is.GreaterThan(0.6f));
                            success = true;
                        }
                        return;
                    }
                    if (spotted)
                    {
                        if (brain.LandedSlashes == 1 && !reacted)
                        {
                            reacted = true;
                            xform.SetWorldRotation(marine, Angle.FromWorldVec(offset));
                        }
                        var visible = Server.System<SharedInteractionSystem>().InRangeUnobstructed(marine, runner, 12f, CollisionGroup.Opaque);
                        if (sightTick < 0 && brain.FlankDestination is {} active && brain.LandedSlashes == 1)
                        {
                            if (oldLane != active)
                            {
                                oldLane = active;
                                initialLegs = brain.FlankRoute.Count;
                            }
                            if (!visible && !hiddenTurn)
                            {
                                xform.SetWorldRotation(marine, Angle.FromWorldVec(offset));
                                hiddenTurn = true;
                            }
                            else if (visible && initialLegs > 1 && brain.FlankRoute.Count <= (initialLegs + 1) / 2)
                            {
                                sightTick = i;
                                var mover = SEntMan.EnsureComponent<InputMoverComponent>(marine);
                                Server.System<SharedMoverController>().SetVelocityDirection((marine, mover), Direction.South, 0, true);
                            }
                            else
                                xform.SetWorldRotation(marine, Angle.FromWorldVec(Vector2.UnitX));
                        }
                        if (sightTick >= 0)
                        {
                            if (i - sightTick < 9 || tracking && visible)
                                xform.SetWorldRotation(marine, Angle.FromWorldVec(offset));
                            if (i - sightTick == 9)
                                Server.System<SharedMoverController>().SetVelocityDirection(
                                    (marine, SEntMan.GetComponent<InputMoverComponent>(marine)), Direction.South, 0, false);
                            if (tracking)
                            {
                                Assert.That(brain.LandedSlashes, Is.EqualTo(1));
                                if (brain.Decision == RunnerDecision.SeekingCover && abortTick < 0)
                                    abortTick = i;
                                if (abortTick < 0)
                                    return;
                                Assert.That(brain.Decision, Is.Not.EqualTo(RunnerDecision.Flanking), "Do not immediately retry the denied pass.");
                                success = i - abortTick >= 60 && brain.Decision == RunnerDecision.HoldingCover &&
                                    Server.System<CMURunnerCombatSystem>().CoverAt(xform.GetMapCoordinates(marine), xform.GetMapCoordinates(runner)) > 0;
                                return;
                            }
                            if (brain.FlankDestination is {} next)
                                Assert.That(xform.ToMapCoordinates(next).InRange(xform.ToMapCoordinates(oldLane!.Value), 2.5f), Is.True,
                                    "A brief turn may shift the launch point locally.");
                            if (brain.LandedSlashes == 1 && Server.System<CMURunnerCombatSystem>().CoverAt(
                                    xform.GetMapCoordinates(marine), xform.GetMapCoordinates(runner)) == 0)
                                exposedTicks++;
                            if (brain.LandedSlashes == 2)
                            {
                                Assert.That(i - sightTick, Is.LessThan(75), "Finish the pass within 2.5 seconds of the turn.");
                                Assert.That(exposedTicks, Is.LessThan(48), "Bound time in the marine's line of fire in every direction.");
                                Assert.That(xform.GetMoverCoordinates(marine).Y, Is.LessThan(16f));
                                success = true;
                            }
                        }
                        return;
                    }
                    if (flank)
                    {
                        if (brain.Decision == RunnerDecision.Flanking && brain.LandedSlashes == 1)
                        {
                            wideApproach |= MathF.Abs(offset.Y) > 4f;
                            Assert.That(offset.Length(), Is.GreaterThan(2.5f), "Do not cross melee range on the way around.");
                        }
                        if (brain.LandedSlashes > bearings.Count)
                        {
                            bearings.Add(brain.LastAttackBearing);
                            xform.SetWorldRotation(marine, Angle.FromWorldVec(offset));
                        }
                        if (bearings.Count == 3)
                        {
                            Assert.That(bearings[0].X, Is.GreaterThan(0.8f));
                            Assert.That(bearings[1].X, Is.LessThan(-0.6f));
                            Assert.That(Vector2.Dot(bearings[2], bearings[0]), Is.LessThan(0.85f));
                            Assert.That(Vector2.Dot(bearings[2], bearings[1]), Is.LessThan(0.55f));
                            Assert.That(wideApproach, Is.True);
                            success = true;
                        }
                        return;
                    }
                    if (brain.LandedSlashes > 0 && !reacted)
                    {
                        reacted = true;
                        slashTick = i;
                        distanceAtHit = offset.Length();
                        if (response is "turn" or "wounded")
                            xform.SetWorldRotation(marine, Angle.FromWorldVec(offset));
                        else if (response == "hit")
                            Hurt(10, marine);
                    }
                    if (response is "turn" or "wounded")
                    {
                        var position = xform.GetWorldPosition(runner);
                        // Exercise the retreat under a held angle. With a single turn the Runner
                        // can cross the marine's aim on the way out and earn a second slash.
                        if (response == "turn" && reacted && heldTicks == 0 && brain.LandedSlashes == 1 &&
                            Server.System<SharedInteractionSystem>().InRangeUnobstructed(marine, runner, 12f))
                            xform.SetWorldRotation(marine, Angle.FromWorldVec(offset));
                        if (brain.Decision == expected && brain.LandedSlashes == 1)
                        {
                            retreatObserved = true;
                            Assert.That(brain.DestinationHasCover, Is.True);
                            Assert.That(brain.DodgePoints, Is.Empty, "The nearby shelter is reachable directly.");
                        }
                        if (brain.Decision == RunnerDecision.HoldingCover)
                        {
                            if (heldTicks == 0)
                            {
                                Assert.That(brain.LandedSlashes, Is.EqualTo(1));
                                Assert.That(i - slashTick, Is.LessThan(65), "Reach shelter on the first pass without circling.");
                            }
                            heldTicks++;
                            Assert.That(SEntMan.HasComponent<NPCSteeringComponent>(runner), Is.False);
                            if (++consecutiveHeldTicks == 8)
                            {
                                settledPosition = position;
                                Assert.That(Server.System<CMURunnerCombatSystem>().CoverAt(
                                    xform.GetMapCoordinates(marine), xform.GetMapCoordinates(runner)), Is.Positive);
                            }
                            if (consecutiveHeldTicks > 8)
                                Assert.That(Vector2.Distance(position, settledPosition), Is.LessThan(0.2f));
                        }
                        else
                            consecutiveHeldTicks = 0;
                        success = retreatObserved && heldTicks >= 22 && brain.LandedSlashes >= 2;
                        return;
                    }
                    success = brain.Decision == expected && (response == "exposed"
                        ? brain.LandedSlashes >= 2
                        : brain.LandedSlashes == 1 && offset.Length() > distanceAtHit + 1f);
                });
            }
            Assert.That(leaped, Is.True, "The Runner should initiate the available leap against the exposed marine.");
            Assert.That(success, Is.True, $"Expected {expected} with the corresponding attack or movement. Last decision {previous}, ticks in cover {heldTicks}.");
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }

        void Hurt(int amount, EntityUid? source) => Server.System<DamageableSystem>().TryChangeDamage(runner,
            new DamageSpecifier { DamageDict = new() { ["Blunt"] = amount } }, ignoreResistances: true, origin: source);
    }
}

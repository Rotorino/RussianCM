using Content.Shared._RMC14.Xenonids.CriticalGrace;
using System.Numerics;
using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.Threats.Mobs.Xeno.Gambler;
using Content.Server.CMU14.Xenomorphs.Runner;
using Content.Server.NPC.Components;
using Content.Server.NPC.Systems;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Xenonids.Burrow;
using Content.Shared._RMC14.Xenonids.Collision;
using Content.Shared._RMC14.Xenonids.Construction.DeployedTraps;
using Content.Shared._RMC14.Xenonids.Energy;
using Content.Shared._RMC14.Xenonids.Heatshield;
using Content.Shared._RMC14.Xenonids.Hedgehog;
using Content.Shared._RMC14.Xenonids.Hive;
using Content.Shared._RMC14.Xenonids.Melee;
using Content.Shared._RMC14.Xenonids.Pheromones;
using Content.Shared._RMC14.Xenonids.Projectile.Spit.Charge;
using Content.Shared._RMC14.Xenonids.Walker;
using Content.Shared.CMU14.Threats.Mobs.Xeno.Caste.Warlock;
using Content.Shared.CMU14.Threats.Mobs.Xeno.Gambler;
using Robust.Shared.Prototypes;
using Content.Shared.Damage;
using Content.Shared.Damage.Systems;
using Content.Shared.DoAfter;
using Content.Shared.Mobs;
using Content.Shared.Mobs.Systems;
using Content.Shared.Movement.Components;
using Content.Shared.Movement.Systems;
using Content.Shared.Stunnable;
using Robust.Shared.Timing;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Map;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.Xenomorphs;

[TestFixture]
public sealed class CMUCasteCombatTest : GameTest
{
    [TestCase("CMUXenoCarrierNPC", "ActionXenoTackleAttempt")]
    [TestCase("CMUXenoCarrierEggsacNPC", "ActionXenoTackleAttempt")]
    [TestCase("CMUXenoDroneNPC", "ActionXenoTackleAttempt")]
    [TestCase("CMUXenoBurrowerNPC", "ActionXenoTremor")]
    [TestCase("CMUXenoDefenderNPC", "ActionXenoTailSweep")]
    [TestCase("CMUXenoDefenderSteelcrestNPC", "ActionXenoTailSlam")]
    [TestCase("CMUXenoCrusherNPC", "ActionXenoDefensiveShield")]
    [TestCase("CMUXenoCrusherChargerNPC", "ActionXenoStomp")]
    [TestCase("CMUXenoQueenNPC", "ActionXenoTailStab")]
    [TestCase("CMUXenoBoilerSapperNPC", "ActionXenoAcidShotgun")]
    [TestCase("CMUXenoSentinelNPC", "ActionXenoParalyzingSlash")]
    [TestCase("CMUXenoSentinelToxicNPC", "ActionXenoToxicSlash")]
    [TestCase("CMUXenoLurkerNPC", "ActionXenoPounce")]
    public async Task EngageAlignedMarinesWithoutProtection(string prototype, string opening)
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
            // Allow the navigation mesh to populate before spawning the encounter, as in Solaris Medical.
            await Pair.RunSeconds(1);
            await Server.WaitAssertion(() =>
            {
                xeno = SSpawnAtPosition(prototype, new EntityCoordinates(grid, 9.5f, 16.5f));
                var hive = SSpawnAtPosition("CMXenoHive", new EntityCoordinates(map, Vector2.Zero));
                Server.System<SharedXenoHiveSystem>().SetHive(xeno, hive);
                // Isolate the step against a standing target. A random
                // leg sever can put the marine down before contact, and
                // the collision system skips marines already on the ground.
                if (prototype == "CMUXenoQueenNPC")
                    SEntMan.GetComponent<XenoMeleeSeverComponent>(xeno).Chance = 0;
                if (opening == "ActionXenoToxicSlash")
                    Server.System<DamageableSystem>().TryChangeDamage(xeno,
                        new DamageSpecifier { DamageDict = new() { ["Blunt"] = 60 } }, ignoreResistances: true);
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 15.5f, 16.5f));
                partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 16.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(partner);
                SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).Target = lead;
            });
            await Pair.RunSeconds(0.5f);
            await Server.WaitAssertion(() =>
            {
                var transform = Server.System<SharedTransformSystem>();
                var position = transform.GetWorldPosition(xeno);
                var first = transform.GetWorldPosition(lead);
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                if (opening == "ActionXenoDefensiveShield")
                {
                    // Charge has a 1.2 s windup. The shield must already be active.
                    Assert.That(brain.AbilityUses.GetValueOrDefault(opening), Is.EqualTo(1));
                    Assert.That(SEntMan.HasComponent<ActiveDoAfterComponent>(xeno), Is.True);
                }
                else
                    Assert.That(Vector2.Distance(position, first), Is.LessThan(5), $"{brain.Decision} {brain.PlanReason}");
                Assert.That(brain.SupportingMarine, Is.EqualTo(partner));
                Assert.That(Server.System<CMURunnerCombatSystem>().CoverAt(
                    transform.GetMapCoordinates(partner), transform.GetMapCoordinates(xeno)), Is.Zero);
                if (opening == "ActionXenoPounce")
                {
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoTurnInvisible"), Is.EqualTo(1));
                    Assert.That(brain.AbilityUses.GetValueOrDefault(opening), Is.EqualTo(1));
                    Assert.That(SEntMan.HasComponent<StunnedComponent>(lead), Is.True);
                    Assert.That(SEntMan.HasComponent<StunnedComponent>(partner), Is.False);
                }
                if (opening == "ActionXenoToxicSlash")
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoToxicSpit"), Is.Positive);
                if (opening == "ActionXenoParalyzingSlash")
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoSlowingSpit"), Is.Positive);
                if (opening == "ActionXenoTremor")
                    Assert.That(brain.AbilityUses.GetValueOrDefault(opening), Is.Zero);
                if (opening == "ActionXenoAcidShotgun")
                {
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoDeployTraps"), Is.EqualTo(1));
                    Assert.That(brain.AbilityUses.GetValueOrDefault(opening), Is.Zero);
                }
            });
            await Pair.RunSeconds(1.5f);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                // The Crusher can turn on the partner after knocking the lead out of reach.
                if (opening == "ActionXenoDefensiveShield")
                    Assert.That(Server.System<DamageableSystem>().GetTotalDamage(lead).Float(), Is.Positive);
                else
                    Assert.That(brain.Target, Is.EqualTo(lead));
                Assert.That(brain.AbilityUses.GetValueOrDefault(opening), Is.Positive, brain.PlanReason);
                if (opening == "ActionXenoDefensiveShield")
                {
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoCharge"), Is.EqualTo(1));
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoCrusherSoak"), Is.Zero);
                }
                if (opening == "ActionXenoStomp")
                {
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoTailStab"), Is.Positive);
                    Assert.That(SEntMan.HasComponent<StunnedComponent>(partner), Is.True, brain.PlanReason);
                }
                if (prototype == "CMUXenoQueenNPC")
                {
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoScreech"), Is.Zero);
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoQueenSpit"), Is.Zero);
                }
                if (opening is "ActionXenoTailSweep" or "ActionXenoTailSlam")
                {
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoHeadbutt"), Is.EqualTo(1));
                    if (opening == "ActionXenoTailSweep")
                        Assert.That(SEntMan.HasComponent<StunnedComponent>(partner), Is.True, brain.PlanReason);
                    else
                        Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoSoak"), Is.EqualTo(1));
                }
                if (opening == "ActionXenoPounce")
                {
                    Assert.That(brain.LandedSlashes, Is.Positive, brain.PlanReason);
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoCripplingStrike"), Is.EqualTo(1));
                }
                if (opening == "ActionXenoParalyzingSlash")
                {
                    Assert.That(SEntMan.HasComponent<StunnedComponent>(lead), Is.True);
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoScatteredSpit"), Is.Zero);
                    Assert.That(brain.LandedSlashes, Is.Positive);
                }
                if (opening == "ActionXenoTremor")
                {
                    Assert.That(SEntMan.HasComponent<StunnedComponent>(lead), Is.True);
                    Assert.That(SEntMan.HasComponent<StunnedComponent>(partner), Is.True);
                    Assert.That(brain.LandedSlashes, Is.Positive);
                }
            });
            if (prototype == "CMUXenoQueenNPC")
            {
                // Contact can occur after the first tail hit. Check the
                // collision record even if the brief stun has worn off.
                await Pair.RunSeconds(1.5f);
                await Server.WaitAssertion(() =>
                    Assert.That(SEntMan.HasComponent<RecentlyStunnedByHostileXenoComponent>(lead), Is.True));
            }
            if (opening == "ActionXenoToxicSlash")
            {
                await Pair.RunSeconds(2);
                await Server.WaitAssertion(() =>
                {
                    var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                    Assert.That(brain.LandedSlashes, Is.GreaterThanOrEqualTo(3), brain.PlanReason);
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoDrainSting"), Is.Positive);
                });
            }
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase("CMUXenoLurkerNPC")]
    [TestCase("CMUXenoLesserDroneNPC")]
    [TestCase("CMUXenoReaperNPC")]
    [TestCase("CMUXenoBoilerSapperNPC", true)]
    public async Task StrikeAndSidestepWhenTheSecondMarineIsAlreadyInReach(string prototype, bool disarm = false)
    {
        EntityUid map = default, grid = default, xeno = default, survivor = default;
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
                xeno = SSpawnAtPosition(prototype, new EntityCoordinates(grid, 9.5f, 16.5f));
                var lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 8.5f, 16.5f));
                survivor = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 10.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(survivor);
                // This scenario starts after the one-second human injury grace has expired.
                SEntMan.RemoveComponent<CriticalGraceTimeComponent>(lead);
                Server.System<DamageableSystem>().TryChangeDamage(lead,
                    new DamageSpecifier { DamageDict = new() { ["Blunt"] = 220 } },
                    ignoreResistances: true, origin: xeno);
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                brain.DownedMarine = lead;
                brain.BrokePair = true;
                brain.Target = survivor;
            });
            await Pair.RunTicksSync(5);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.Target, Is.EqualTo(survivor));
                var tackles = brain.AbilityUses.GetValueOrDefault("ActionXenoTackleAttempt");
                if (disarm)
                    Assert.That(tackles, Is.Positive, brain.PlanReason);
                else
                {
                    Assert.That(brain.LandedSlashes, Is.Positive, brain.PlanReason);
                    Assert.That(tackles, Is.Zero);
                }
                Assert.That(Server.System<DamageableSystem>().GetTotalDamage(survivor).Float(), Is.Positive);
                var steering = SEntMan.GetComponent<NPCSteeringComponent>(xeno);
                Assert.That(steering.ImmediateContactStep, Is.True, brain.PlanReason);
                Assert.That(steering.PreviewCorridor, Is.True, brain.PlanReason);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase("CMUXenoBoilerSapperNPC")]
    [TestCase("CMUXenoDefenderHeatshieldNPC")]
    [TestCase("CMUXenoWarriorNPC")]
    [TestCase("CMUXenoCarrierNPC")]
    [TestCase("CMUXenoDroneNPC")]
    [TestCase("CMUXenoHivelordResinWhispererNPC")]
    [TestCase("CMUXenoDroneGamblerNPC")]
    [TestCase("CMUXenoSpitterNPC")]
    [TestCase("CMUXenoSpitterVenatorNPC")]
    [TestCase("CMUXenoBurrowerNPC")]
    [TestCase("CMUXenoBullNPC")]
    [TestCase("CMUXenoRavagerHedgehogNPC", 440)]
    [TestCase("CMUXenoWarriorNPC", 330)]
    [TestCase("CMUXenoBullNPC", 350)]
    [TestCase("CMUXenoSpitterVenatorNPC", 270)]
    [TestCase("CMUXenoDroneGamblerNPC", 275)]
    [TestCase("CMUXenoHivelordNPC", 360, 2.5f)]
    [TestCase("CMUXenoHivelordResinWhispererNPC", 360, 2.5f)]
    [TestCase("CMUXenoBoilerSapperNPC", 380, 2.5f)]
    [TestCase("CMUXenoPraetorianNPC")]
    public async Task CloseAtAnAngleAfterFirstDown(string prototype, int injury = 0, float gap = 4)
    {
        EntityUid map = default, grid = default, xeno = default, survivor = default;
        var transform = Server.System<SharedTransformSystem>();
        Vector2 start = default;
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
                xeno = SSpawnAtPosition(prototype, new EntityCoordinates(grid, 9.5f, 16.5f));
                start = transform.GetWorldPosition(xeno);
                var lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 11f, 16.5f));
                survivor = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 9.5f + gap, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(survivor);
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                brain.Target = lead;
                brain.SupportingMarine = survivor;
                brain.SupportPosition = transform.GetMapCoordinates(survivor);
                brain.SupportSeenUntil = Server.Resolve<IGameTiming>().CurTime + TimeSpan.FromSeconds(2);
                // Damage from the fallen marine should not make the last
                // four tiles look like another two-marine exchange.
                if (injury > 0)
                    Server.System<DamageableSystem>().TryChangeDamage(xeno,
                        new DamageSpecifier { DamageDict = new() { ["Blunt"] = injury } },
                        ignoreResistances: true, origin: lead);
                // This scenario starts after the one-second human injury grace has expired.
                SEntMan.RemoveComponent<CriticalGraceTimeComponent>(lead);
                Server.System<DamageableSystem>().TryChangeDamage(lead,
                    new DamageSpecifier { DamageDict = new() { ["Blunt"] = 220 } },
                    ignoreResistances: true, origin: xeno);
            });
            await Pair.RunTicksSync(5);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                var position = transform.GetWorldPosition(xeno);
                Assert.That(brain.Target, Is.EqualTo(survivor));
                Assert.That(brain.BrokePair, Is.True);
                Assert.That(brain.Disengaging, Is.False, brain.PlanReason);
                Assert.That(Vector2.Distance(position, transform.GetWorldPosition(survivor)), Is.LessThan(gap), brain.PlanReason);
                Assert.That(MathF.Abs(position.Y - start.Y), Is.GreaterThan(0.05f), brain.PlanReason);
                Assert.That(SEntMan.GetComponent<NPCSteeringComponent>(xeno).ImmediateContactStep, Is.True);
            });
            await Pair.RunSeconds(3);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.LandedSlashes > 0 || brain.AbilityUses.GetValueOrDefault("ActionXenoTackleAttempt") > 0 ||
                            Server.System<DamageableSystem>().GetTotalDamage(survivor).Float() > 0, Is.True, brain.PlanReason);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase("CMUXenoLesserDroneNPC", "ActionXenoTailStab")]
    [TestCase("CMUXenoSpitterAlchemistNPC", "ActionXenoTailInjection")]
    [TestCase("CMUXenoHivelordNPC")]
    [TestCase("CMUXenoHivelordResinWhispererNPC")]
    public async Task CloseAtAnAngleWhenBothMarinesCanFire(string prototype, string? tail = null)
    {
        EntityUid map = default, grid = default, xeno = default, lead = default, partner = default;
        var transform = Server.System<SharedTransformSystem>();
        Vector2 start = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
            });
            // Allow Solaris navigation polygons to build before the first combat step.
            await Pair.RunSeconds(1);
            await Server.WaitAssertion(() =>
            {
                xeno = SSpawnAtPosition(prototype, new EntityCoordinates(grid, 9.5f, 16.5f));
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 15.5f, 16.5f));
                partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 16.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(partner);
                SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).Target = lead;
                start = transform.GetWorldPosition(xeno);
            });
            await Pair.RunTicksSync(5);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                var position = transform.GetWorldPosition(xeno);
                Assert.That(brain.SupportingMarine, Is.EqualTo(partner), brain.PlanReason);
                Assert.That(MathF.Abs(position.Y - start.Y), Is.GreaterThan(0.1f), brain.PlanReason);
                Assert.That(Vector2.Distance(position, transform.GetWorldPosition(lead)), Is.LessThan(6f), brain.PlanReason);
            });
            if (tail == null)
                return;

            await Pair.RunSeconds(3);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                var gap = Vector2.Distance(transform.GetWorldPosition(xeno), transform.GetWorldPosition(lead));
                Assert.That(brain.LandedSlashes, Is.Positive,
                    $"{brain.PlanReason}, gap {gap:F2}, tail uses {brain.AbilityUses.GetValueOrDefault(tail)}");
                Assert.That(brain.AbilityUses.GetValueOrDefault(tail), Is.Positive, brain.PlanReason);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoTackleAttempt"), Is.Zero, brain.PlanReason);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoProduceChemical"), Is.Zero);
                // Remove the covering threat and check the choice of
                // counter against a still-healthy second marine.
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
                Assert.That(brain.Target, Is.EqualTo(partner), brain.PlanReason);
                Assert.That(brain.DownedMarine, Is.EqualTo(lead));
                var disarmed = brain.AbilityUses.GetValueOrDefault("ActionXenoTackleAttempt") > 0;
                Assert.That(disarmed, Is.EqualTo(tail == "ActionXenoTailInjection"), brain.PlanReason);
                if (!disarmed)
                    Assert.That(Server.System<DamageableSystem>().GetTotalDamage(partner).Float(), Is.Positive);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [Test]
    public async Task HivelordUsesResinWalkerDuringTheApproachAndTurnsItOffAfterContact()
    {
        EntityUid map = default, xeno = default, lead = default, partner = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                var grid = insert!.Value.Owner;
                var start = new EntityCoordinates(grid, 12.5f, 16.5f);
                SSpawnAtPosition("XenoWeedsSource", start);
                xeno = SSpawnAtPosition("CMUXenoHivelordNPC", start);
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 15f, 16.5f));
                partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 16.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(partner);
                SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).Target = lead;
            });
            await Pair.RunTicksSync(6);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoResinWalker"), Is.EqualTo(1), brain.PlanReason);
                Assert.That(SEntMan.GetComponent<CMUCasteCombatComponent>(xeno).StartedResinWalker, Is.True);
                Assert.That(SEntMan.GetComponent<XenoResinWalkerComponent>(xeno).Active, Is.True);
                SEntMan.DeleteEntity(lead);
                SEntMan.DeleteEntity(partner);
            });
            await Pair.RunSeconds(2);
            await Server.WaitAssertion(() =>
            {
                Assert.That(SEntMan.GetComponent<XenoResinWalkerComponent>(xeno).Active, Is.False);
                Assert.That(SEntMan.GetComponent<CMUCasteCombatComponent>(xeno).StartedResinWalker, Is.False);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [Test]
    public async Task BoilerStepsAcrossTheSurvivorWhileKeepingTheShroudInReach()
    {
        EntityUid map = default, grid = default, boiler = default, marine = default;
        var transform = Server.System<SharedTransformSystem>();
        Vector2 origin = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
            });
            // Allow Solaris navigation polygons to build before the first combat step.
            await Pair.RunSeconds(1);
            await Server.WaitAssertion(() =>
            {
                boiler = SSpawnAtPosition("CMUXenoBoilerNPC", new EntityCoordinates(grid, 12.5f, 16.5f));
                marine = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 13.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(marine);
                origin = transform.GetWorldPosition(boiler);
                for (var y = 15; y <= 17; y++)
                    SSpawnAtPosition("RMCSmokeAcidShroud", new EntityCoordinates(grid, 12.5f, y + 0.5f));
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(boiler);
                brain.Target = marine;
                brain.BrokePair = true;
                brain.AbilityUses["ActionXenoAcidShroud"] = 1;
            });
            await Pair.RunTicksSync(5);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(boiler);
                var step = transform.GetWorldPosition(boiler) - origin;
                Assert.That(MathF.Abs(step.Y), Is.GreaterThan(0.1f), brain.PlanReason);
                Assert.That(step.Length(), Is.LessThan(1f), brain.PlanReason);
                Assert.That(brain.LandedSlashes, Is.Positive, brain.PlanReason);
                Assert.That(transform.GetMapCoordinates(boiler).InRange(transform.GetMapCoordinates(marine), 1.6f),
                    Is.True, brain.PlanReason);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [Test]
    public async Task BoilerFollowsTheSprayIntoContactWhileBothMarinesAreDown()
    {
        EntityUid map = default, boiler = default, lead = default, partner = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                var grid = insert!.Value.Owner;
                boiler = SSpawnAtPosition("CMUXenoBoilerNPC", new EntityCoordinates(grid, 9.5f, 16.5f));
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 13.5f, 16.5f));
                partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 14.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(partner);
                SEntMan.GetComponent<CMURunnerCombatComponent>(boiler).Target = lead;
            });
            await Pair.RunSeconds(2);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(boiler);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoSprayAcidBoiler"), Is.EqualTo(1));
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoAcidShroud"), Is.EqualTo(1), brain.PlanReason);
                Assert.That(SEntMan.HasComponent<StunnedComponent>(lead), Is.True);
                Assert.That(SEntMan.HasComponent<StunnedComponent>(partner), Is.True);
                var transform = Server.System<SharedTransformSystem>();
                Assert.That(transform.GetMapCoordinates(boiler).InRange(transform.GetMapCoordinates(lead), 1.6f),
                    Is.True, brain.PlanReason);
                Assert.That(brain.LandedSlashes + brain.AbilityUses.GetValueOrDefault("ActionXenoTailStabBoiler"),
                    Is.Positive, brain.PlanReason);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [Test]
    public async Task GamblerSpendsTheRolledAttackOnce()
    {
        EntityUid map = default, xeno = default, grid = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
                xeno = SSpawnAtPosition("CMUXenoDroneGamblerNPC", new EntityCoordinates(grid, 9.5f, 16.5f));
                // Fix the result of the spin. The game still grants the actual
                // action and its component, then consumes the grant on use.
                var gambler = SEntMan.GetComponent<CMUXenoGamblerComponent>(xeno);
                var pool = Server.Resolve<IPrototypeManager>().Index(gambler.Pool);
                var tier = pool.Tiers.FindIndex(t => t.Rewards.Exists(r => r.Action.Id == "ActionXenoBoneChips"));
                Assert.That(tier, Is.GreaterThanOrEqualTo(0));
                var reward = pool.Tiers[tier].Rewards.FindIndex(r => r.Action.Id == "ActionXenoBoneChips");
                SEntMan.EnsureComponent<CMUXenoGambleStateComponent>(xeno);
                gambler.SpinRolls.Add(new CMUXenoGambleRoll { Tier = tier, Reward = reward });
                gambler.SpinStart = Server.Resolve<IGameTiming>().CurTime - TimeSpan.FromSeconds(20);
            });
            await Pair.RunTicksSync(3);
            await Server.WaitAssertion(() =>
            {
                Assert.That(SEntMan.GetComponent<CMUXenoGambleStateComponent>(xeno).Grants, Has.Count.EqualTo(1));
                var lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 13.5f, 16.5f));
                var partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 15.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(partner);
                SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).Target = lead;
            });
            await Pair.RunSeconds(2);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoBoneChips"), Is.EqualTo(1), brain.PlanReason);
                Assert.That(SEntMan.GetComponent<CMUXenoGambleStateComponent>(xeno).Grants, Is.Empty);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase(false)]
    [TestCase(true)]
    public async Task VenatorCoatsTheLeadBeforeTheBlobHits(bool acidCanFinish)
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
                xeno = SSpawnAtPosition("CMUXenoSpitterVenatorNPC", new EntityCoordinates(grid, 9.5f, 16.5f));
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 15.5f, 16.5f));
                partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 16.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(partner);
                SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).Target = lead;
            });
            await Pair.RunSeconds(1);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoVenatorCorrosiveSpit"), Is.EqualTo(1));
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoVenatorAcidBlob"), Is.Zero);
                Assert.That(SEntMan.GetComponent<UserAcidedComponent>(lead).Combo, Is.False);
            });
            await Pair.RunSeconds(2);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoVenatorAcidBlob"), Is.EqualTo(1), brain.PlanReason);
                Assert.That(SEntMan.GetComponent<UserAcidedComponent>(lead).Combo, Is.True);

                // Keep the actual upgraded coating. Arrange a close partner
                // on the other side while the lead is still standing.
                var transform = Server.System<SharedTransformSystem>();
                transform.SetCoordinates(xeno, new EntityCoordinates(grid, 10.5f, 16.5f));
                transform.SetCoordinates(lead, new EntityCoordinates(grid, 11.8f, 16.5f));
                transform.SetCoordinates(partner, new EntityCoordinates(grid, 8.2f, 16.5f));
                if (acidCanFinish)
                {
                    var damage = Server.System<DamageableSystem>();
                    Assert.That(Server.System<MobThresholdSystem>().TryGetThresholdForState(lead, MobState.Critical, out var limit), Is.True);
                    var extra = (int) (limit!.Value.Float() - damage.GetTotalDamage(lead).Float()) - 6;
                    damage.TryChangeDamage(lead, new DamageSpecifier { DamageDict = new() { ["Blunt"] = extra } },
                        ignoreResistances: true, origin: xeno);
                }
                brain.NextThink = Server.Resolve<IGameTiming>().CurTime;
                brain.NextPositionReview = default;
            });
            await Pair.RunTicksSync(1);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.Target, Is.EqualTo(lead));
                Assert.That(brain.SupportingMarine, Is.EqualTo(partner));
                Assert.That(brain.BrokePair, Is.False);
                Assert.That(brain.Decision, Is.EqualTo(acidCanFinish
                    ? RunnerDecision.ClosingToStrike
                    : RunnerDecision.Pressing), brain.PlanReason);
                Assert.That(brain.CombatPosition, Is.Not.Null, brain.PlanReason);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase(8f, true, true)]
    [TestCase(8f, false, false)]
    [TestCase(6f, true, false)]
    [TestCase(6f, false, false)]
    // Without a fresh tackle, wait for both marines to be disabled.
    [TestCase(0.25f, false, false, 4)]
    [TestCase(0.25f, true, true, 4)]
    [TestCase(1.5f, true, false, 4)]
    [TestCase(0.25f, true, false, 1)]
    [TestCase(1f, false, true, 4, true)]
    [TestCase(1f, false, false, 1, true)]
    [TestCase(1f, false, true, 4, false, true)]
    [TestCase(1f, false, false, 2, false, true)]
    [TestCase(1.75f, false, false, 4, false, true)]
    public async Task HeatshieldNeedsTimeToIgnite(float distance, bool partnerStunned,
        bool ignite, int stunSeconds = 0, bool partnerDown = false, bool freshTackle = false)
    {
        EntityUid map = default, xeno = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                var grid = insert!.Value.Owner;
                xeno = SSpawnAtPosition("CMUXenoDefenderHeatshieldNPC", new EntityCoordinates(grid, 9.5f, 16.5f));
                var lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 9.5f + distance, 16.5f));
                var other = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 10.5f + distance, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(other);
                if (partnerStunned)
                    Assert.That(Server.System<SharedStunSystem>().TryParalyze(other, TimeSpan.FromSeconds(4), true), Is.True);
                if (stunSeconds > 0)
                    Assert.That(Server.System<SharedStunSystem>().TryParalyze(lead,
                        TimeSpan.FromSeconds(stunSeconds), true), Is.True);
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                brain.Target = lead;
                if (partnerDown)
                {
                    // This scenario starts after the one-second human injury grace has expired.
                    SEntMan.RemoveComponent<CriticalGraceTimeComponent>(other);
                    Server.System<DamageableSystem>().TryChangeDamage(other,
                        new DamageSpecifier { DamageDict = new() { ["Blunt"] = 220 } },
                        ignoreResistances: true, origin: xeno);
                    brain.DownedMarine = other;
                    brain.BrokePair = true;
                }
                if (partnerDown || freshTackle)
                {
                    brain.TackleTarget = lead;
                    brain.TackleUntil = Server.Resolve<IGameTiming>().CurTime +
                                        TimeSpan.FromSeconds(freshTackle ? 2 : stunSeconds);
                }
            });
            await Pair.RunTicksSync(3);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.SupportingMarine.HasValue, Is.EqualTo(!partnerDown));
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoSelfImmolate"), Is.EqualTo(ignite ? 1 : 0),
                    $"{brain.Decision} {brain.PlanReason} with {brain.LandedSlashes} swipes");
                if (ignite)
                {
                    Assert.That(SEntMan.GetComponent<XenoHeatshieldComponent>(xeno).Absorbing, Is.False);
                    Assert.That(SEntMan.HasComponent<ActiveDoAfterComponent>(xeno), Is.True);
                }
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [Test]
    public async Task HedgehogReservesShardsForShieldDuringCrossfire()
    {
        EntityUid map = default, xeno = default;
        var energy = Server.System<XenoEnergySystem>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                var grid = insert!.Value.Owner;
                xeno = SSpawnAtPosition("CMUXenoRavagerHedgehogNPC", new EntityCoordinates(grid, 12.5f, 16.5f));
                Assert.That(SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).Decision,
                    Is.EqualTo(RunnerDecision.Assessing));
                var first = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 14.5f, 16.5f));
                var other = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 9.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(first);
                SEntMan.EnsureComponent<MarineComponent>(other);
                SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).Target = first;
                // Enough for either offensive shard action but not the shield.
                energy.AddEnergy((xeno, SEntMan.GetComponent<XenoEnergyComponent>(xeno)), 80, false);
            });
            await Pair.RunTicksSync(6);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.SupportingMarine, Is.Not.Null);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoSpikeShed"), Is.Zero);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoFireSpikes"), Is.Zero);
                var cost = SEntMan.GetComponent<XenoSpikeShieldComponent>(xeno).ShardCost;
                var pool = SEntMan.GetComponent<XenoEnergyComponent>(xeno);
                Assert.That(pool.Current, Is.LessThan(cost));
                energy.AddEnergy((xeno, pool), cost - pool.Current, false);
                brain.NextThink = Server.Resolve<IGameTiming>().CurTime;
            });
            await Pair.RunTicksSync(3);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoSpikeShield"), Is.EqualTo(1));
                Assert.That(SEntMan.GetComponent<XenoSpikeShieldComponent>(xeno).ShieldExpireAt,
                    Is.GreaterThan(Server.Resolve<IGameTiming>().CurTime));
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase("CMUXenoPraetorianNPC", true)]
    [TestCase("CMUXenoBoilerSapperNPC", true)]
    [TestCase("CMUXenoBoilerSapperNPC", false)]
    public async Task RangedOpeningRespondsToTheLeadsApproach(string caste, bool approaching)
    {
        EntityUid map = default, grid = default, xeno = default, lead = default;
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
                xeno = SSpawnAtPosition(caste, new EntityCoordinates(grid, 9.5f, 16.5f));
                var hive = SSpawnAtPosition("CMXenoHive", new EntityCoordinates(map, Vector2.Zero));
                Server.System<SharedXenoHiveSystem>().SetHive(xeno, hive);
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 15.5f, 16.5f));
                var partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 16.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(partner);
                SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).Target = lead;
                if (approaching)
                {
                    var mover = SEntMan.EnsureComponent<InputMoverComponent>(lead);
                    Server.System<SharedMoverController>().SetVelocityDirection((lead, mover), Direction.West, 0, true);
                }
            });
            await Pair.RunSeconds(0.5f);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.SupportingMarine, Is.Not.Null, brain.PlanReason);
                if (caste == "CMUXenoPraetorianNPC")
                {
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoAcidBallStarted"), Is.Zero);
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoSpitPraetorian"), Is.EqualTo(1));
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoSprayAcidPraetorian"), Is.EqualTo(1));
                    Assert.That(brain.Decision, Is.EqualTo(RunnerDecision.Pressing));
                    Assert.That(Server.System<DamageableSystem>().GetTotalDamage(lead).Float(), Is.Positive);
                    return;
                }
                var kit = SEntMan.GetComponent<CMUCasteCombatComponent>(xeno);
                Assert.That(kit.SnarePoint, Is.Not.Null);
                Assert.That(SEntMan.HasComponent<XenoCaughtInTrapComponent>(lead), Is.False);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoAcidMine"), Is.EqualTo(approaching ? 1 : 0), brain.PlanReason);
                if (approaching)
                    Assert.That(kit.MineTarget, Is.EqualTo(lead));
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase(false)]
    [TestCase(true)]
    public async Task SapperLeavesEarlyOnlyWhenItsMineCanFinishTheFocus(bool mineOnLead)
    {
        EntityUid map = default, grid = default, sapper = default, lead = default, partner = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
            });
            // Escape planning needs the same populated navigation mesh as the review.
            await Pair.RunSeconds(1);
            await Server.WaitAssertion(() =>
            {
                sapper = SSpawnAtPosition("CMUXenoBoilerSapperNPC", new EntityCoordinates(grid, 9.5f, 16.5f));
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 12.5f, 16.5f));
                partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 15.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(partner);
                SEntMan.GetComponent<CMURunnerCombatComponent>(sapper).Target = lead;
                Server.System<DamageableSystem>().TryChangeDamage(lead,
                    new DamageSpecifier { DamageDict = new() { ["Blunt"] = 148 } }, ignoreResistances: true);
                // Model a snare that has just closed. The delayed blast, its
                // damage multiplier and cooldown all come from the native action.
                SEntMan.EnsureComponent<XenoCaughtInTrapComponent>(mineOnLead ? lead : partner).ExpireTime =
                    Server.Resolve<IGameTiming>().CurTime + TimeSpan.FromSeconds(1.75);
            });
            await Pair.RunTicksSync(5);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(sapper);
                Assert.That(brain.Target, Is.EqualTo(lead));
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoAcidMine"), Is.EqualTo(1));
                var kit = SEntMan.GetComponent<CMUCasteCombatComponent>(sapper);
                Assert.That(kit.HoldUntil, Is.GreaterThan(Server.Resolve<IGameTiming>().CurTime + TimeSpan.FromSeconds(1.35)));
                Assert.That(Server.System<DamageableSystem>().GetTotalDamage(partner).Float(), Is.Zero);
                Assert.That(kit.MineTarget, Is.EqualTo(mineOnLead ? lead : partner));
                Assert.That(kit.BlastAt, Is.GreaterThan(Server.Resolve<IGameTiming>().CurTime));
                if (mineOnLead)
                {
                    Assert.That(brain.Exchange, Is.EqualTo(ExchangeDecision.Withdraw), brain.PlanReason);
                    Assert.That(brain.EscapePoint, Is.Not.Null);
                    Assert.That(Server.System<MobStateSystem>().IsAlive(lead), Is.True);
                }
                else
                    Assert.That(brain.Exchange, Is.Not.EqualTo(ExchangeDecision.Withdraw), brain.PlanReason);
            });
            await Pair.RunSeconds(2);
            await Server.WaitAssertion(() =>
            {
                if (mineOnLead)
                    Assert.That(Server.System<MobStateSystem>().IsAlive(lead), Is.False);
                else
                    Assert.That(Server.System<DamageableSystem>().GetTotalDamage(partner).Float(), Is.GreaterThan(45));
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(sapper);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoAcidMine"), Is.EqualTo(1));
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [Test]
    public async Task WarlockRaisesOneShieldFacingBothPursuers()
    {
        EntityUid map = default, warlock = default, lead = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                var grid = insert!.Value.Owner;
                warlock = SSpawnAtPosition("CMUXenoWarlockNPC", new EntityCoordinates(grid, 9.5f, 16.5f));
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 15.5f, 16.5f));
                var partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 16.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(partner);
                SEntMan.GetComponent<CMURunnerCombatComponent>(warlock).Target = lead;
            });
            await Pair.RunTicksSync(12);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(warlock);
                var caster = SEntMan.GetComponent<CMUXenoWarlockComponent>(warlock);
                Assert.That(brain.AbilityUses.GetValueOrDefault("CMUActionXenoPsychicShield"), Is.EqualTo(1));
                Assert.That(caster.PsychicShieldSegments, Has.Count.EqualTo(1));
                var transform = Server.System<SharedTransformSystem>();
                var pos = transform.GetWorldPosition(warlock);
                var enemy = transform.GetWorldPosition(lead);
                var barrier = transform.GetWorldPosition(caster.PsychicShieldSegments[0]);
                Assert.That(CMURunnerCombatSystem.InterceptsLane(enemy, pos, barrier), Is.True);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [Test]
    public async Task DroneStartsFrenzyOnceAndReleasesItWhenCombatEnds()
    {
        EntityUid map = default, drone = default, first = default, second = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                var grid = insert!.Value.Owner;
                drone = SSpawnAtPosition("CMUXenoDroneNPC", new EntityCoordinates(grid, 12.5f, 16.5f));
                first = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 13.5f, 16.5f));
                second = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 14.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(first);
                SEntMan.EnsureComponent<MarineComponent>(second);
                SEntMan.GetComponent<CMURunnerCombatComponent>(drone).Target = first;
            });
            await Pair.RunTicksSync(12);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(drone);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoFrenzyPheromones"), Is.EqualTo(1));
                Assert.That(SEntMan.HasComponent<XenoActivePheromonesComponent>(drone), Is.True);
                Assert.That(Server.System<SharedXenoPheromonesSystem>().TryStartFrenzy(drone), Is.False);
                SEntMan.DeleteEntity(first);
                SEntMan.DeleteEntity(second);
            });
            await Pair.RunTicksSync(12);
            await Server.WaitAssertion(() =>
                Assert.That(SEntMan.HasComponent<XenoActivePheromonesComponent>(drone), Is.False));
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase(3f, 0f, true)]
    [TestCase(3f, 0.3f, true)]
    [TestCase(3f, 0.5f, false)]
    [TestCase(-1f, 0f, false)]
    [TestCase(7f, 0f, false)]
    public void DetectTeammateOnShotPath(float along, float lateral, bool aligned)
    {
        var heading = Vector2.Normalize(new Vector2(3, 4));
        var side = new Vector2(-heading.Y, heading.X);
        var shooter = new Vector2(12, 7);
        var partner = shooter + heading * along + side * lateral;
        Assert.That(CMURunnerCombatSystem.InterceptsLane(shooter, shooter + heading * 6, partner), Is.EqualTo(aligned));
    }

    [TestCase(false, false, false, ExchangeDecision.Withdraw)]
    [TestCase(true, false, false, ExchangeDecision.Finish)]
    [TestCase(false, true, false, ExchangeDecision.Continue)]
    [TestCase(true, false, true, ExchangeDecision.Finish)]
    public async Task ReevaluateAnActiveTrade(bool nearFinish, bool chipDamage, bool crossfire, ExchangeDecision expected)
    {
        EntityUid map = default, grid = default, marine = default, xeno = default;
        var damage = Server.System<DamageableSystem>();
        var timing = Server.Resolve<IGameTiming>();
        var combat = Server.System<CMURunnerCombatSystem>();
        ExchangeDecision? decisionAtHit = null;
        void ObserveStrike(EntityUid source, EntityUid victim, float amount)
        {
            if (source == xeno && victim == marine && amount > 0)
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(source);
                if (!crossfire || brain.SupportingMarine != null)
                    decisionAtHit ??= brain.Exchange;
            }
        }
        void Hurt(EntityUid owner, int amount, EntityUid? source = null) =>
            damage.TryChangeDamage(owner, new DamageSpecifier { DamageDict = new() { ["Blunt"] = amount } },
                ignoreResistances: true, origin: source);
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
                xeno = SSpawnAtPosition(crossfire ? "CMUXenoBurrowerNPC" : "CMUXenoWarriorNPC",
                    new EntityCoordinates(grid, 12.5f, 16.5f));
                marine = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 13.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(marine);
                if (crossfire)
                {
                    var partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 9.5f, 16.5f));
                    SEntMan.EnsureComponent<MarineComponent>(partner);
                }
                var thresholds = Server.System<MobThresholdSystem>();
                Assert.That(thresholds.TryGetThresholdForState(xeno, MobState.Critical, out var ownLimit), Is.True);
                Hurt(xeno, (int) ownLimit!.Value.Float() - 76);
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                brain.Target = marine;
                brain.Decision = RunnerDecision.Pressing;
                brain.NextThink = timing.CurTime + TimeSpan.FromSeconds(5);
                Hurt(xeno, chipDamage ? 1 : 25, marine);
            });
            await Pair.RunTicksSync(12);
            await Server.WaitAssertion(() =>
            {
                // Acid blood can splash the adjacent marine during setup. Resolve that
                // before setting the target six damage from critical for the next slash.
                Hurt(xeno, chipDamage ? 1 : 25, marine);
                if (nearFinish)
                {
                    Assert.That(Server.System<MobThresholdSystem>().TryGetThresholdForState(marine, MobState.Critical, out var limit), Is.True);
                    Hurt(marine, (int) (limit!.Value.Float() - damage.GetTotalDamage(marine).Float()) - 6);
                    Assert.That(Server.System<MobStateSystem>().IsAlive(marine), Is.True);
                }
                SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).NextThink = timing.CurTime;
                if (nearFinish) combat.MarineDamaged += ObserveStrike;
            });
            await Pair.RunTicksSync(1);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                // A lethal slash can clear the target on the very next physics tick.
                // Check the decision that produced the hit, before the search state resets it.
                Assert.That(nearFinish ? decisionAtHit : brain.Exchange, Is.EqualTo(expected),
                    $"survival {brain.SurvivalSeconds}, finish {brain.FinishSeconds}, decision {brain.Decision}, target {brain.Target}, incoming {brain.IncomingHits.Count}, marine damage {damage.GetTotalDamage(marine)}");
                if (expected == ExchangeDecision.Withdraw)
                    Assert.That(brain.EscapePoint, Is.Not.Null);
                if (nearFinish)
                {
                    Assert.That(brain.LandedSlashes, Is.Positive);
                    Assert.That(Server.System<MobStateSystem>().IsAlive(marine), Is.False);
                }
            });
        }
        finally
        {
            await Server.WaitPost(() => combat.MarineDamaged -= ObserveStrike);
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase(false)]
    [TestCase(true)]
    public async Task RememberASecondMarineDuringContact(bool losePrimary)
    {
        EntityUid map = default, xeno = default, first = default, second = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                var grid = insert!.Value.Owner;
                xeno = SSpawnAtPosition("CMUXenoSentinelToxicNPC", new EntityCoordinates(grid, 9.5f, 16.5f));
                first = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 13.5f, 16.5f));
                second = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 14.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(first);
                SEntMan.EnsureComponent<MarineComponent>(second);
                SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).Target = first;
            });
            await Pair.RunTicksSync(3);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.SupportingMarine, Is.EqualTo(second));
                if (losePrimary)
                {
                    Server.System<DamageableSystem>().TryChangeDamage(xeno,
                        new DamageSpecifier { DamageDict = new() { ["Piercing"] = 10 } }, ignoreResistances: true, origin: second);
                    SEntMan.DeleteEntity(first);
                }
                else
                    SEntMan.DeleteEntity(second);
            });
            await Pair.RunTicksSync(10);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.SupportingMarine, Is.Null);
                if (losePrimary)
                {
                    Assert.That(brain.Target, Is.EqualTo(second));
                    Assert.That(brain.IncomingHits, Is.Not.Empty);
                }
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase("CMUXenoRavagerBerserkerNPC")]
    [TestCase("CMUXenoSentinelToxicNPC")]
    [TestCase("CMUXenoSpitterAlchemistNPC")]
    [TestCase("CMUXenoReaperNPC")]
    public async Task BuildResourcesWithClawsDuringCloseContact(string caste)
    {
        EntityUid map = default, xeno = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                var grid = insert!.Value.Owner;
                xeno = SSpawnAtPosition(caste, new EntityCoordinates(grid, 12.5f, 16.5f));
                var first = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 13.5f, 16.5f));
                var second = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 16.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(first);
                SEntMan.EnsureComponent<MarineComponent>(second);
                SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).Target = first;
            });
            // The native 1.25 s rage gain interval caps this opening at three stacks.
            await Pair.RunSeconds(3);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.LandedSlashes, Is.Positive);
                switch (caste)
                {
                    case "CMUXenoReaperNPC":
                        Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoRapture"), Is.EqualTo(1));
                        Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoReaperRedGas"), Is.Zero);
                        break;
                    case "CMUXenoSentinelToxicNPC":
                        Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoToxicSlash"), Is.EqualTo(1));
                        break;
                    case "CMUXenoSpitterAlchemistNPC":
                        Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoProduceChemical"), Is.Zero);
                        Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoTailInjection"), Is.Positive);
                        break;
                    case "CMUXenoRavagerBerserkerNPC":
                        Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoEviscerate"), Is.Zero);
                        Assert.That(brain.LandedSlashes, Is.GreaterThanOrEqualTo(2));
                        Assert.That(Server.System<Content.Shared._RMC14.Xenonids.Rage.XenoRageSystem>().GetRage(xeno),
                            Is.Positive);
                        break;
                }
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [Test]
    public async Task WoundedBurrowerSurfacesBeyondTheFirstCorner()
    {
        EntityUid map = default, burrower = default;
        EntityCoordinates start = default, exit = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                var grid = insert!.Value.Owner;
                start = new EntityCoordinates(grid, 9.5f, 16.5f);
                SSpawnAtPosition("CMWallSolaris", new EntityCoordinates(grid, 11.5f, 16.5f));
            });
            await Pair.RunSeconds(2);
            await Server.WaitAssertion(() =>
            {
                var grid = start.EntityId;
                burrower = SSpawnAtPosition("CMUXenoBurrowerNPC", start);
                var first = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 10.5f, 16.5f));
                var second = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 13.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(first);
                SEntMan.EnsureComponent<MarineComponent>(second);
                var damage = Server.System<DamageableSystem>();
                damage.TryChangeDamage(burrower, new DamageSpecifier { DamageDict = new() { ["Blunt"] = 350 } },
                    ignoreResistances: true, origin: second);
                // This scenario starts after the one-second human injury grace has expired.
                SEntMan.RemoveComponent<CriticalGraceTimeComponent>(first);
                damage.TryChangeDamage(first, new DamageSpecifier { DamageDict = new() { ["Blunt"] = 220 } },
                    ignoreResistances: true, origin: burrower);
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(burrower);
                brain.Target = first;
                brain.SupportingMarine = second;
                brain.SupportPosition = Server.System<SharedTransformSystem>().GetMapCoordinates(second);
                brain.SupportSeenUntil = Server.Resolve<IGameTiming>().CurTime + TimeSpan.FromSeconds(2);
            });
            // The stationary dig and the tunnel are separate native DoAfters.
            // Sample after the dig, before even the shortest selected tunnel ends.
            await Pair.RunSeconds(3);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(burrower);
                var state = SEntMan.GetComponent<XenoBurrowComponent>(burrower);
                Assert.That(state.Active, Is.True, brain.PlanReason);
                Assert.That(state.Tunneling, Is.True, brain.PlanReason);
                Assert.That(brain.TunnelExit, Is.Not.Null);
                exit = brain.TunnelExit!.Value;
                Assert.That(Vector2.Distance(start.Position, exit.Position), Is.InRange(3f, 8f));
                var transform = Server.System<SharedTransformSystem>();
                Assert.That(Server.System<CMURunnerCombatSystem>().CoverAt(transform.ToMapCoordinates(start),
                    transform.ToMapCoordinates(exit)), Is.EqualTo(3));
            });
            await Pair.RunSeconds(8);
            await Server.WaitAssertion(() =>
            {
                Assert.That(SEntMan.GetComponent<XenoBurrowComponent>(burrower).Active, Is.False);
                Assert.That(SEntMan.GetComponent<TransformComponent>(burrower).Anchored, Is.False);
                Assert.That(SEntMan.GetComponent<CMURunnerCombatComponent>(burrower).TunnelExit, Is.Null);
                var transform = Server.System<SharedTransformSystem>();
                Assert.That(transform.GetMapCoordinates(burrower).InRange(transform.ToMapCoordinates(exit), 0.75f), Is.True);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [Test]
    public Task WoundedHedgehogLeavesAnExposedPosition() =>
        CheckExposedResponse("CMUXenoRavagerHedgehogNPC", 390, false);

    [Test]
    public Task WoundedVenatorFiresWhileBreakingContact() =>
        CheckExposedResponse("CMUXenoSpitterVenatorNPC", 300, true);

    private async Task CheckExposedResponse(string prototype, int injury, bool expectSpit)
    {
        EntityUid map = default, xeno = default, lead = default, partner = default;
        var timing = Server.Resolve<IGameTiming>();
        var transform = Server.System<SharedTransformSystem>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                var grid = insert!.Value.Owner;
                xeno = SSpawnAtPosition(prototype, new EntityCoordinates(grid, 9.5f, 16.5f));
                var hive = SSpawnAtPosition("CMXenoHive", new EntityCoordinates(map, Vector2.Zero));
                Server.System<SharedXenoHiveSystem>().SetHive(xeno, hive);
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 10.3f, 16.5f));
                partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 15.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(partner);
                var damage = Server.System<DamageableSystem>();
                damage.TryChangeDamage(xeno, new DamageSpecifier { DamageDict = new() { ["Blunt"] = injury } },
                    ignoreResistances: true, origin: partner);
                // This scenario starts after the one-second human injury grace has expired.
                SEntMan.RemoveComponent<CriticalGraceTimeComponent>(lead);
                damage.TryChangeDamage(lead, new DamageSpecifier { DamageDict = new() { ["Blunt"] = 220 } },
                    ignoreResistances: true, origin: xeno);
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                brain.Target = lead;
                brain.SupportingMarine = partner;
                brain.SupportPosition = transform.GetMapCoordinates(partner);
                brain.SupportSeenUntil = timing.CurTime + TimeSpan.FromSeconds(2);
                Assert.That(Server.System<CMURunnerCombatSystem>().CoverAt(
                    transform.GetMapCoordinates(partner), transform.GetMapCoordinates(xeno)), Is.Zero);
            });
            await Pair.RunTicksSync(15);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.Target, Is.EqualTo(partner));
                Assert.That(brain.BrokePair, Is.True);
                Assert.That(brain.Disengaging, Is.True, brain.PlanReason);
                if (expectSpit)
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoVenatorCorrosiveSpit"), Is.EqualTo(1));
            });
            await Pair.RunSeconds(3);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(Vector2.Distance(transform.GetWorldPosition(xeno), transform.GetWorldPosition(lead)),
                    Is.GreaterThan(1f), brain.PlanReason);
                Assert.That(brain.Disengaging, Is.True, brain.PlanReason);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase("CMUXenoDroneNPC", 260, false)]
    [TestCase("CMUXenoHivelordNPC", 260, false)]
    [TestCase("CMUXenoHivelordNPC", 40, true)]
    [TestCase("CMUXenoHivelordResinWhispererNPC", 40, true, false)]
    public async Task BuilderUnderCrossfireReservesDisarmForSurvivableContact(string prototype,
        int injury, bool tackle, bool plants = true)
    {
        EntityUid map = default, xeno = default, lead = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                var grid = insert!.Value.Owner;
                xeno = SSpawnAtPosition(prototype, new EntityCoordinates(grid, 9.5f, 16.5f));
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 10.3f, 16.5f));
                var partner = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 13f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(partner);
                SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).Target = lead;
                Server.System<DamageableSystem>().TryChangeDamage(xeno,
                    new DamageSpecifier { DamageDict = new() { ["Piercing"] = injury } },
                    ignoreResistances: true, origin: partner);
            });
            await Pair.RunTicksSync(4);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.SupportingMarine, Is.Not.Null);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoPlantWeeds"), Is.EqualTo(plants ? 1 : 0));
                Assert.That(SEntMan.GetComponent<CMUCasteCombatComponent>(xeno).WeedAnchor.HasValue, Is.EqualTo(plants));
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoTackleAttempt"),
                    Is.EqualTo(tackle ? 1 : 0), brain.PlanReason);
                if (tackle)
                    return;
                Assert.That(brain.LandedSlashes, Is.Positive, brain.PlanReason);
                Assert.That(Server.System<DamageableSystem>().GetTotalDamage(lead).Float(), Is.Positive);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase(1.5f, 0, true)]
    [TestCase(1.5f, 192, false)]
    [TestCase(5f, 0, false)]
    [TestCase(1.5f, 0, false, false)]
    public async Task DroneUsesTheEndOfAKnockdownOnlyIfItNeedsMoreTime(float seconds, int damage, bool renew, bool partnerStunned = true)
    {
        EntityUid map = default, xeno = default, lead = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                var grid = insert!.Value.Owner;
                xeno = SSpawnAtPosition("CMUXenoDroneNPC", new EntityCoordinates(grid, 9.5f, 16.5f));
                var health = Server.System<DamageableSystem>();
                health.TryChangeDamage(xeno, new DamageSpecifier { DamageDict = new() { ["Blunt"] = 320 } },
                    ignoreResistances: true);
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 10f, 16.5f));
                var support = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 13f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(support);
                if (partnerStunned)
                    Assert.That(Server.System<SharedStunSystem>().TryParalyze(support, TimeSpan.FromSeconds(4), true), Is.True);
                if (damage > 0)
                    health.TryChangeDamage(lead, new DamageSpecifier { DamageDict = new() { ["Blunt"] = damage } },
                        ignoreResistances: true);
                Assert.That(Server.System<SharedStunSystem>().TryParalyze(lead, TimeSpan.FromSeconds(seconds), true), Is.True);
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                brain.Target = brain.TackleTarget = lead;
                brain.SupportingMarine = support;
                brain.SupportPosition = Server.System<SharedTransformSystem>().GetMapCoordinates(support);
                brain.SupportSeenUntil = brain.TackleUntil = Server.Resolve<IGameTiming>().CurTime + TimeSpan.FromSeconds(2);
            });
            await Pair.RunTicksSync(3);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoTackleAttempt"), Is.EqualTo(renew ? 1 : 0), brain.PlanReason);
                if (!renew)
                    Assert.That(Server.System<DamageableSystem>().GetTotalDamage(lead).Float(), Is.GreaterThan(damage), brain.PlanReason);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase("CMUXenoDroneNPC", 159)]
    [TestCase("CMUXenoLesserDroneNPC", 0)]
    [TestCase("CMUXenoLurkerVampireNPC", 0)]
    [TestCase("CMUXenoPraetorianOppressorNPC", 0)]
    [TestCase("CMUXenoWarriorNPC", 0)]
    [TestCase("CMUXenoDroneGamblerNPC", 0)]
    [TestCase("CMUXenoDefenderHeatshieldNPC", 0)]
    [TestCase("CMUXenoDefenderNPC", 0)]
    [TestCase("CMUXenoDefenderSteelcrestNPC", 0)]
    [TestCase("CMUXenoBullNPC", 0)]
    [TestCase("CMUXenoBoilerSapperNPC", 0)]
    public async Task WoundedCasteCountersSurvivorWithoutRelyingOnBody(string prototype, int injury)
    {
        EntityUid map = default, xeno = default, first = default, second = default;
        var transform = Server.System<SharedTransformSystem>();
        var timing = Server.Resolve<IGameTiming>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                var grid = insert!.Value.Owner;
                xeno = SSpawnAtPosition(prototype, new EntityCoordinates(grid, 9.5f, 16.5f));
                // Wound the xeno before spawning either human so its acid blood
                // can't turn the two-hit finish into a one-hit kill.
                var damage = Server.System<DamageableSystem>();
                // Lesser Drones go straight to dead. Use the same threshold as PlanContact.
                Assert.That(Server.System<MobThresholdSystem>().TryGetIncapThreshold(xeno, out var limit), Is.True);
                damage.TryChangeDamage(xeno, new DamageSpecifier { DamageDict = new() { ["Blunt"] = (int) limit!.Value.Float() - 51 } },
                    ignoreResistances: true);
                first = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 10f, 16.5f));
                second = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 10.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(first);
                SEntMan.EnsureComponent<MarineComponent>(second);
                // This scenario starts after the one-second human injury grace has expired.
                SEntMan.RemoveComponent<CriticalGraceTimeComponent>(first);
                damage.TryChangeDamage(first, new DamageSpecifier { DamageDict = new() { ["Blunt"] = 220 } },
                    ignoreResistances: true, origin: xeno);
                if (injury > 0)
                    damage.TryChangeDamage(second, new DamageSpecifier { DamageDict = new() { ["Blunt"] = injury } },
                        ignoreResistances: true, origin: xeno);
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                brain.Target = first;
                brain.SupportingMarine = second;
                brain.SupportPosition = transform.GetMapCoordinates(second);
                brain.SupportSeenUntil = timing.CurTime + TimeSpan.FromSeconds(2);
                Assert.That(CMURunnerCombatSystem.InterceptsLane(transform.GetWorldPosition(second),
                    transform.GetWorldPosition(xeno), transform.GetWorldPosition(first)), Is.True);
                Assert.That(Server.System<CMURunnerCombatSystem>().CoverAt(
                    transform.GetMapCoordinates(second), transform.GetMapCoordinates(xeno)), Is.Zero);
            });
            await Pair.RunTicksSync(10);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.Target, Is.EqualTo(second));
                Assert.That(brain.BrokePair, Is.True);
                if (prototype == "CMUXenoLesserDroneNPC")
                {
                    Assert.That(brain.LandedSlashes, Is.Positive);
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoTackleAttempt"), Is.Zero);
                }
                Assert.That(Server.System<DamageableSystem>().GetTotalDamage(second).Float(), Is.GreaterThan(injury),
                    $"{brain.PlanReason} {brain.Decision}, {brain.LandedSlashes} slashes");
                Assert.That(Server.System<MobStateSystem>().IsAlive(xeno), Is.True);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase(false)]
    [TestCase(true)]
    public async Task HeatshieldFollowsTheLastSwipeOnlyIfItCanSurviveTheCooldown(bool lethal)
    {
        EntityUid map = default, grid = default, xeno = default, lead = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
                xeno = SSpawnAtPosition("CMUXenoDefenderHeatshieldNPC", new EntityCoordinates(grid, 9.5f, 16.5f));
                // Let the injury and acid blood resolve before placing the wounded lead.
                Server.System<DamageableSystem>().TryChangeDamage(xeno,
                    new DamageSpecifier { DamageDict = new() { ["Blunt"] = 400 } }, ignoreResistances: true);
            });
            await Pair.RunSeconds(1);
            await Server.WaitAssertion(() =>
            {
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 10.5f, 16.5f));
                var support = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 14.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(support);
                var health = Server.System<DamageableSystem>();
                health.TryChangeDamage(lead, new DamageSpecifier { DamageDict = new() { ["Blunt"] = 196 } },
                    ignoreResistances: true);
                Assert.That(Server.System<MobStateSystem>().IsAlive(lead), Is.True);
                var now = Server.Resolve<IGameTiming>().CurTime;
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                brain.NextThink = now;
                brain.SupportingMarine = support;
                brain.SupportPosition = Server.System<SharedTransformSystem>().GetMapCoordinates(support);
                brain.SupportSeenUntil = now + TimeSpan.FromSeconds(2);
                brain.Target = brain.TackleTarget = lead;
                brain.TackleUntil = now + TimeSpan.FromSeconds(1);
                brain.LastClaw = (lead, now - TimeSpan.FromSeconds(0.5), 27);
                var damage = lethal ? 120 : 30;
                brain.IncomingHits.Add((now - TimeSpan.FromSeconds(0.3), damage));
                brain.IncomingHits.Add((now, damage));
                SEntMan.GetComponent<Content.Shared.Weapons.Melee.MeleeWeaponComponent>(xeno).NextAttack =
                    now + TimeSpan.FromSeconds(0.55);
            });
            await Pair.RunTicksSync(1);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.TackleTarget, Is.Null, brain.PlanReason);
                Assert.That(brain.Exchange, Is.EqualTo(lethal ? ExchangeDecision.Withdraw : ExchangeDecision.Finish), brain.PlanReason);
                Assert.That(Server.System<MobStateSystem>().IsAlive(lead), Is.True);
            });
            if (!lethal)
            {
                await Pair.RunSeconds(0.7f);
                await Server.WaitAssertion(() => Assert.That(Server.System<MobStateSystem>().IsAlive(lead), Is.False));
            }
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [Test]
    public async Task CarrierUsesWallWhileStrikingPinnedMarine()
    {
        EntityUid map = default, grid = default, carrier = default, support = default, lead = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
                SSpawnAtPosition("CMWallSolaris", new EntityCoordinates(grid, 11.5f, 16.5f));
            });
            await Pair.RunSeconds(1);
            await Server.WaitAssertion(() =>
            {
                carrier = SSpawnAtPosition("CMUXenoCarrierNPC", new EntityCoordinates(grid, 9.5f, 17.6f));
                lead = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 10.35f, 17.1f));
                support = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 14.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(lead);
                SEntMan.EnsureComponent<MarineComponent>(support);
                Assert.That(Server.System<SharedStunSystem>().TryParalyze(lead, TimeSpan.FromSeconds(6), true), Is.True);
                var now = Server.Resolve<IGameTiming>().CurTime;
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(carrier);
                brain.Target = brain.TackleTarget = lead;
                brain.TackleUntil = now + TimeSpan.FromSeconds(2);
                brain.SupportingMarine = support;
                var transform = Server.System<SharedTransformSystem>();
                brain.SupportPosition = transform.GetMapCoordinates(support);
                brain.SupportSeenUntil = now + TimeSpan.FromSeconds(2.5);
                Assert.That(Server.System<CMURunnerCombatSystem>().CoverAt(brain.SupportPosition,
                    transform.GetMapCoordinates(carrier)), Is.LessThan(3));
                SEntMan.GetComponent<Content.Shared.Weapons.Melee.MeleeWeaponComponent>(carrier).NextAttack =
                    now + TimeSpan.FromSeconds(0.6);
            });
            await Pair.RunSeconds(1.4f);
            await Server.WaitAssertion(() =>
            {
                var transform = Server.System<SharedTransformSystem>();
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(carrier);
                Assert.That(Server.System<DamageableSystem>().GetTotalDamage(lead).Float(), Is.Positive, brain.PlanReason);
                Assert.That(Server.System<CMURunnerCombatSystem>().CoverAt(transform.GetMapCoordinates(support),
                    transform.GetMapCoordinates(carrier)), Is.EqualTo(3), brain.PlanReason);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase(true)]
    [TestCase(false)]
    public async Task WoundedDroneKeepsEscapeRouteWhileDodgingOnlyARecentSighting(bool tracked)
    {
        EntityUid map = default, grid = default, drone = default;
        EntityCoordinates end = default;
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
                drone = SSpawnAtPosition("CMUXenoDroneNPC", new EntityCoordinates(grid, 10.5f, 16.5f));
                var marine = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 7.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(marine);
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(drone);
                var now = Server.Resolve<IGameTiming>().CurTime;
                brain.Target = marine;
                brain.LastSeen = Server.System<SharedTransformSystem>().GetMoverCoordinates(marine);
                brain.SeenAt = tracked ? now : now - TimeSpan.FromSeconds(2);
                brain.BrokePair = brain.Disengaging = true;
                brain.Decision = RunnerDecision.EvadingHit;
                brain.SurvivalSeconds = 0.7f;
                brain.DestinationHasCover = true;
                // Isolate the exposed leg from the next exchange decision.
                end = new EntityCoordinates(grid, 14.5f, 16.5f);
                brain.EscapePoint = end;
                brain.NextThink = brain.ReassessAt = now + TimeSpan.FromSeconds(2);
                Server.System<NPCSteeringSystem>().Register(drone, end).Range = 0.22f;
            });
            await Pair.RunTicksSync(1);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(drone);
                var steering = SEntMan.GetComponent<NPCSteeringComponent>(drone);
                Assert.That(brain.EscapePoint, Is.EqualTo(end));
                Assert.That(steering.ImmediateContactStep, Is.EqualTo(tracked));
                var goal = steering.Coordinates.Position;
                Assert.That(goal.X, Is.GreaterThan(10.5f));
                if (tracked)
                    Assert.That(MathF.Abs(goal.Y - 16.5f), Is.GreaterThan(0.25f));
                else
                    Assert.That(goal, Is.EqualTo(end.Position));
            });
            await Pair.RunTicksSync(9);
            await Server.WaitAssertion(() =>
            {
                var here = Server.System<SharedTransformSystem>().GetMoverCoordinates(drone);
                Assert.That(here.Position.X, Is.GreaterThan(10.85f));
                Assert.That(SEntMan.GetComponent<CMURunnerCombatComponent>(drone).EscapePoint, Is.EqualTo(end));
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase("CMUXenoDroneNPC", 350, false)]
    [TestCase("CMUXenoDroneNPC", 350, true)]
    [TestCase("CMUXenoDroneNPC", 350, false, true)]
    [TestCase("CMUXenoDroneNPC", 350, false, false, 2.8f)]
    [TestCase("CMUXenoDroneNPC", 350, true, false, 2.8f)]
    [TestCase("CMUXenoLurkerNPC", 280, false, true)]
    [TestCase("CMUXenoDefenderHeatshieldNPC", 300, false, true)]
    [TestCase("CMUXenoSpitterAlchemistNPC", 340, false, true)]
    [TestCase("CMUXenoSpitterVenatorNPC", 240, false, true)]
    [TestCase("CMUXenoSpitterVenatorNPC", 240, true, true)]
    [TestCase("CMUXenoRavagerHedgehogNPC", 390, false)]
    [TestCase("CMUXenoRavagerHedgehogNPC", 390, true)]
    [TestCase("CMUXenoSpitterNPC", 330, false)]
    [TestCase("CMUXenoSpitterNPC", 330, true)]
    [TestCase("CMUXenoRavagerHedgehogNPC", 470, false, true)]
    [TestCase("CMUXenoSpitterNPC", 385, false, true)]
    public async Task ContinueCloseDisarmOnlyIfThereIsTime(string prototype, int injury, bool lethalBurst,
        bool caughtWhileLeaving = false, float gap = 1)
    {
        EntityUid map = default, grid = default, xeno = default, survivor = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
            });
            // The out-of-reach cases require the Medical navigation mesh.
            // Build it before spawning either side or starting the damage clock.
            if (gap > 1)
                await Pair.RunSeconds(1);
            await Server.WaitAssertion(() =>
            {
                xeno = SSpawnAtPosition(prototype, new EntityCoordinates(grid, 9.5f, 16.5f));
                var damage = Server.System<DamageableSystem>();
                damage.TryChangeDamage(xeno, new DamageSpecifier { DamageDict = new() { ["Blunt"] = injury } },
                    ignoreResistances: true);
                var first = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 8.5f, 16.5f));
                survivor = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 9.5f + gap, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(first);
                SEntMan.EnsureComponent<MarineComponent>(survivor);
                // This scenario starts after the one-second human injury grace has expired.
                SEntMan.RemoveComponent<CriticalGraceTimeComponent>(first);
                damage.TryChangeDamage(first, new DamageSpecifier { DamageDict = new() { ["Blunt"] = 220 } },
                    ignoreResistances: true, origin: xeno);
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                brain.DownedMarine = first;
                brain.BrokePair = true;
                brain.Target = brain.TackleTarget = survivor;
                var now = Server.Resolve<IGameTiming>().CurTime;
                brain.TackleUntil = now + TimeSpan.FromSeconds(2);
                if (gap > 1)
                    brain.TackleTarget = null;
                if (caughtWhileLeaving)
                {
                    brain.Disengaging = true;
                    brain.TackleTarget = null;
                    brain.Exchange = ExchangeDecision.Withdraw;
                }
                if (lethalBurst || gap > 1)
                {
                    var hit = lethalBurst ? 150 : 20;
                    brain.IncomingHits.Add((now - TimeSpan.FromSeconds(0.25), hit));
                    brain.IncomingHits.Add((now, hit));
                }
            });
            await Pair.RunTicksSync(gap > 1 && !lethalBurst ? 22 : 1);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                var transform = Server.System<SharedTransformSystem>();
                var distance = Vector2.Distance(transform.GetWorldPosition(xeno), transform.GetWorldPosition(survivor));
                Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoTackleAttempt"),
                    Is.EqualTo(lethalBurst ? 0 : 1), $"{brain.PlanReason}, distance {distance:F2}");
                Assert.That(brain.Disengaging, Is.EqualTo(lethalBurst), brain.PlanReason);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase("CMUXenoDroneNPC", 1, true)]
    [TestCase("CMUXenoDroneNPC", 4, false)]
    [TestCase("CMUXenoDefenderHeatshieldNPC", 4, true)]
    [TestCase("CMUXenoBullNPC", 4, true)]
    [TestCase("CMUXenoDroneNPC", 1, false, 1, true)]
    [TestCase("CMUXenoDroneNPC", 1, true, 5, true)]
    [TestCase("CMUXenoDroneNPC", 1, true, 1, false)]
    public async Task WoundedCasteUsesEndOfTackleToLeave(string prototype, int heldSeconds, bool retreat,
        int lastHitAge = 0, bool sameTarget = true)
    {
        EntityUid map = default, xeno = default, survivor = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                var grid = insert!.Value.Owner;
                xeno = SSpawnAtPosition(prototype, new EntityCoordinates(grid, 9.5f, 16.5f));
                var damage = Server.System<DamageableSystem>();
                damage.TryChangeDamage(xeno, new DamageSpecifier { DamageDict = new() { ["Blunt"] = 350 } },
                    ignoreResistances: true);
                var first = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 9.9f, 16.5f));
                survivor = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 10.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(first);
                SEntMan.EnsureComponent<MarineComponent>(survivor);
                // This scenario starts after the one-second human injury grace has expired.
                SEntMan.RemoveComponent<CriticalGraceTimeComponent>(first);
                damage.TryChangeDamage(first, new DamageSpecifier { DamageDict = new() { ["Blunt"] = 220 } },
                    ignoreResistances: true, origin: xeno);
                Assert.That(Server.System<SharedStunSystem>().TryParalyze(survivor,
                    TimeSpan.FromSeconds(heldSeconds), true), Is.True);
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                brain.DownedMarine = first;
                brain.BrokePair = true;
                brain.Target = brain.TackleTarget = survivor;
                brain.TackleUntil = Server.Resolve<IGameTiming>().CurTime + TimeSpan.FromSeconds(heldSeconds);
                if (lastHitAge > 0)
                {
                    // 66 health is three confirmed 26-damage claws, but more
                    // than three swings at the conservative starting estimate.
                    damage.TryChangeDamage(survivor, new DamageSpecifier { DamageDict = new() { ["Blunt"] = 134 } },
                        ignoreResistances: true);
                    brain.LastClaw = (sameTarget ? survivor : first,
                        Server.Resolve<IGameTiming>().CurTime - TimeSpan.FromSeconds(lastHitAge), 26);
                }
            });
            // Check the decision on the supplied evidence. A free swipe on
            // the way out can change both the health and the sample next tick.
            await Pair.RunTicksSync(lastHitAge > 0 ? 1 : 6);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(SEntMan.HasComponent<StunnedComponent>(survivor), Is.True);
                Assert.That(brain.Disengaging, Is.EqualTo(retreat), brain.PlanReason);
                if (retreat)
                    Assert.That(brain.Exchange, Is.EqualTo(ExchangeDecision.Withdraw), brain.PlanReason);
                else
                {
                    Assert.That(brain.LandedSlashes, Is.Positive, brain.PlanReason);
                    Assert.That(brain.LastClaw?.Target, Is.EqualTo(survivor));
                    Assert.That(brain.LastClaw?.Time, Is.GreaterThan(Server.Resolve<IGameTiming>().CurTime - TimeSpan.FromSeconds(0.5)));
                    Assert.That(brain.AbilityUses.GetValueOrDefault("ActionXenoTailStab"), Is.Zero);
                    Assert.That(Server.System<DamageableSystem>().GetTotalDamage(survivor).Float(),
                        Is.Positive, brain.PlanReason);
                }
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [Test]
    public async Task WoundedDroneDoesNotRestartTheFightWhenIncomingDamageExpires()
    {
        EntityUid map = default, drone = default, first = default, second = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                var grid = insert!.Value.Owner;
                drone = SSpawnAtPosition("CMUXenoDroneNPC", new EntityCoordinates(grid, 9.5f, 16.5f));
                first = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 13.5f, 16.5f));
                second = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 14.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(first);
                SEntMan.EnsureComponent<MarineComponent>(second);
                SEntMan.GetComponent<CMURunnerCombatComponent>(drone).Target = first;
            });
            await Pair.RunTicksSync(3);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(drone);
                Assert.That(brain.SupportingMarine, Is.EqualTo(second));
                var damage = Server.System<DamageableSystem>();
                damage.TryChangeDamage(drone, new DamageSpecifier { DamageDict = new() { ["Blunt"] = 340 } },
                    ignoreResistances: true, origin: second);
                // This scenario starts after the one-second human injury grace has expired.
                SEntMan.RemoveComponent<CriticalGraceTimeComponent>(first);
                damage.TryChangeDamage(first, new DamageSpecifier { DamageDict = new() { ["Blunt"] = 220 } },
                    ignoreResistances: true, origin: drone);
            });
            await Pair.RunTicksSync(12);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(drone);
                Assert.That(brain.DownedMarine, Is.EqualTo(first));
                Assert.That(brain.Disengaging, Is.True);
            });
            var timing = Server.Resolve<IGameTiming>();
            await Pair.RunTicksSync((int) Math.Ceiling(4 / timing.TickPeriod.TotalSeconds));
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(drone);
                Assert.That(brain.IncomingHits, Is.Empty);
                Assert.That(brain.Target, Is.EqualTo(second));
                Assert.That(brain.Exchange, Is.EqualTo(ExchangeDecision.Withdraw));
                Assert.That(brain.TackleTarget, Is.Null);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }

    [TestCase("CMUXenoWarriorNPC", "ActionXenoPunch")]
    [TestCase("CMUXenoSpitterNPC", "ActionXenoSpit")]
    public async Task FightThroughAnOpening(string caste, string ability)
    {
        EntityUid map = default, grid = default, wall = default, marine = default, xeno = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                map = Server.System<SharedMapSystem>().CreateMap(out var id, runMapInit: true);
                Assert.That(Server.System<MapLoaderSystem>().TryLoadGrid(id,
                    new ResPath("/Maps/_RMC14/Inserts/Solaris/medbay-v3.yml"), out var insert), Is.True);
                grid = insert!.Value.Owner;
                wall = SSpawnAtPosition("CMWallSolaris", new EntityCoordinates(grid, 11.5f, 16.5f));
                marine = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(grid, 13.5f, 16.5f));
                SEntMan.EnsureComponent<MarineComponent>(marine);
                Server.System<SharedTransformSystem>().SetWorldRotation(marine, Angle.FromWorldVec(-Vector2.UnitX));
                xeno = SSpawnAtPosition(caste, new EntityCoordinates(grid, 9.5f, 16.5f));
            });
            await Pair.RunSeconds(1);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.AbilityUses, Is.Empty);
                Assert.That(brain.DamageEvents, Is.Zero);
                SEntMan.DeleteEntity(wall);
            });
            await Pair.RunSeconds(5);
            await Server.WaitAssertion(() =>
            {
                var brain = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                Assert.That(brain.AbilityUses.ContainsKey(ability), Is.True);
                if (caste == "CMUXenoSpitterNPC")
                    Assert.That(brain.AbilityUses, Does.ContainKey("ActionXenoSprayAcid"));
                Assert.That(brain.DamageEvents, Is.Positive);
            });
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }
}

using Content.Shared._RMC14.Xenonids.CriticalGrace;
using System.Numerics;
using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.Xenomorphs.Runner;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Xenonids.Invisibility;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared.Damage;
using Content.Shared.Damage.Systems;
using Content.Shared.FixedPoint;
using Content.Shared.Mobs;
using Content.Shared.Mobs.Systems;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Map;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.Xenomorphs;

[TestFixture]
public sealed class CMULurkerCombatTest : GameTest
{
    [TestCase(false)]
    [TestCase(true)]
    public async Task UsesCasteAbilitiesInSolaris(bool vampire)
    {
        EntityUid map = default, grid = default, xeno = default, marine = default;
        FixedPoint2 critical = default, dead = default;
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
                var thresholds = Server.System<MobThresholdSystem>();
                critical = thresholds.GetThresholdForState(marine, MobState.Critical);
                dead = thresholds.GetThresholdForState(marine, MobState.Dead);
                thresholds.SetMobStateThreshold(marine, 1000, MobState.Critical);
                thresholds.SetMobStateThreshold(marine, 2000, MobState.Dead);
                xeno = SSpawnAtPosition(vampire ? "CMUXenoLurkerVampireNPC" : "CMUXenoLurkerNPC",
                    new EntityCoordinates(grid, 9.5f, 16.5f));
                if (vampire)
                    Server.System<DamageableSystem>().TryChangeDamage(xeno,
                        new DamageSpecifier { DamageDict = new() { ["Blunt"] = 25 } }, ignoreResistances: true);
            });

            await Pair.RunTicksSync(1);
            await Server.WaitAssertion(() =>
            {
                Assert.That(SEntMan.HasComponent<XenoActiveInvisibleComponent>(xeno), Is.EqualTo(!vampire));
                Assert.That(SEntMan.HasComponent<XenoLeapingComponent>(xeno), Is.True, "A native leap or rush should be in flight.");
            });
            await Pair.RunSeconds(9);
            await Server.WaitAssertion(() =>
            {
                var hunter = SEntMan.GetComponent<CMURunnerCombatComponent>(xeno);
                var expected = vampire
                    ? new[] { "ActionXenoRush", "ActionXenoTailJab", "ActionXenoFlurry" }
                    : new[] { "ActionXenoPounce", "ActionXenoTurnInvisible", "ActionXenoCripplingStrike", "ActionXenoTailStab" };
                Assert.That(hunter.AbilityUses.Keys, Is.EquivalentTo(expected));
                Assert.That(hunter.DamageEvents, Is.Positive);
                Assert.That(hunter.LandedSlashes, Is.Positive);
                if (!vampire) return;
                Assert.That(Server.System<DamageableSystem>().GetTotalDamage(xeno).Float(), Is.LessThan(25f));
                // Keep the same combatant and its live physics contacts through the finisher.
                // Restore the thresholds raised for sparring before putting it into critical.
                var damage = Server.System<DamageableSystem>();
                damage.SetAllDamage(marine, FixedPoint2.Zero);
                var thresholds = Server.System<MobThresholdSystem>();
                thresholds.SetMobStateThreshold(marine, critical, MobState.Critical);
                thresholds.SetMobStateThreshold(marine, dead, MobState.Dead);
                // This scenario starts after the one-second human injury grace has expired.
                SEntMan.RemoveComponent<CriticalGraceTimeComponent>(marine);
                damage.TryChangeDamage(marine,
                    new DamageSpecifier { DamageDict = new() { ["Blunt"] = critical + 2 } }, ignoreResistances: true);
                Assert.That(Server.System<MobStateSystem>().IsCritical(marine), Is.True);
            });
            if (vampire)
            {
                await Pair.RunSeconds(4);
                await Server.WaitAssertion(() =>
                {
                    Assert.That(SEntMan.GetComponent<CMURunnerCombatComponent>(xeno).AbilityUses["ActionXenoHeadbite"], Is.EqualTo(1));
                    Assert.That(Server.System<MobStateSystem>().IsDead(marine), Is.True);
                });
            }
        }
        finally
        {
            if (map.IsValid()) await Pair.DeleteEntityTreeLeafFirst(map);
        }
    }
}

using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.Medical;
using Content.Shared._RMC14.Suicide;
using Content.Shared._RMC14.Xenonids.Construction.Nest;
using Content.Shared._RMC14.Xenonids.Parasite;
using Content.Shared.Atmos.Rotting;
using Content.Shared.Mobs;
using Content.Shared.Mobs.Systems;
using Content.Shared.Traits.Assorted;
using NUnit.Framework;

namespace Content.IntegrationTests.CMU14;

public sealed class CMUPermadieTest : GameTest
{
    [TestCase("CMMobHuman", MobState.Dead)]
    [TestCase("CMXenoDrone", MobState.Critical)]
    [TestCase("CMXenoDrone", MobState.Dead)]
    public async Task PermadieRequiresEligibleBody(string prototype, MobState initial)
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var system = Server.System<CMUPermadieSystem>();
            var state = Server.System<MobStateSystem>();
            var body = SSpawnAtPosition(prototype, map.GridCoords);
            Assert.That(system.TryPermadie(body), Is.False);
            Assert.That(state.IsAlive(body), Is.True);
            state.ChangeMobState(body, initial);
            Assert.That(system.TryPermadie(body), Is.True);
            Assert.That(state.IsDead(body), Is.True);
            Assert.That(SEntMan.HasComponent<RottingComponent>(body), Is.True);
            var blocked = SEntMan.GetComponent<UnrevivableComponent>(body);
            Assert.That(blocked.Cloneable, Is.False);
            Assert.That(blocked.FromRevivalTimer, Is.False);
        });
    }

    [Test]
    public async Task PermadieCannotDenyAttachmentOrIncubation()
    {
        var map = await Pair.CreateTestMap();
        EntityUid host = default;
        await Server.WaitAssertion(() =>
        {
            var state = Server.System<MobStateSystem>();
            host = SSpawnAtPosition("CMMobHuman", map.GridCoords);
            state.ChangeMobState(host, MobState.Critical);
            AssertBlocked(host);
            Assert.That(state.IsCritical(host), Is.True);

            var hugger = SSpawnAtPosition("CMXenoParasite", map.GridCoords);
            var parasite = SEntMan.GetComponent<XenoParasiteComponent>(hugger);
            Assert.That(Server.System<SharedXenoParasiteSystem>().Infect((hugger, parasite), host), Is.True);
            state.ChangeMobState(host, MobState.Dead);
            Assert.That(SEntMan.GetComponent<InfectableComponent>(host).BeingInfected, Is.True);
            Assert.That(SEntMan.HasComponent<VictimInfectedComponent>(host), Is.False);
            AssertBlocked(host);

            // Skip the hold time and let the parasite system complete the infection.
#pragma warning disable RA0002
            parasite.FallOffAt = SGameTiming.CurTime;
#pragma warning restore RA0002
        });

        await Pair.RunTicksSync(5);
        await Server.WaitAssertion(() =>
        {
            Assert.That(Server.System<MobStateSystem>().IsDead(host), Is.True);
            Assert.That(SEntMan.GetComponent<InfectableComponent>(host).BeingInfected, Is.False);
            var infection = SEntMan.GetComponent<VictimInfectedComponent>(host);
            AssertBlocked(host);
            Server.System<SharedXenoParasiteSystem>().SetBurstDelay((host, infection), TimeSpan.Zero);
        });

        await Pair.RunTicksSync(5);
        await Server.WaitAssertion(() =>
        {
            Assert.That(SEntMan.GetComponent<VictimInfectedComponent>(host).SpawnedLarva, Is.Not.Null);
            AssertBlocked(host);
        });
    }

    [Test]
    public async Task UninfectedCorpseMustBeReleasedFromNestBeforePermadie()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var host = SSpawnAtPosition("CMMobHuman", map.GridCoords);
            var nest = SSpawnAtPosition("XenoNest", map.GridCoords);
#pragma warning disable RA0002
            SEntMan.GetComponent<XenoNestComponent>(nest).Nested = host;
            SEntMan.EnsureComponent<XenoNestedComponent>(host).Nest = nest;
#pragma warning restore RA0002
            Server.System<MobStateSystem>().ChangeMobState(host, MobState.Dead);
            AssertBlocked(host);

            SEntMan.DeleteEntity(nest);
            Assert.That(Server.System<CMUPermadieSystem>().TryPermadie(host), Is.True);
        });
    }

    private void AssertBlocked(EntityUid host)
    {
        Assert.That(Server.System<CMUPermadieSystem>().TryPermadie(host), Is.False);
        Assert.That(SEntMan.HasComponent<RMCHasSuicidedComponent>(host), Is.False);
        Assert.That(SEntMan.HasComponent<UnrevivableComponent>(host), Is.False);
        Assert.That(SEntMan.HasComponent<RottingComponent>(host), Is.False);
    }
}

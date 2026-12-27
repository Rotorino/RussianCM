using System.Linq;
using System.Numerics;
using Content.IntegrationTests.Pair;
using Content.Server._RMC14.Rules;
using Content.Server.GameTicking;
using Content.Server.Mind;
using Content.Shared._RMC14.Dialog;
using Content.Shared._RMC14.Xenonids.Hive;
using Content.Shared._RMC14.Xenonids.JoinXeno;
using Content.Shared._RMC14.Xenonids.Parasite;
using Content.Shared.Ghost.Components;
using Content.Shared.Hands.EntitySystems;
using Content.Shared.Interaction;
using Content.Shared.Standing;
using Robust.Shared.GameObjects;
using Robust.Shared.Timing;

namespace Content.IntegrationTests.CMU.Xenonids;

[TestFixture]
public sealed class CMULesserDroneClaimTest
{
    [TestCase(false)]
    [TestCase(true)]
    public async Task PlayerParasiteKeepsPriorityOnlyAfterLatching(bool alreadyAttached)
    {
        await using var pair = await PoolManager.GetServerClient(new PoolSettings
        {
            Connected = true,
            Dirty = true,
            DummyTicker = false,
        });
        var server = pair.Server;
        var map = await pair.CreateTestMap();
        var entMan = server.EntMan;
        var player = server.PlayerMan.Sessions.Single();
        var handler = (await server.AddDummySessions(1)).Single();
        var mind = entMan.System<MindSystem>();
        EntityUid drone = default;
        EntityUid parasite = default;
        EntityUid host = default;
        var target = map.GridCoords.Offset(Vector2.UnitX);
        await server.WaitAssertion(() =>
        {
            drone = entMan.SpawnEntity("CMXenoLesserDrone", map.GridCoords);
            parasite = entMan.SpawnEntity("CMXenoParasite", map.GridCoords);
            host = entMan.SpawnEntity("CMMobHuman", target);
            var id = mind.CreateMind(player.UserId, "Parasite");
            mind.TransferTo(id, parasite);
            mind.SetUserId(id, player.UserId);
            var droneId = mind.CreateMind(handler.UserId, "Lesser Drone");
            mind.TransferTo(droneId, drone);
            mind.SetUserId(droneId, handler.UserId);
            Assert.That(entMan.System<StandingStateSystem>().Down(host, playSound: false), Is.True);
            var attempt = new BeforeInteractHandEvent(host);
            entMan.EventBus.RaiseLocalEvent(parasite, attempt);
            Assert.That(attempt.Handled, Is.True);
        });

        await pair.RunSeconds(alreadyAttached ? 1.5f : 0.25f);
        await server.WaitAssertion(() =>
        {
            var attached = entMan.GetComponent<XenoParasiteComponent>(parasite);
            Assert.That(attached.InfectedVictim == host, Is.EqualTo(alreadyAttached));
            Assert.That(entMan.System<SharedHandsSystem>().TryPickup(drone, parasite), Is.EqualTo(!alreadyAttached));
            var use = new AfterInteractEvent(drone, parasite, host, target, true);
            entMan.EventBus.RaiseLocalEvent(parasite, use);
            Assert.That(use.Handled, Is.EqualTo(!alreadyAttached));
        });

        await pair.RunSeconds(3);
        await server.WaitAssertion(() =>
        {
            var attached = entMan.GetComponent<XenoParasiteComponent>(parasite);
            Assert.That(attached.InfectedVictim, Is.EqualTo(host));
            Assert.That(attached.InfectorUser, Is.EqualTo(alreadyAttached ? player.UserId : handler.UserId));
            Assert.That(entMan.HasComponent<GhostComponent>(player.AttachedEntity), Is.True);
            Assert.That(entMan.HasComponent<DialogComponent>(player.AttachedEntity), Is.EqualTo(alreadyAttached));
            Assert.That(entMan.HasComponent<DialogComponent>(drone), Is.EqualTo(!alreadyAttached));
        });
        await server.RemoveDummySession(handler);
        await pair.CleanReturnAsync();
    }

    [TestCase(true)]
    [TestCase(false)]
    public async Task ManualAttachmentOffersLarvaToLesserDrone(bool accept)
    {
        await using var pair = await PoolManager.GetServerClient(new PoolSettings
        {
            Connected = true,
            Dirty = true,
            DummyTicker = false,
        });
        var server = pair.Server;
        var map = await pair.CreateTestMap();
        var entMan = server.EntMan;
        var player = server.PlayerMan.Sessions.Single();
        var queued = (await server.AddDummySessions(1)).Single();
        EntityUid ghost = default;
        var mind = entMan.System<MindSystem>();
        EntityUid drone = default;
        EntityUid parasite = default;
        EntityUid host = default;
        await server.WaitAssertion(() =>
        {
            var hive = entMan.SpawnEntity("CMXenoHive", map.GridCoords);
            entMan.System<CMDistressSignalRuleSystem>().TheHive = hive;
            var worker = entMan.SpawnEntity("CMXenoDrone", map.GridCoords);
            entMan.System<SharedXenoHiveSystem>().SetHive(worker, hive);
            ghost = entMan.SpawnEntity(GameTicker.ObserverPrototypeName, map.GridCoords);
            entMan.EnsureComponent<JoinXenoCooldownIgnoreComponent>(ghost);
            var observer = mind.CreateMind(queued.UserId, "Observer");
            mind.TransferTo(observer, ghost);
            mind.SetUserId(observer, queued.UserId);
            entMan.EventBus.RaiseLocalEvent(ghost, new JoinLarvaQueueEvent(entMan.GetNetEntity(hive)));
            var queues = new GetLarvaQueueStatusEvent(queued.UserId);
            entMan.EventBus.RaiseEvent(EventSource.Local, queues);
            Assert.That(queues.Queues[hive].Position, Is.EqualTo(1));

            drone = entMan.SpawnEntity("CMXenoLesserDrone", map.GridCoords);
            parasite = entMan.SpawnEntity("CMXenoParasite", map.GridCoords);
            entMan.System<SharedXenoHiveSystem>().SetHive(drone, hive);
            entMan.System<SharedXenoHiveSystem>().SetHive(parasite, hive);
            var id = mind.CreateMind(player.UserId, "Lesser Drone");
            mind.TransferTo(id, drone);
            mind.SetUserId(id, player.UserId);
            Assert.That(entMan.System<SharedHandsSystem>().TryPickup(drone, parasite), Is.True);
            var target = map.GridCoords.Offset(Vector2.UnitX);
            host = entMan.SpawnEntity("CMMobHuman", target);
            Assert.That(entMan.System<StandingStateSystem>().Down(host, playSound: false), Is.True);
            var use = new AfterInteractEvent(drone, parasite, host, target, true);
            entMan.EventBus.RaiseLocalEvent(parasite, use);
            Assert.That(use.Handled, Is.True);
            Assert.That(entMan.HasComponent<DialogComponent>(drone), Is.False);
        });

        await pair.RunSeconds(3);
        await server.WaitAssertion(() =>
        {
            var attached = entMan.GetComponent<XenoParasiteComponent>(parasite);
            Assert.That(attached.InfectedVictim, Is.EqualTo(host));
            Assert.That(attached.InfectorUser, Is.EqualTo(player.UserId));
            var prompt = entMan.GetComponent<DialogComponent>(drone);
            var choice = prompt.Options.Select(o => o.Event).OfType<XenoParasiteLarvaClaimChoiceEvent>()
                .Single(ev => ev.Claim == accept);
            entMan.EventBus.RaiseEvent(EventSource.Local, choice);
            Assert.That(player.AttachedEntity, Is.EqualTo(drone));
#pragma warning disable RA0002
            attached.FallOffAt = server.ResolveDependency<IGameTiming>().CurTime;
#pragma warning restore RA0002
        });

        await pair.RunTicksSync(5);
        await server.WaitAssertion(() =>
        {
            var infected = entMan.GetComponent<VictimInfectedComponent>(host);
            entMan.System<SharedXenoParasiteSystem>().SpawnLarva((host, infected), out var larva);
            Assert.That(player.AttachedEntity, Is.EqualTo(accept ? larva : drone));
            Assert.That(entMan.HasComponent<DialogComponent>(ghost), Is.EqualTo(!accept));
        });
        await server.RemoveDummySession(queued);
        await pair.CleanReturnAsync();
    }
}

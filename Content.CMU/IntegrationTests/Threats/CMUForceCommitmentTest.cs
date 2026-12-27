using System.Linq;
using Content.Server.Ghost.Roles;
using Content.Server.Ghost.Roles.Components;
using Content.Shared.CCVar;
using Robust.Shared.GameObjects;
using Content.Server.CMU14.Threats;

namespace Content.IntegrationTests.CMU14.Threats;

[TestFixture]
public sealed class CMUForceCommitmentTest
{
    [Test]
    public async Task UnchosenCommitmentEntersOneRaffleAfterAMinute()
    {
        await using var pair = await PoolManager.GetServerClient(new PoolSettings { Connected = true, Dirty = true, InLobby = true });
        var server = pair.Server;
        var player = pair.Player!;
        var map = await pair.CreateTestMap();
        const string role = "CMUGhostRoleRaffleTestEntity";
        var choices = new List<EntityUid>();
        EntityUid unrelated = default;
        await server.WaitAssertion(() =>
        {
            server.CfgMan.SetCVar(CCVars.GhostQuickLottery, false);
            var system = server.EntMan.System<ForceInterestSystem>();
            unrelated = server.EntMan.SpawnEntity(role, map.GridCoords);
            var id = system.QueueForce("Crew", new Dictionary<string, int> { [role] = 1 }, _ =>
            {
                for (var i = 0; i < 2; i++)
                {
                    var body = server.EntMan.SpawnEntity(role, map.GridCoords);
                    choices.Add(body);
                    system.TrackRole(body);
                }
                return true;
            });
            system.SetInterest(player, id, true);
        });
        await pair.RunTicksSync(pair.SecondsToTicks(59));
        await server.WaitAssertion(() =>
        {
            Assert.That(choices, Has.Count.EqualTo(2));
            Assert.That(choices.Any(body => server.EntMan.HasComponent<GhostRoleRaffleComponent>(body)), Is.False);
        });
        await pair.RunTicksSync(pair.SecondsToTicks(4));
        await server.WaitAssertion(() =>
        {
            var draw = choices.Single(body => server.EntMan.HasComponent<GhostRoleRaffleComponent>(body));
            Assert.That(server.EntMan.GetComponent<GhostRoleRaffleComponent>(draw).CurrentMembers, Does.Contain(player));
            Assert.That(server.EntMan.HasComponent<GhostRoleRaffleComponent>(unrelated), Is.False);
            var system = server.EntMan.System<ForceInterestSystem>();
            var other = choices.Single(body => body != draw);
            server.EntMan.System<GhostRoleSystem>().Request(player, server.EntMan.GetComponent<GhostRoleComponent>(other).Identifier);
            Assert.That(server.EntMan.HasComponent<GhostRoleRaffleComponent>(other), Is.False);
            Assert.That(system.BlocksRole(player.UserId, other), Is.True);
        });
        await pair.CleanReturnAsync();
    }

    [Test]
    public async Task CommitmentRejectsWithdrawalAndOtherDeployments()
    {
        await using var pair = await PoolManager.GetServerClient(new PoolSettings { Connected = true, Dirty = true });
        var server = pair.Server;
        var player = pair.Player!;
        var deployed = false;
        await server.WaitAssertion(() =>
        {
            var system = server.EntMan.System<ForceInterestSystem>();
            var bodies = new Dictionary<string, int> { ["CMUMobHijackedJoe"] = 1 };
            var one = system.QueueForce("First team", bodies, _ => deployed = true);
            var two = system.QueueForce("Second team", bodies, _ => true);
            system.SetInterest(player, one, true);
            system.SetInterest(player, one, false);
            system.SetInterest(player, two, true);
            var forces = system.GetForces(player);
            Assert.That(forces.Single(f => f.Identifier == one).Interested, Is.True);
            Assert.That(forces.Single(f => f.Identifier == two).CanJoin, Is.False);
            Assert.That(forces.Single(f => f.Identifier == two).Interested, Is.False);
            Assert.That(system.IsCommitted(player.UserId), Is.True);
        });
        await pair.RunTicksSync(pair.SecondsToTicks(2));
        await server.WaitAssertion(() =>
        {
            Assert.That(deployed, Is.True);
            Assert.That(server.EntMan.System<ForceInterestSystem>().IsCommitted(player.UserId), Is.False);
        });
        await pair.CleanReturnAsync();
    }
}

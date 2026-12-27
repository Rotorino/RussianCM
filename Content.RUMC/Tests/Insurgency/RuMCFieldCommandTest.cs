using System.Linq;
using Content.IntegrationTests.Fixtures;
using Content.Server._RuMC14.Insurgency;
using Content.Server._RuMC14.Squads;
using Content.Server.CMU14.Insurgency;
using Content.Server.GameTicking;
using Content.Server.GameTicking.Presets;
using Content.Shared._RMC14.Marines.Squads;
using Content.Shared._RMC14.Tracker.SquadLeader;
using Content.Shared._RMC14.Cryostorage;
using Content.Shared._RuMC14.Squads;
using Content.Shared.CMU14.Insurgency;
using Content.Shared.CMU14.Threats.Mobs.CLF;
using Content.Shared.Hands.EntitySystems;
using Content.Shared.Mind;
using Content.Shared.Mobs;
using Content.Shared.Mobs.Systems;
using Content.Shared.Roles;
using Robust.Shared.GameObjects;
using Robust.Shared.Localization;
using Robust.Shared.Map;

namespace Content.IntegrationTests._RuMC14.Insurgency;

[TestFixture]
public sealed class RuMCFieldCommandTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public void CellTimeAndPriority()
    {
        var a = new EntityUid(1);
        var b = new EntityUid(2);
        var time = RuMCCellCommandSystem.CellTime(["fighter", "medic", "sapper"],
            new Dictionary<string, TimeSpan>
            {
                ["fighter"] = TimeSpan.FromHours(5),
                ["medic"] = TimeSpan.FromHours(4),
                ["Overall"] = TimeSpan.FromHours(900),
            });
        Assert.That(time.TotalHours, Is.EqualTo(9));
        Assert.That(RuMCCellCommandSystem.SelectRecipient([]), Is.Null);
        Assert.That(RuMCCellCommandSystem.SelectRecipient([(a, false, TimeSpan.FromHours(8)), (b, false, time)])?.Member, Is.EqualTo(b));
        Assert.That(RuMCCellCommandSystem.SelectRecipient([(a, true, TimeSpan.Zero), (b, false, time)])?.Member, Is.EqualTo(a));
        Assert.That(RuMCCellCommandSystem.SelectRecipient([(b, false, time), (a, false, time)])?.Member, Is.EqualTo(a));
        Assert.That(RuMCCellCommandSystem.SelectRecipient([(a, false, time), (b, false, TimeSpan.Zero)], b)?.Member, Is.EqualTo(b));
        Assert.That(RuMCCellCommandSystem.SelectRecipient([(a, true, time), (b, false, time)], b)?.Member, Is.EqualTo(a));
    }

    [Test]
    public async Task PlatoonPanelChangesNativeFireteamsAndRejectsCellMembers()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var user = SEntMan.SpawnAtPosition("CMMobHuman", map.GridCoords);
            var minds = Server.System<SharedMindSystem>();
            var mind = minds.TryGetMind(ServerSession!, out var existing, out _)
                ? existing : minds.CreateMind(ServerSession!.UserId).Owner;
            minds.TransferTo(mind, user);
            Server.System<SharedRoleSystem>().MindAddJobRole(mind, silent: true, jobPrototype: "AU14JobGOVFORPlatCo");
            var squad = SEntMan.Spawn("SquadGovforBravo", MapCoordinates.Nullspace);
            Server.System<SquadSystem>().AssignSquad(user, squad, null);
            var control = SEntMan.EnsureComponent<RuMCFieldCommandComponent>(user);
            var command = Server.System<RuMCFieldCommandSystem>();
            Assert.That(command.Authorized(user, ServerSession!, false), Is.True);
            Assert.That(command.Authorized(user, ServerSession!, true), Is.False);
            var person = command.Snapshot(false, "").Members.Single();
            var team = person.Teams[2];
            command.Apply((user, control), false, new RuMCFieldCommandMessage(RuMCFieldOperation.Assign, team, person.Id));
            command.Apply((user, control), false, new RuMCFieldCommandMessage(RuMCFieldOperation.Promote, team, person.Id));
            Assert.That(Server.System<SquadLeaderTrackerSystem>().CMUGetFireteam(user), Is.EqualTo(2));
            Assert.That(SEntMan.HasComponent<FireteamLeaderComponent>(user), Is.True);
            SEntMan.EnsureComponent<CLFMemberComponent>(user);
            Assert.That(command.Authorized(user, ServerSession!, false), Is.False);
            Assert.That(command.Snapshot(false, "").Members, Is.Empty);
            command.Apply((user, control), false, new RuMCFieldCommandMessage(RuMCFieldOperation.Assign, "", person.Id));
            Assert.That(Server.System<SquadLeaderTrackerSystem>().CMUGetFireteam(user), Is.EqualTo(2));
        });
    }

    [Test]
    public async Task LeaderlessCellGetsOneKitAndCanManageTheBoard()
    {
        var map = await Pair.CreateTestMap();
        EntityUid user = default;
        await Server.WaitAssertion(() =>
        {
            // The test ticker ignores SetGamePreset.
            typeof(GameTicker).GetProperty(nameof(GameTicker.CurrentPreset))!
                .SetValue(Server.System<GameTicker>(), SProtoMan.Index<GamePresetPrototype>("Insurgency"));
            user = SEntMan.SpawnAtPosition("CMMobHuman", map.GridCoords);
            SEntMan.EnsureComponent<CLFMemberComponent>(user);
            var minds = Server.System<SharedMindSystem>();
            var mind = minds.TryGetMind(ServerSession!, out var existing, out _)
                ? existing : minds.CreateMind(ServerSession!.UserId).Owner;
            minds.TransferTo(mind, user);
            Server.System<SharedRoleSystem>().MindAddJobRole(mind, silent: true, jobPrototype: "AU14JobCLFGuerilla");

            var apply = Server.System<InsurgencyFactionApplySystem>();
            apply.ApplyFaction(new FactionDefinition());
            apply.ApplyFaction(new FactionDefinition());
            var hands = Server.System<SharedHandsSystem>();
            Assert.That(hands.EnumerateHeld(user).Count(uid => SEntMan.HasComponent<InsurgencyCellKitComponent>(uid)), Is.EqualTo(1));
            var board = Server.System<InsurgentBoardSystem>();
            Assert.That(board.IsLeader(user), Is.True);
            var command = Server.System<RuMCFieldCommandSystem>();
            Assert.That(command.Authorized(user, ServerSession!, false), Is.False);
            var action = new RuMCFieldCommandActionEvent { Performer = user };
            SEntMan.EventBus.RaiseLocalEvent(user, action);
            Assert.That(action.Handled, Is.True);
        });
        await Pair.RunUntilSynced();
        await Server.WaitAssertion(() =>
        {
            var panel = SEntMan.GetComponent<RuMCFieldCommandComponent>(user).Panel!;
            var board = Server.System<InsurgentBoardSystem>();
            var target = SEntMan.GetNetEntity(user);
            panel.HandleMessage(new RuMCFieldCommandMessage(RuMCFieldOperation.Create, "North"));
            panel.HandleMessage(new RuMCFieldCommandMessage(RuMCFieldOperation.Assign, "North", target));
            Assert.That(board.Assignment(user), Is.EqualTo(("North", false)));
            panel.HandleMessage(new RuMCFieldCommandMessage(RuMCFieldOperation.Promote, "North", target));
            Assert.That(board.Assignment(user), Is.EqualTo(("North", true)));
            panel.HandleMessage(new RuMCFieldCommandMessage(RuMCFieldOperation.Assign, "Unknown", target));
            Assert.That(board.Assignment(user), Is.EqualTo(("North", true)));
            panel.HandleMessage(new RuMCFieldCommandMessage(RuMCFieldOperation.Announce, new string('x', 241)));
            Assert.That(((RuMCFieldCommandState)panel.GetNewState()).Feedback, Is.EqualTo(Loc.GetString("rumc-field-invalid-text")));
            panel.HandleMessage(new RuMCFieldCommandMessage(RuMCFieldOperation.Announce, "Hold position"));
            panel.HandleMessage(new RuMCFieldCommandMessage(RuMCFieldOperation.Announce, "Repeat"));
            Assert.That(((RuMCFieldCommandState)panel.GetNewState()).Feedback, Is.EqualTo(Loc.GetString("rumc-field-cooldown")));
            panel.HandleMessage(new RuMCFieldCommandMessage(RuMCFieldOperation.Assign, "", target));
            Assert.That(board.Assignment(user).Team, Is.Null);
            var leader = SEntMan.SpawnAtPosition("CMMobHuman", map.GridCoords);
            SEntMan.EnsureComponent<CLFMemberComponent>(leader);
            var command = Server.System<RuMCCellCommandSystem>();
            command.Update(0);
            command.LeaderArrived(leader);
            Assert.That(board.IsLeader(user), Is.False);
            Assert.That(SEntMan.HasComponent<RuMCFieldCommandComponent>(leader), Is.True);
            Assert.That(Server.System<SharedHandsSystem>().EnumerateHeld(leader), Is.Empty);
            Assert.That(panel.IsShutDown, Is.True);
            Assert.That(board.TeamNames, Does.Contain("North"));

            Server.System<MobStateSystem>().ChangeMobState(leader, MobState.Dead);
            command.Update(0);
            Assert.That(SEntMan.HasComponent<RuMCFieldCommandComponent>(leader), Is.False);
            Assert.That(board.IsLeader(user), Is.True);
            Assert.That(SEntMan.HasComponent<RuMCFieldCommandComponent>(user), Is.True);

            // Cryostorage moves the occupant to a paused map before raising the event.
            var metadata = Server.System<MetaDataSystem>();
            metadata.SetEntityPaused(user, true);
            var entered = new EnteredCryostorageEvent();
            SEntMan.EventBus.RaiseLocalEvent(user, ref entered);
            command.Update(0);
            Assert.That(board.Commander, Is.Null);
            metadata.SetEntityPaused(user, false);
            var left = new LeftCryostorageEvent();
            SEntMan.EventBus.RaiseLocalEvent(user, ref left);
            command.Update(0);
            Assert.That(board.IsLeader(user), Is.True);

            Server.PlayerMan.SetAttachedEntity(ServerSession!, null);
            command.Update(0);
            Assert.That(board.Commander, Is.Null);
            Assert.That(SEntMan.HasComponent<RuMCFieldCommandComponent>(user), Is.False);
            Server.PlayerMan.SetAttachedEntity(ServerSession!, user);
            command.Update(0);
            Assert.That(board.IsLeader(user), Is.True);
            SEntMan.RemoveComponent<CLFMemberComponent>(user);
            command.Update(0);
            Assert.That(board.Commander, Is.Null);
            SEntMan.EnsureComponent<CLFMemberComponent>(user);
            command.Update(0);
            Assert.That(board.IsLeader(user), Is.True);
            Assert.That(SEntMan.EntityQuery<InsurgencyCellKitComponent>().Count(), Is.EqualTo(1));
            Assert.That(board.TeamNames, Does.Contain("North"));
        });
        await Pair.RunUntilSynced();
    }
}

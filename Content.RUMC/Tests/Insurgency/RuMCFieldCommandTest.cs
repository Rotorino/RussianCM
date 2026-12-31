using System.Linq;
using Content.Client._RMC14.Marines;
using Content.IntegrationTests.Fixtures;
using Content.IntegrationTests.Tests.Helpers;
using Content.Server._RuMC14.Insurgency;
using Content.Server.CMU14.Insurgency;
using Content.Server.CMU14.TacticalMap.Reconstruction;
using Content.Server.GameTicking;
using Content.Server.GameTicking.Presets;
using Content.Shared._RMC14.Cryostorage;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Marines.Announce;
using Content.Shared._RMC14.Marines.Squads;
using Content.Shared._RMC14.TacticalMap;
using Content.Shared._RMC14.Tracker;
using Content.Shared._RMC14.Tracker.SquadLeader;
using Content.Shared._RuMC14.Insurgency;
using Content.Shared.Access.Components;
using Content.Shared.Alert;
using Content.Shared.CMU14.Insurgency;
using Content.Shared.CMU14.TacticalMap.Reconstruction;
using Content.Shared.CMU14.Threats.Mobs.CLF;
using Content.Shared.CMU14.UserInterface;
using Content.Shared.Hands.EntitySystems;
using Content.Shared.Interaction.Events;
using Content.Shared.Mind;
using Content.Shared.Mobs;
using Content.Shared.Mobs.Systems;
using Content.Shared.Roles;
using Content.Shared.StationRecords;
using Content.Shared.StationRecords.Components;
using Content.Shared.StationRecords.Systems;
using Content.Shared.UserInterface;
using Robust.Shared.GameObjects;
using Robust.Shared.Maths;
using Robust.Shared.Prototypes;
using Robust.Shared.Timing;
using Robust.Shared.Utility;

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
    public async Task CellUsesCommandTabletAndSquadCompass()
    {
        var map = await Pair.CreateTestMap();
        var other = await Server.AddDummySession();
        EntityUid user = default;
        EntityUid fighter = default;
        EntityUid outsider = default;
        EntityUid tablet = default;
        await Server.WaitAssertion(() =>
        {
            // The test ticker ignores SetGamePreset.
            ProtoId<GamePresetPrototype> insurgency = "Insurgency";
            typeof(GameTicker).GetProperty(nameof(GameTicker.CurrentPreset))!
                .SetValue(Server.System<GameTicker>(), SProtoMan.Index(insurgency));
            SEntMan.EnsureComponent<TacticalMapComponent>(map.Grid.Owner);
            user = SEntMan.SpawnAtPosition("CMMobHuman", map.GridCoords);
            SEntMan.EnsureComponent<CLFMemberComponent>(user);
            var minds = Server.System<SharedMindSystem>();
            var mind = minds.TryGetMind(ServerSession!, out var existing, out _)
                ? existing : minds.CreateMind(ServerSession!.UserId).Owner;
            minds.TransferTo(mind, user);
            Server.System<SharedRoleSystem>().MindAddJobRole(mind, silent: true, jobPrototype: "AU14JobCLFGuerilla");
            fighter = SEntMan.SpawnAtPosition("CMMobHuman", map.GridCoords);
            outsider = SEntMan.SpawnAtPosition("CMMobHuman", map.GridCoords);
            SEntMan.EnsureComponent<SquadLeaderComponent>(outsider);
            var oldTracker = SEntMan.EnsureComponent<SquadLeaderTrackerComponent>(user);
            oldTracker.ManualMode = true;
            oldTracker.Target = fighter;
            var hands = Server.System<SharedHandsSystem>();
            var card = SEntMan.SpawnAtPosition("AU14IDCardCLFCivilian", map.GridCoords);
            Assert.That(hands.TryPickup(fighter, card), Is.True);
            var id = SEntMan.GetComponent<IdCardComponent>(card);
            var civilianTitle = id.LocalizedJobTitle;
            SEntMan.EnsureComponent<CLFMemberComponent>(fighter);
            Server.PlayerMan.SetAttachedEntity(other, fighter);
            var apply = Server.System<InsurgencyFactionApplySystem>();
            apply.ApplyFaction(new FactionDefinition());
            apply.ApplyFaction(new FactionDefinition());

            Server.System<SquadSystem>().UpdateSquadTitle(fighter);
            Assert.That(id.LocalizedJobTitle, Is.EqualTo(civilianTitle));
            SEntMan.EventBus.RaiseLocalEvent(user, new LeaderTrackerSelectTargetEvent(SEntMan.GetNetEntity(fighter), "SquadLeader"));
            Assert.That(oldTracker.Target, Is.Null);
            Assert.That(oldTracker.ManualMode, Is.False);
            tablet = hands.EnumerateHeld(user).Single(uid => SEntMan.HasComponent<MarineCommunicationsComputerComponent>(uid));
            Assert.That(SEntMan.HasComponent<TacticalMapComputerComponent>(tablet), Is.True);
            Assert.That(hands.EnumerateHeld(user).Count(uid => SEntMan.HasComponent<InsurgencyCellKitComponent>(uid)), Is.EqualTo(1));
            Assert.That(Server.System<CMUUserWhitelistUISystem>().CanUse(tablet, user), Is.True);
            Assert.That(Server.System<CMUUserWhitelistUISystem>().CanUse(tablet, fighter), Is.False);
            Assert.That(Server.System<SquadSystem>().AreInSameSquad(user, fighter), Is.True);
            Assert.That(SEntMan.HasComponent<SquadLeaderComponent>(user), Is.True);
            Assert.That(SEntMan.HasComponent<SquadLeaderTrackerComponent>(fighter), Is.True);
            Assert.That(SEntMan.GetComponent<CMUAnnouncementGroupMemberComponent>(fighter).Groups,
                Does.Contain(SEntMan.GetComponent<CMUGroupAnnouncerComponent>(tablet).Group));
            var ui = Server.System<SharedUserInterfaceSystem>();
            Assert.That(Server.System<ActivatableUISystem>().InteractUI(fighter, tablet), Is.False);
            SEntMan.EventBus.RaiseLocalEvent(tablet, new UseInHandEvent(user));
            Assert.That(ui.IsUiOpen(tablet, MarineCommunicationsComputerUI.Key, user), Is.True);
            var alerts = Server.System<AlertsSystem>();
            ProtoId<AlertPrototype> compass = "SquadTracker";
            Server.System<SquadLeaderTrackerSystem>().Update(0);
            Assert.That(alerts.IsShowingAlert(user, compass), Is.True);
            alerts.ActivateAlert(user, SProtoMan.Index(compass));
            Assert.That(ui.IsUiOpen(user, SquadLeaderTrackerUI.Key), Is.True);
        });
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            var commander = ToClientUid(user);
            var member = ToClientUid(fighter);
            var stranger = ToClientUid(outsider);
            var hud = Client.System<MarineSystem>();
            Assert.That(CEntMan.HasComponent<SquadLeaderComponent>(commander), Is.True);
            Assert.That(CEntMan.HasComponent<RuMCCellCommanderComponent>(commander), Is.True);
            // The overlay asks for the same icon for the commander and every friendly viewer.
            Assert.That(hud.GetMarineIcon(commander).Icon, Is.Null);
            Assert.That((hud.GetMarineIcon(stranger).Icon as SpriteSpecifier.Rsi)?.RsiState, Is.EqualTo("hudsquad_leader_a"));
            Assert.That(hud.CanSeeSquadMarkers(member, commander), Is.True);
            Assert.That(hud.CanSeeSquadMarkers(stranger, commander), Is.False);
            Assert.That(hud.CanSeeSquadMarkers(stranger, member), Is.False);
            Assert.That(hud.CanSeeSquadMarkers(null, commander), Is.False);
            Assert.That(hud.CanSeeSquadMarkers(member, stranger), Is.True);
            foreach (var speaker in new[] { commander, member })
            {
                Assert.That(CEntMan.HasComponent<SquadMemberComponent>(speaker), Is.True);
                var squads = Client.System<SquadSystem>();
                Assert.That(squads.TryGetSquadMemberColor(speaker, out _), Is.False);
                Assert.That(squads.TryGetSquadMemberColor(speaker, out _, accessible: true), Is.False);
            }
        });
        await Server.WaitAssertion(() =>
        {
            var ui = Server.System<SharedUserInterfaceSystem>();
            var board = Server.System<InsurgentBoardSystem>();
            var tracker = Server.System<SquadLeaderTrackerSystem>();
            var target = SEntMan.GetNetEntity(fighter);
            Assert.That(ui.IsUiOpen(tablet, MarineCommunicationsComputerUI.Key, user), Is.True);
            ui.RaiseUiMessage(tablet, MarineCommunicationsComputerUI.Key,
                new MarineCommunicationsOpenMapMsg { Actor = user });
            Assert.That(ui.IsUiOpen(tablet, TacticalMapComputerUi.Key, user), Is.True);
            var surface = SEntMan.SpawnAtPosition(InsurgentBoardSystem.BoardPrototype, map.GridCoords);
            CheckCellMap(tablet, surface, user, fighter, outsider);
            ui.RaiseUiMessage(tablet, MarineCommunicationsComputerUI.Key,
                new MarineCommunicationsComputerMsg("Hold position") { Actor = user });
            Assert.That(ui.IsUiOpen(tablet, MarineCommunicationsComputerUI.Key), Is.False);

            ui.RaiseUiMessage(user, SquadLeaderTrackerUI.Key,
                new SquadLeaderTrackerAssignFireteamMsg(target, 2) { Actor = user });
            ui.RaiseUiMessage(user, SquadLeaderTrackerUI.Key,
                new SquadLeaderTrackerPromoteFireteamLeaderMsg(target) { Actor = user });
            Assert.That(tracker.CMUGetFireteam(fighter), Is.EqualTo(2));
            Assert.That(SEntMan.HasComponent<FireteamLeaderComponent>(fighter), Is.True);
            ui.RaiseUiMessage(user, SquadLeaderTrackerUI.Key,
                new SquadLeaderTrackerSetFireteamNicknameMsg(2, "North") { Actor = user });
            Assert.That(board.DescribeSquads().Single(), Does.Contain("North"));

            var component = SEntMan.GetComponent<SquadLeaderTrackerComponent>(user);
            var own = (SquadLeaderTrackerComponentState)SEntMan.GetComponentState(SEntMan.EventBus, component, ServerSession, GameTick.Zero)!;
            var remote = (SquadLeaderTrackerComponentState)SEntMan.GetComponentState(SEntMan.EventBus, component, other, GameTick.Zero)!;
            Assert.That(own.Fireteams.Fireteams[2]?.Nickname, Is.EqualTo("North"));
            Assert.That(remote.Fireteams.Fireteams[2], Is.Null);
            Assert.That(remote.Fireteams.SquadLeaderId, Is.Null);
            var request = new BoundUserInterfaceMessageAttempt(fighter, user, SquadLeaderTrackerUI.Key,
                new SquadLeaderTrackerSetFireteamNicknameMsg(2, "West"));
            SEntMan.EventBus.RaiseLocalEvent(user, ref request);
            Assert.That(request.Cancelled, Is.True);

            var fighterTracker = SEntMan.GetComponent<SquadLeaderTrackerComponent>(fighter);
            fighterTracker.Mode = "FireteamLeader";
            fighterTracker.Target = user;
            ui.RaiseUiMessage(user, SquadLeaderTrackerUI.Key,
                new SquadLeaderTrackerUnassignFireteamMsg(target) { Actor = user });
            Assert.That(tracker.CMUGetFireteam(fighter), Is.Null);
            Assert.That(SEntMan.HasComponent<FireteamLeaderComponent>(fighter), Is.False);
            Assert.That(fighterTracker.Target, Is.Null);
            Assert.That(fighterTracker.Mode?.Id, Is.EqualTo("SquadLeader"));
            ui.RaiseUiMessage(user, SquadLeaderTrackerUI.Key,
                new SquadLeaderTrackerAssignFireteamMsg(target, 2) { Actor = user });
            ui.RaiseUiMessage(user, SquadLeaderTrackerUI.Key,
                new SquadLeaderTrackerPromoteFireteamLeaderMsg(target) { Actor = user });

            var leader = SEntMan.SpawnAtPosition("CMMobHuman", map.GridCoords);
            SEntMan.EnsureComponent<CLFMemberComponent>(leader);
            var command = Server.System<RuMCCellCommandSystem>();
            command.Update(0);
            command.LeaderArrived(leader);
            Assert.That(SEntMan.HasComponent<SquadLeaderComponent>(leader), Is.True);
            Assert.That(Server.System<SharedMarineSystem>().GetMarineIcon(leader).Icon, Is.Null);
            Assert.That(board.IsLeader(user), Is.False);
            Assert.That(SEntMan.HasComponent<SquadLeaderComponent>(user), Is.False);
            Assert.That(Server.System<CMUUserWhitelistUISystem>().CanUse(tablet, user), Is.False);
            Assert.That(Server.System<CMUUserWhitelistUISystem>().CanUse(tablet, leader), Is.True);
            Assert.That(ui.IsUiOpen(tablet, TacticalMapComputerUi.Key, user), Is.False);
            Assert.That(Server.System<SharedHandsSystem>().EnumerateHeld(leader), Is.Empty);
            ui.RaiseUiMessage(user, SquadLeaderTrackerUI.Key,
                new SquadLeaderTrackerUnassignFireteamMsg(target) { Actor = user });
            Assert.That(tracker.CMUGetFireteam(fighter), Is.EqualTo(2));

            Server.System<MobStateSystem>().ChangeMobState(leader, MobState.Dead);
            command.Update(0);
            Assert.That(SEntMan.HasComponent<RuMCCellCommanderComponent>(leader), Is.False);
            Assert.That(board.IsLeader(user), Is.True);
            Assert.That(SEntMan.HasComponent<RuMCCellCommanderComponent>(user), Is.True);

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
            Assert.That(SEntMan.HasComponent<RuMCCellCommanderComponent>(user), Is.False);
            Server.PlayerMan.SetAttachedEntity(ServerSession!, user);
            command.Update(0);
            Assert.That(board.IsLeader(user), Is.True);
            SEntMan.RemoveComponent<CLFMemberComponent>(user);
            command.Update(0);
            Assert.That(board.Commander, Is.Null);
            Assert.That(SEntMan.GetComponent<TacticalMapUserComponent>(user).Clf, Is.False);
            Assert.That(SEntMan.GetComponent<TacticalMapUserComponent>(user).HasSquad, Is.False);
            Assert.That(SEntMan.GetComponent<TacticalMapLinesComponent>(user).ClfLines, Is.Empty);
            Assert.That(SEntMan.GetComponent<TacticalMapLabelsComponent>(user).ClfLabels, Is.Empty);
            SEntMan.EnsureComponent<CLFMemberComponent>(user);
            command.Update(0);
            Assert.That(SEntMan.GetComponent<TacticalMapUserComponent>(user).Clf, Is.True);
            Assert.That(SEntMan.GetComponent<TacticalMapLinesComponent>(user).ClfLines, Is.Not.Empty);
            Assert.That(board.IsLeader(user), Is.True);
            Assert.That(SEntMan.EntityQuery<InsurgencyCellKitComponent>().Count(), Is.EqualTo(1));
            Assert.That(board.DescribeSquads().Single(), Does.Contain("North"));
            Assert.That(SEntMan.EntityQuery<CMUGroupAnnouncerComponent>().Count(a => a.Group == "RuMCCell"), Is.EqualTo(1));
            SEntMan.RemoveComponent<CLFMemberComponent>(fighter);
            command.Update(0);
            Assert.That(Server.System<SquadSystem>().AreInSameSquad(user, fighter), Is.False);
            Assert.That(SEntMan.HasComponent<FireteamLeaderComponent>(fighter), Is.False);
            Assert.That(SEntMan.GetComponent<CMUAnnouncementGroupMemberComponent>(fighter).Groups, Does.Not.Contain("RuMCCell"));
            Server.PlayerMan.SetAttachedEntity(other, null);
        });
        await Pair.RunUntilSynced();
    }

    [Test]
    public async Task RecruitKeepsTheManifestRecord()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            // The test ticker ignores SetGamePreset.
            ProtoId<GamePresetPrototype> insurgency = "Insurgency";
            typeof(GameTicker).GetProperty(nameof(GameTicker.CurrentPreset))!
                .SetValue(Server.System<GameTicker>(), SProtoMan.Index(insurgency));

            const string job = "AU14JobCivilianEngineer";
            var records = Server.System<StationRecordsSystem>();
            var station = SEntMan.Spawn();
            SEntMan.EnsureComponent<StationRecordsComponent>(station);
            var key = records.AddRecordEntry(station, new GeneralStationRecord
            {
                Name = "Recruit",
                JobTitle = "Engineer",
                JobPrototype = job,
            });

            var recruit = SEntMan.SpawnAtPosition("CMMobHuman", map.GridCoords);
            var card = SEntMan.SpawnAtPosition("AU14IDCardCLFCivilian", map.GridCoords);
            SEntMan.EnsureComponent<StationRecordKeyStorageComponent>(card);
            records.SetIdKey(card, key);
            Assert.That(Server.System<SharedHandsSystem>().TryPickupAnyHand(recruit, card), Is.True);
            Server.PlayerMan.SetAttachedEntity(ServerSession!, recruit);

            var squads = Server.System<SquadSystem>();
            var command = Server.System<RuMCCellCommandSystem>();
            Assert.That(squads.TryEnsureSquad("SquadAlpha", out var alpha), Is.True);
            var alphaName = SEntMan.GetComponent<MetaDataComponent>(alpha).EntityName;
            squads.AssignSquad(recruit, (alpha.Owner, alpha.Comp), null);
            CheckRecord(alphaName);

            SEntMan.EnsureComponent<CLFMemberComponent>(recruit);
            command.Update(0);
            Assert.That(squads.IsInSquad(recruit, "SquadCLF"), Is.True);
            CheckRecord(alphaName);

            SEntMan.RemoveComponent<CLFMemberComponent>(recruit);
            command.Update(0);
            Assert.That(squads.TryGetMemberSquad(recruit, out _), Is.False);
            CheckRecord(alphaName);

            // An ID console unassigning a recruit must still show in the manifest.
            SEntMan.EnsureComponent<CLFMemberComponent>(recruit);
            command.Update(0);
            Assert.That(squads.IsInSquad(recruit, "SquadCLF"), Is.True);
            squads.RemoveSquad(recruit, null);
            CheckRecord(null);
            return;

            void CheckRecord(string? squad)
            {
                Assert.That(records.TryGetRecord<GeneralStationRecord>(key, out var record), Is.True);
                Assert.That(record!.Squad, Is.EqualTo(squad));
                Assert.That(record.SquadColor, Is.EqualTo(squad == null ? (Color?) null : alpha.Comp.Color));
                Assert.That(record.JobTitle, Is.EqualTo("Engineer"));
                Assert.That(record.JobPrototype, Is.EqualTo(job));
            }
        });
    }

    private void CheckCellMap(EntityUid tablet, EntityUid surface, EntityUid commander, EntityUid fighter, EntityUid outsider)
    {
        var ui = Server.System<SharedUserInterfaceSystem>();
        var point = new Vector2i(3, 6);
        var line = new TacticalMapLine(point, new Vector2i(12, 9), Color.Red);
        var board = Server.System<InsurgentBoardSystem>();
        Assert.That(board.CanWriteMap(tablet, commander), Is.True);
        Assert.That(board.CanWriteMap(tablet, fighter), Is.False);
        Assert.That(board.CanReadMap(tablet, outsider), Is.False);

        // A reader on the board must not consume the commander's publication cooldown.
        Assert.That(board.CanReadMap(surface, fighter), Is.True);
        Assert.That(ui.TryOpenUi(surface, TacticalMapComputerUi.Key, fighter), Is.True);
        var computer = SEntMan.GetComponent<TacticalMapComputerComponent>(tablet);
        var next = computer.NextAnnounceAt;
        ui.RaiseUiMessage(surface, TacticalMapComputerUi.Key,
            new TacticalMapUpdateCanvasMsg([], new()) { Actor = fighter });
        Assert.That(computer.NextAnnounceAt, Is.EqualTo(next));

        // The fighter already has the map open. The commander opens their personal copy afterwards.
        SEntMan.EventBus.RaiseLocalEvent(fighter, new OpenTacticalMapActionEvent { Performer = fighter });
        ui.RaiseUiMessage(tablet, TacticalMapComputerUi.Key,
            new TacticalMapUpdateCanvasMsg([line], new() { [point] = "North" }) { Actor = commander });
        SEntMan.EventBus.RaiseLocalEvent(commander, new OpenTacticalMapActionEvent { Performer = commander });
        SEntMan.EventBus.RaiseLocalEvent(outsider, new OpenTacticalMapActionEvent { Performer = outsider });

        foreach (var source in new[] { tablet, fighter, commander })
        {
            Assert.That(SEntMan.GetComponent<TacticalMapLinesComponent>(source).ClfLines, Does.Contain(line));
            Assert.That(SEntMan.GetComponent<TacticalMapLabelsComponent>(source).ClfLabels[point], Is.EqualTo("North"));
        }
        Assert.That(SEntMan.GetComponent<TacticalMapLinesComponent>(outsider).ClfLines, Is.Empty);
        Assert.That(SEntMan.GetComponent<TacticalMapLabelsComponent>(outsider).ClfLabels, Is.Empty);

        var recon = Server.System<CMUTacticalReconstructionSystem>();
        ui.RaiseUiMessage(tablet, TacticalMapComputerUi.Key, new CMUReconViewMessage(Vector2i.Zero) { Actor = commander });
        var scene = recon.BuildSnapshot(tablet, commander)!;
        Assert.That(scene.CanOrder, Is.True);
        ui.RaiseUiMessage(tablet, TacticalMapComputerUi.Key,
            new CMUReconSendMessage(scene.Generation, 1, [new(0, [new(2, 3), new(4, 5)], CMUReconInk.Blue)], [])
                { Actor = commander });
        ui.RaiseUiMessage(fighter, TacticalMapUserUi.Key, new CMUReconViewMessage(Vector2i.Zero) { Actor = fighter });
        var received = recon.BuildSnapshot(fighter, fighter)!;
        Assert.That(received.CanOrder, Is.False);
        Assert.That(received.Orders.Select(order => order.Ink), Does.Contain(CMUReconInk.Blue));
        ui.RaiseUiMessage(outsider, TacticalMapUserUi.Key, new CMUReconViewMessage(Vector2i.Zero) { Actor = outsider });
        Assert.That(recon.BuildSnapshot(outsider, outsider)!.Orders, Is.Empty);
    }
}

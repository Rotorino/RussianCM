using System.Linq;
using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.Insurgency;
using Content.Server.CMU14.Round;
using Content.Shared.CMU14.Insurgency;
using Content.Shared.CMU14.Insurgency.Selection;
using Content.Shared.CMU14.util;

namespace Content.IntegrationTests.CMU14.Radio;

[TestFixture]
public sealed class CMUInsurgencyBallotTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true };

    // RuMC edit start: test factions
    [TestPrototypes]
    private const string Prototypes = """
    - type: cmuInsurgencyFaction
      id: RuMCTestBallotAny
      ballotId: 9001
      opposesAll: true
      ruMCBallot: true
      definition:
        metadata:
          title: Test Ballot Any
    - type: cmuInsurgencyFaction
      id: RuMCTestBallotAvailable
      ballotId: 9002
      ruMCBallot: true
      definition:
        metadata:
          title: Test Ballot Available
          opposedGovforFactions:
          - UPP
    - type: cmuInsurgencyFaction
      id: RuMCTestBallotUnavailable
      ballotId: 9003
      ruMCBallot: true
      definition:
        metadata:
          title: Test Ballot Unavailable
          opposedGovforFactions:
          - USCM
    """;
    // RuMC edit end

    [Test]
    public async Task CellMembersVoteForAnAvailableFactionPrototype()
    {
        var map = await Pair.CreateTestMap();
        var recruits = await Server.AddDummySessions(2);
        await Server.WaitAssertion(() =>
        {
            Server.System<PlatoonSpawnRuleSystem>().SelectedGovforPlatoon = SProtoMan.Index<PlatoonPrototype>("UPP");
            var ballot = Server.System<InsurgencyFactionSelectionSystem>();
            Assert.That(ballot.TryStartBallot(), Is.True);
            var lead = ServerSession!;
            foreach (var member in recruits.Append(lead))
            {
                var body = SEntMan.SpawnEntity("CMMobHuman", map.GridCoords);
                SEntMan.EnsureComponent<InsurgencyPendingFactionSelectionComponent>(body);
                Server.PlayerMan.SetAttachedEntity(member, body);
            }
            // RuMC edit start
            var any = SProtoMan.Index<CMUInsurgencyFactionPrototype>("RuMCTestBallotAny");
            var available = SProtoMan.Index<CMUInsurgencyFactionPrototype>("RuMCTestBallotAvailable");
            var unavailable = SProtoMan.Index<CMUInsurgencyFactionPrototype>("RuMCTestBallotUnavailable");
            Assert.That(ballot.Vote(lead, any.BallotId), Is.True);
            // RuMC edit end
            Assert.That(ballot.Vote(lead, unavailable.BallotId), Is.False);
            // RuMC edit start
            Assert.That(ballot.Vote(recruits[0], available.BallotId), Is.True);
            ballot.SetExclusions(recruits[1], [available.BallotId]);
            Assert.That(ballot.Vote(recruits[1], available.BallotId), Is.False);
            // RuMC edit end
            ballot.SetExclusions(recruits[1], []);
            Assert.That(ballot.Vote(recruits[1], available.BallotId), Is.True); // RuMC edit
        });

        await Pair.RunSeconds(46);
        await Server.WaitAssertion(() =>
        {
            var available = SProtoMan.Index<CMUInsurgencyFactionPrototype>("RuMCTestBallotAvailable"); // RuMC edit
            var active = Server.System<InsurgencyFactionApplySystem>().GetActiveFaction();
            Assert.That(active?.Metadata.Title, Is.EqualTo(FactionMetadata.Localize(available.Definition.Metadata.Title))); // RuMC edit
        });
    }
}

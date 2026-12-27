using System.Linq;
using System.Numerics;
using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.Ops.ThirdParty;
using Content.Shared._RMC14.Dropship;
using Content.Shared._RMC14.Rules;
using Content.Shared.CCVar;
using Content.Shared.CMU14.Ops;
using Content.Shared.Mobs.Systems;
using Content.Shared.Verbs;
using Robust.Shared.GameObjects;
using Robust.Shared.Map;
using Robust.Shared.Timing;

namespace Content.IntegrationTests.CMU14;

public sealed class CMURecoveryShuttleTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = false, Dirty = true };

    [Test]
    public async Task ExtractionFliesToReservedZoneAndReturnsWithOnlyCaller()
    {
        var map = await Pair.CreateTestMap();
        EntityUid caller = default;
        EntityUid other = default;
        EntityUid zone = default;
        EntityUid ship = default;
        await Server.WaitAssertion(() =>
        {
            var request = Loc.GetString("cmu-recovery-request");
            Server.CfgMan.SetCVar(CCVars.FTLCooldown, 1f);
            SEntMan.EnsureComponent<RMCPlanetComponent>(map.MapUid);
            caller = SSpawnAtPosition("CMMobHuman", map.GridCoords);
            other = SSpawnAtPosition("CMMobHuman", map.GridCoords);
            SEntMan.EnsureComponent<CMURecoveryCallerComponent>(caller).Faction = "Test";
            SEntMan.EnsureComponent<CMURecoveryCallerComponent>(other).Faction = "Test";
            var verbs = Server.System<SharedVerbSystem>();
            void Call()
            {
                var call = verbs.GetLocalVerbs(caller, caller, typeof(Verb)).Single(v => v.Text == request);
                verbs.ExecuteVerb(call, caller, caller);
            }
            Call(); // There is no designated pad yet. This must not spend the call.
            zone = SSpawnAtPosition("CMDropshipDestination", map.GridCoords.Offset(new Vector2(40, 0)));
            Call();
            var ships = SEntMan.EntityQueryEnumerator<CMURecoveryShuttleComponent>();
            Assert.That(ships.MoveNext(out ship, out var pickup), Is.True);
            Assert.That(pickup!.Caller, Is.EqualTo(caller));
            Assert.That(pickup.LandingZone, Is.EqualTo(zone));
            Assert.That(pickup.Phase, Is.EqualTo(RecoveryPhase.Inbound));
            Assert.That(verbs.GetLocalVerbs(other, other, typeof(Verb)).Any(v => v.Text == request), Is.False);
        });
        await Pair.RunTicksSync(Pair.SecondsToTicks(22));
        await Server.WaitAssertion(() =>
        {
            var board = Loc.GetString("cmu-recovery-board");
            var pickup = SComp<CMURecoveryShuttleComponent>(ship);
            Assert.That(pickup.Phase, Is.EqualTo(RecoveryPhase.Boarding));
            Assert.That(pickup.Departure - Server.ResolveDependency<IGameTiming>().CurTime,
                Is.InRange(TimeSpan.FromSeconds(414), TimeSpan.FromMinutes(7)));
            Assert.That(SComp<TransformComponent>(ship).MapUid, Is.EqualTo(map.MapUid));
            var doors = SEntMan.EntityQueryEnumerator<CMURecoveryHatchComponent>();
            Assert.That(doors.MoveNext(out var door, out _), Is.True);
            var transform = Server.System<SharedTransformSystem>();
            transform.SetCoordinates(caller, SComp<TransformComponent>(door).Coordinates);
            transform.SetCoordinates(other, SComp<TransformComponent>(door).Coordinates);
            var verbs = Server.System<SharedVerbSystem>();
            Assert.That(verbs.GetLocalVerbs(door, other, typeof(Verb)).Any(v => v.Text == board), Is.False);
            var depart = verbs.GetLocalVerbs(door, caller, typeof(Verb)).Single(v => v.Text == board);
            verbs.ExecuteVerb(depart, caller, door);
            Assert.That(pickup.Boarded, Is.True);
            transform.SetCoordinates(other, SComp<TransformComponent>(pickup.Seat).Coordinates);
        });
        await Pair.RunTicksSync(Pair.SecondsToTicks(22));
        await Server.WaitAssertion(() =>
        {
            Assert.That(SComp<CMURecoveryShuttleComponent>(ship).Phase, Is.EqualTo(RecoveryPhase.Complete));
            Assert.That(SComp<TransformComponent>(caller).GridUid, Is.EqualTo(ship));
            Assert.That(SComp<TransformComponent>(caller).MapUid, Is.Not.EqualTo(map.MapUid));
            Assert.That(SComp<TransformComponent>(other).MapUid, Is.EqualTo(map.MapUid));
            Assert.That(Server.System<MobStateSystem>().IsAlive(caller), Is.True);
            Assert.That(SComp<DropshipDestinationComponent>(zone).Ship, Is.Null);
        });
    }
}

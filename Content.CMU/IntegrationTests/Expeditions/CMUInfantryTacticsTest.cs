using System.Linq;
using System.Numerics;
using System.Reflection;
using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.Expeditions;
using Content.Server.Weapons.Ranged.Systems;
using Content.Shared._RMC14.Attachable.Components;
using Content.Shared._RMC14.Attachable.Systems;
using Content.Shared.CMU14.Expeditions;
using Content.Shared.Damage.Components;
using Content.Shared.Hands.EntitySystems;
using Content.Shared.NPC.Prototypes;
using Content.Shared.NPC.Systems;
using Content.Shared.Weapons.Ranged.Components;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;
using Robust.Shared.Prototypes;

namespace Content.IntegrationTests.CMU14.Expeditions;

[TestFixture]
public sealed class CMUInfantryTacticsTest : GameTest
{
    private static readonly ProtoId<NpcFactionPrototype> EnemyFaction = "GOVFOR";
    private delegate bool AimPoint(EntityUid uid, CMUExpeditionAgentComponent agent, Entity<GunComponent> gun,
        out EntityCoordinates point);

    [Test]
    public async Task RifleSquadGetsOneRealOpticAndLosesItsRangeWhenRemoved()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            Floor(map.Grid, map.Tile.Tile);
            var ai = Server.System<CMUExpeditionAgentSystem>();
            var center = new EntityCoordinates(map.Grid, 8.5f, 8.5f);
            Assert.That(ai.SpawnSquad(center, 10, "rifleman", out var squad), Is.EqualTo(10));
            var aim = Method<AimPoint>("TryAimPoint");
            var count = 0;
            var scoped = 0;
            var query = SEntMan.EntityQueryEnumerator<CMUExpeditionAgentComponent, TransformComponent>();
            var shooters = new List<(EntityUid, CMUExpeditionAgentComponent, EntityCoordinates)>();
            while (query.MoveNext(out var uid, out var agent, out var transform))
                if (transform.GridUid == map.Grid && agent.Squad == squad)
                    shooters.Add((uid, agent, transform.Coordinates));
            foreach (var (uid, agent, position) in shooters)
            {
                var weapon = Weapon(uid);
                var target = Enemy(position.Offset(new Vector2(10, 0)));
                agent.Target = target;
                agent.DarkSightRange = 30;
                if (SEntMan.TryGetComponent<CMUExpeditionWeaponComponent>(weapon, out var equipment)
                    && equipment.IssuedScope is { } scope)
                {
                    scoped++;
                    Assert.That(aim(uid, agent, weapon, out _), Is.True);
                    agent.IncomingFireUntil = SGameTiming.CurTime + TimeSpan.FromSeconds(2);
                    Method<Action<EntityUid, CMUExpeditionAgentComponent, TimeSpan>>("UpdateFireControl")(
                        uid, agent, SGameTiming.CurTime);
                    Assert.That(agent.FireControlVolley, Is.InRange(1, 2));
                    Assert.That(agent.SustainedFire, Is.False);
                    SEntMan.DeleteEntity(scope);
                }
                Assert.That(aim(uid, agent, weapon, out _), Is.False, "An ordinary rifle must not fire at ten tiles.");
                Server.System<SharedTransformSystem>().SetCoordinates(target, position.Offset(new Vector2(9, 0)));
                Assert.That(aim(uid, agent, weapon, out _), Is.True);
                count++;
            }
            Assert.That(count, Is.EqualTo(10));
            Assert.That(scoped, Is.EqualTo(1));
            var marksman = Guard(center, "CMUExpeditionScavengerMarksman");
            marksman.Agent.Target = Enemy(center.Offset(new Vector2(13, 0)));
            Assert.That(aim(marksman.Uid, marksman.Agent, Weapon(marksman.Uid), out _), Is.True);
        });
    }

    [Test]
    public async Task ScopeGoesToTheOnlyEmptyRailWithoutReplacingExistingSights()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            Floor(map.Grid, map.Tile.Tile);
            const string slot = "rmc-aslot-rail";
            var attachments = Server.System<AttachableHolderSystem>();
            var members = new List<EntityUid>();
            var sights = new List<(EntityUid Gun, EntityUid Sight)>();
            for (var i = 0; i < 10; i++)
            {
                var start = new EntityCoordinates(map.Grid, 1.5f + i * 2, 8.5f);
                var (uid, _) = Guard(start, "CMUExpeditionScavengerRich");
                members.Add(uid);
                if (i == 9)
                    break;
                var gun = Weapon(uid).Owner;
                var holder = SEntMan.GetComponent<AttachableHolderComponent>(gun);
                var sight = SEntMan.SpawnAtPosition("RMCAttachmentS6ReflexSight", start);
                Assert.That(attachments.Attach((gun, holder), sight, uid, slot), Is.True);
                sights.Add((gun, sight));
            }
            Method<Action<IReadOnlyList<EntityUid>, IReadOnlyList<string>?>>("IssueRifleScopes")(members, null);
            var last = Weapon(members[^1]).Owner;
            Assert.That(SEntMan.GetComponent<CMUExpeditionWeaponComponent>(last).IssuedScope, Is.Not.Null);
            foreach (var (gun, sight) in sights)
            {
                var holder = SEntMan.GetComponent<AttachableHolderComponent>(gun);
                Assert.That(attachments.TryGetAttachable((gun, holder), slot, out var installed), Is.True);
                Assert.That(installed.Owner, Is.EqualTo(sight));
            }
        });
    }

    [Test]
    public async Task SmgClosesAndFiresAcrossMultipleSteps()
    {
        var map = await Pair.CreateTestMap();
        EntityUid uid = default;
        var start = new EntityCoordinates(map.Grid, 6.5f, 8.5f);
        await Server.WaitAssertion(() =>
        {
            Floor(map.Grid, map.Tile.Tile);
            var guard = Guard(start, "CMUExpeditionScavengerAssault");
            uid = guard.Uid;
            guard.Agent.NextThink = SGameTiming.CurTime;
            var enemy = Enemy(start.Offset(new Vector2(8, 0)));
            guard.Agent.Target = enemy;
            guard.Agent.IncomingFireUntil = SGameTiming.CurTime + TimeSpan.FromSeconds(0.5);
            Method<Action<EntityUid, CMUExpeditionAgentComponent, TimeSpan>>("UpdateFireControl")(
                uid, guard.Agent, SGameTiming.CurTime);
            Assert.That(guard.Agent.FireControlVolley, Is.InRange(1, 3));
            guard.Agent.Target = null;
        });
        await Pair.RunSeconds(4.5f);
        await Server.WaitAssertion(() =>
        {
            var agent = SEntMan.GetComponent<CMUExpeditionAgentComponent>(uid);
            var position = SEntMan.GetComponent<TransformComponent>(uid).Coordinates;
            var status = $"{position}, {agent.State}, {agent.LastFireCheck}, {agent.SpacingDecision}, " +
                $"{agent.ExposedSteps} steps, {agent.TotalMovingShots} shots";
            Assert.That(agent.ExposedSteps, Is.GreaterThanOrEqualTo(2), status);
            Assert.That(position.X, Is.GreaterThan(start.X + 1.25f), status);
            Assert.That(agent.TotalMovingShots, Is.Positive, status);
        });
    }

    [Test]
    public async Task IndependentShootersCanStrafeButOrdersAndCoveringFireTakePriority()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            Floor(map.Grid, map.Tile.Tile);
            var move = Method<Func<EntityUid, CMUExpeditionAgentComponent, TimeSpan, bool>>("UpdateExposedMovement");
            var now = SGameTiming.CurTime;
            foreach (var y in new[] { 4.5f, 11.5f })
            {
                var start = new EntityCoordinates(map.Grid, 6.5f, y);
                var (uid, agent) = Guard(start, y < 5 ? "CMUExpeditionScavenger" : "CMUExpeditionScavengerSniper");
                agent.Squad = 21;
                agent.Target = Enemy(start.Offset(new Vector2(7, 0)));
                agent.LastSeen = SEntMan.GetComponent<TransformComponent>(agent.Target.Value).Coordinates;
                agent.ForgetAt = now + agent.MemoryDuration;
                agent.FirstContact = now - TimeSpan.FromSeconds(1);
                agent.LastShotAt = now;
                agent.LastFiredWeapon = Weapon(uid).Owner;
                agent.State = CMUExpeditionAgentState.Engage;
                agent.HoldPosition = true;
                Assert.That(move(uid, agent, now), Is.False);
                agent.HoldPosition = false;
                agent.CoveringShooter = uid;
                Assert.That(move(uid, agent, now), Is.False);
                agent.CoveringShooter = null;
                Assert.That(move(uid, agent, now), Is.True, $"{agent.ExposureMovementDecision} {agent.VisionDecision}");
                Assert.That(agent.SpacingDestination, Is.Not.Null);
                Assert.That(Math.Abs(agent.SpacingDestination!.Value.Y - y), Is.GreaterThan(0.6f));
            }
        });
    }

    [Test]
    public async Task SmoothingKeepsSoftDangerDetourUntilEvidenceExpires()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            Floor(map.Grid, map.Tile.Tile);
            var start = new EntityCoordinates(map.Grid, 4.5f, 8.5f);
            var (uid, agent) = Guard(start);
            var build = Method<Func<EntityUid, CMUExpeditionAgentComponent, EntityCoordinates, bool, bool, bool>>("BuildTacticalRoute");
            var destination = start.Offset(new Vector2(3, 0));
            var danger = start.Offset(Vector2.UnitX);
            agent.KnownDanger.Add(new CMUExpeditionDanger(danger, SGameTiming.CurTime + TimeSpan.FromSeconds(2), 4, 1));
            Assert.That(build(uid, agent, destination, false, false), Is.True);
            Assert.That(agent.Route.Any(point => Math.Abs(point.Y - start.Y) > 0.5f), Is.True,
                "The direct corridor is passable, but skips an intentional detour.");
            Assert.That(agent.Route.Last(), Is.EqualTo(destination));
            agent.KnownDanger[0] = agent.KnownDanger[0] with { Until = SGameTiming.CurTime };
            Assert.That(build(uid, agent, destination, false, false), Is.True);
            Assert.That(agent.Route, Is.EqualTo(new[] { destination }));
        });
    }

    [Test]
    public async Task SquadSpreadsAroundAnActivePathButCanStillShareTheOnlyHall()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            Floor(map.Grid, map.Tile.Tile);
            var start = new EntityCoordinates(map.Grid, 4.5f, 8.5f);
            var (uid, agent) = Guard(start);
            var (_, buddy) = Guard(start.Offset(Vector2.UnitX));
            agent.Squad = buddy.Squad = 44;
            Method<Action<TimeSpan>>("UpdateSquadPlans")(SGameTiming.CurTime + TimeSpan.FromSeconds(2));
            var destination = start.Offset(new Vector2(5, 0));
            var build = Method<Func<EntityUid, CMUExpeditionAgentComponent, EntityCoordinates, bool, bool, bool>>("BuildTacticalRoute");
            buddy.TrafficGoal = destination;
            buddy.TrafficActiveUntil = SGameTiming.CurTime + TimeSpan.FromSeconds(1);
            Assert.That(build(uid, agent, destination, false, false), Is.True);
            Assert.That(agent.Route.Any(point => Math.Abs(point.Y - start.Y) > 0.5f), Is.True);
            buddy.TrafficActiveUntil = SGameTiming.CurTime;
            Assert.That(build(uid, agent, destination, false, false), Is.True);
            Assert.That(agent.Route, Is.EqualTo(new[] { destination }));

            for (var x = 0; x < 24; x++)
            foreach (var y in new[] { 7.5f, 9.5f })
                SEntMan.SpawnAtPosition("CMUExpeditionHull", new EntityCoordinates(map.Grid, x + 0.5f, y));
            Server.System<CMUExpeditionAgentSystem>().Update(0);
            buddy.TrafficActiveUntil = SGameTiming.CurTime + TimeSpan.FromSeconds(1);
            Assert.That(build(uid, agent, destination, false, false), Is.True);
            Assert.That(agent.Route, Is.EqualTo(new[] { destination }));
        });
    }

    [Test]
    public async Task RetreatAvoidsShelterAcrossAnObservedFireLane()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            Floor(map.Grid, map.Tile.Tile);
            var start = new EntityCoordinates(map.Grid, 6.5f, 8.5f);
            var (uid, agent) = Guard(start);
            agent.LastSeen = start.Offset(new Vector2(9, 0));
            agent.ForgetAt = SGameTiming.CurTime + agent.MemoryDuration;
            SEntMan.SpawnAtPosition("CMUExpeditionHull", start.Offset(new Vector2(1, 1)));
            SEntMan.SpawnAtPosition("CMUExpeditionHull", start.Offset(new Vector2(1, -2)));
            var find = Method<Func<EntityUid, CMUExpeditionAgentComponent, TransformComponent, bool,
                (EntityCoordinates Anchor, EntityCoordinates? Peek)?>>("FindPosition");
            var transform = SEntMan.GetComponent<TransformComponent>(uid);
            var near = find(uid, agent, transform, true);
            Assert.That(near?.Anchor.Y, Is.GreaterThan(start.Y));
            agent.KnownFireLanes.Add(new CMUExpeditionFireLane(start.Offset(new Vector2(-8, 0.5f)),
                start.Offset(new Vector2(8, 0.5f)), agent.ForgetAt, 12, 0.4f));
            var safe = find(uid, agent, transform, true);
            Assert.That(safe?.Anchor.Y, Is.LessThan(start.Y), "A safe endpoint alone cannot certify its approach.");
            Assert.That(agent.LastSearchCells, Is.LessThanOrEqualTo(256));
        });
    }

    [Test]
    public async Task LateExplosivesNeedPressureAndAVisibleClusterWithAClearBlastArea()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            Floor(map.Grid, map.Tile.Tile);
            var start = new EntityCoordinates(map.Grid, 6.5f, 8.5f);
            var (uid, agent) = Guard(start);
            var point = start.Offset(new Vector2(8, 0));
            var enemy = Enemy(point);
            var grenade = Method<Func<EntityUid, bool, EntityUid?>>("Grenade")(uid, false);
            Assert.That(grenade, Is.Not.Null);
            var blast = Method<Func<EntityUid, CMUExpeditionAgentComponent, EntityUid, EntityCoordinates?>>("BlastPoint");
            agent.FirstContact = SGameTiming.CurTime - TimeSpan.FromSeconds(20);
            agent.ThreatSectors[0] = new CMUExpeditionThreat(enemy, point, 1);
            agent.VisibleThreats.Add(point);
            agent.VisibleThreats.Add(point.Offset(Vector2.UnitY));
            Assert.That(blast(uid, agent, grenade!.Value), Is.Null);
            agent.IncomingFireUntil = SGameTiming.CurTime + TimeSpan.FromSeconds(1);
            Assert.That(blast(uid, agent, grenade.Value), Is.Not.Null);
            agent.VisibleThreats.RemoveAt(1);
            Assert.That(blast(uid, agent, grenade.Value), Is.Null);
            agent.VisibleThreats.Add(point.Offset(Vector2.UnitY));
            Guard(point.Offset(new Vector2(0, -2)));
            Assert.That(blast(uid, agent, grenade.Value), Is.Null, "A friendly in the blast area must veto the throw.");
        });
    }

    [Test]
    public async Task PinnedGuardScreensAWithdrawalDuringExplosiveCooldownWithoutDuplicatingSmoke()
    {
        var map = await Pair.CreateTestMap();
        EntityUid uid = default;
        var start = new EntityCoordinates(map.Grid, 9.5f, 8.5f);
        await Server.WaitAssertion(() =>
        {
            Floor(map.Grid, map.Tile.Tile);
            var (guard, agent) = Guard(start);
            uid = guard;
            var (other, buddy) = Guard(start.Offset(new Vector2(0, 4)));
            agent.Squad = buddy.Squad = 72;
            var now = SGameTiming.CurTime;
            var available = Method<Func<EntityUid, CMUExpeditionAgentComponent, TimeSpan, bool, bool>>("GrenadeDecisionAvailable");
            var run = Method<Func<EntityUid, CMUExpeditionAgentComponent, bool, float, bool, TimeSpan, bool>>("RunPlan");
            agent.NextGrenade = buddy.NextGrenade = now;
            agent.SquadGrenadeReady = buddy.SquadGrenadeReady = now + TimeSpan.FromSeconds(20);
            agent.PlanningEnabled = true;
            agent.LastSeen = start.Offset(new Vector2(8, 0));
            agent.LastContact = now;
            agent.ForgetAt = now + agent.MemoryDuration;
            agent.IncomingFireUntil = now + TimeSpan.FromSeconds(2);
            agent.VisibleThreats.Add(agent.LastSeen.Value);
            Assert.That(available(uid, agent, now, false), Is.False);
            agent.LastContactWasMelee = true;
            Assert.That(run(uid, agent, true, agent.HealDamage, false, now), Is.False);
            agent.LastContactWasMelee = false;
            agent.NextPlan = now;
            Assert.That(run(uid, agent, true, 0, false, now), Is.False, "Healthy single-contact duel.");
            agent.NextPlan = now;
            Assert.That(run(uid, agent, true, agent.HealDamage, false, now), Is.True);
            Assert.That(agent.Action, Is.EqualTo(CMUTacticalAction.ThrowGrenade));
            Assert.That(agent.SmokeGrenade, Is.True);
            Assert.That(agent.GrenadeTarget?.X, Is.InRange(start.X + 1, start.X + 7));
            Assert.That(agent.SmokeWithdrawalDestination?.X, Is.LessThan(start.X));
            Assert.That(available(other, buddy, now, true), Is.False);
            agent.NextThink = now;
        });
        await Pair.RunSeconds(3);
        await Server.WaitAssertion(() =>
        {
            var agent = SEntMan.GetComponent<CMUExpeditionAgentComponent>(uid);
            Assert.That(agent.SmokesThrown, Is.EqualTo(1), agent.GrenadeDecision);
            Assert.That(agent.LastBlast, Is.EqualTo(TimeSpan.Zero));
            Assert.That(SEntMan.GetComponent<TransformComponent>(uid).Coordinates.X, Is.LessThan(start.X));
        });
    }

    [Test]
    public async Task GunnerWaitsForAFiringAssignmentBeforeBracingInTheOpen()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            Floor(map.Grid, map.Tile.Tile);
            var (uid, agent) = Guard(new EntityCoordinates(map.Grid, 6.5f, 8.5f), "CMUExpeditionScavengerMachinegunner");
            var configure = Method<Action<EntityUid, CMUExpeditionAgentComponent, Entity<GunComponent>>>("ConfigureEquipment");
            agent.LastHit = SGameTiming.CurTime - TimeSpan.FromSeconds(3);
            agent.State = CMUExpeditionAgentState.Guard;
            agent.NextEquipmentAction = SGameTiming.CurTime;
            configure(uid, agent, Weapon(uid));
            Assert.That(agent.WeaponDecision, Is.Not.EqualTo("bipod-deployment-requested"));
            agent.Duty = CMUSquadDuty.Overwatch;
            agent.NextEquipmentAction = SGameTiming.CurTime;
            configure(uid, agent, Weapon(uid));
            Assert.That(agent.WeaponDecision, Is.EqualTo("bipod-deployment-requested"));
        });
    }

    [Test]
    public async Task FlareIlluminatesRecentGunfireWithoutAcquiringAShooter()
    {
        var map = await Pair.CreateTestMap();
        EntityUid uid = default;
        await Server.WaitAssertion(() =>
        {
            Floor(map.Grid, map.Tile.Tile);
            var start = new EntityCoordinates(map.Grid, 6.5f, 8.5f);
            var (guard, agent) = Guard(start);
            uid = guard;
            var run = Method<Func<EntityUid, CMUExpeditionAgentComponent, TimeSpan, bool>>("RunFlare");
            var now = SGameTiming.CurTime;
            agent.LastHit = now - TimeSpan.FromSeconds(3);
            agent.GuardAnchor = null;
            agent.MinimumSightLight = 100;
            agent.HeardKind = "gunfire";
            agent.HeardPoint = start.Offset(new Vector2(8, 0));
            agent.HeardAt = now - TimeSpan.FromSeconds(6);
            agent.HeardUntil = now + TimeSpan.FromSeconds(4);
            agent.NextFlare = now;
            Assert.That(run(uid, agent, now), Is.False, "Stale gunfire.");
            agent.HeardAt = agent.NextFlare = now;
            Assert.That(run(uid, agent, now), Is.True);
            Assert.That(agent.FlareDestination, Is.EqualTo(start.Offset(new Vector2(6, 0))));
            Assert.That(agent.Target, Is.Null);
            Assert.That(agent.LastSeen, Is.Null);
            agent.NextThink = now;
        });
        await Pair.RunSeconds(2);
        await Server.WaitAssertion(() =>
        {
            var agent = SEntMan.GetComponent<CMUExpeditionAgentComponent>(uid);
            Assert.That(agent.FlaresUsed, Is.EqualTo(1));
            Assert.That(agent.LastShotAt, Is.EqualTo(TimeSpan.Zero));
        });
    }

    private (EntityUid Uid, CMUExpeditionAgentComponent Agent) Guard(EntityCoordinates start,
        string prototype = "CMUExpeditionScavenger")
    {
        var uid = SEntMan.SpawnAtPosition(prototype, start);
        var agent = SEntMan.GetComponent<CMUExpeditionAgentComponent>(uid);
        agent.Home = start;
        agent.DarkSightRange = 30;
        agent.NextThink = TimeSpan.MaxValue;
        agent.NextGrenade = TimeSpan.MaxValue;
        agent.PlanningEnabled = false;
        return (uid, agent);
    }

    private EntityUid Enemy(EntityCoordinates point)
    {
        var uid = SEntMan.SpawnAtPosition("CMMobHuman", point);
        SEntMan.AddComponent<GodmodeComponent>(uid);
        var gun = SEntMan.SpawnAtPosition("CMUExpeditionSidearm", point);
        Assert.That(Server.System<SharedHandsSystem>().TryPickupAnyHand(uid, gun), Is.True);
        Server.System<NpcFactionSystem>().AddFaction(uid, EnemyFaction);
        return uid;
    }

    private Entity<GunComponent> Weapon(EntityUid uid)
    {
        Assert.That(Server.System<GunSystem>().TryGetGun(uid, out var gun), Is.True);
        return gun;
    }

    private T Method<T>(string name) where T : Delegate =>
        typeof(CMUExpeditionAgentSystem).GetMethod(name, BindingFlags.Instance | BindingFlags.NonPublic)!
            .CreateDelegate<T>(Server.System<CMUExpeditionAgentSystem>());

    private void Floor(Entity<MapGridComponent> grid, Tile tile)
    {
        var tiles = new List<(Vector2i, Tile)>();
        for (var x = 0; x < 24; x++)
        for (var y = 0; y < 18; y++)
            tiles.Add((new Vector2i(x, y), tile));
        Server.System<SharedMapSystem>().SetTiles(grid, tiles);
    }
}

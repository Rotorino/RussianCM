using System.Linq;
using System.Numerics;
using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.Xenomorphs.Packs;
using Content.Server.CMU14.Xenomorphs.Runner;
using Content.Shared._RMC14.Actions;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Vehicle;
using Content.Shared._RMC14.Xenonids.Hive;
using Content.Shared._RMC14.Xenonids.Acid;
using Content.Shared._RMC14.Xenonids.Plasma;
using Content.Shared._RMC14.Xenonids.ScissorCut;
using Content.Shared.Actions;
using Content.Shared.CMU14.Expeditions;
using Content.Shared.Damage;
using Content.Shared.Damage.Systems;
using Content.Shared.Vehicle.Components;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;
using VehicleSystem = Content.Shared.Vehicle.Systems.VehicleSystem;

namespace Content.IntegrationTests.CMU14.Xenomorphs;

public sealed class CMUXenoZoneCombatTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = false, Dirty = true };

    [TestCase(4, 4)]
    [TestCase(6, 3)]
    [TestCase(8, 7)]
    public void CompactScreensFitRoomsAndKeepExits(int width, int height)
    {
        var nav = new CMUPackTerrainComponent { PreferredLayout = "Compact" };
        for (var x = 0; x < width; x++)
        for (var y = 0; y < height; y++)
            nav.Ground.Add(new Vector2i(x, y));
        for (var y = 0; y < height; y++) nav.CavernWalls.Add(new Vector2i(-1, y));
        nav.Trail.Add(new Vector2i(width / 2, height / 2));
        nav.NoResin.Add(new Vector2i(width - 1, 1));
        CMUXenoPackSystem.PlanCompounds(nav);
        Assert.That(nav.Modules.Count, Is.Positive);
        Assert.That(nav.Planned.IsSubsetOf(nav.Ground), Is.True);
        Assert.That(nav.Planned.Overlaps(nav.Exclusion), Is.False);
        var reached = new HashSet<Vector2i>();
        var queue = new Queue<Vector2i>();
        queue.Enqueue(new Vector2i(width - 1, 1));
        while (queue.TryDequeue(out var tile))
        {
            if (!nav.Ground.Contains(tile) || nav.Planned.Contains(tile) || !reached.Add(tile)) continue;
            foreach (var d in new Vector2i[] { new(1,0), new(-1,0), new(0,1), new(0,-1) }) queue.Enqueue(tile + d);
        }
        Assert.That(reached.Count + nav.Planned.Count, Is.EqualTo(nav.Ground.Count));
    }

    [Test]
    public async Task LargeZoneDistributesWorkAndAssaultSurvivesContact()
    {
        var map = await Pair.CreateTestMap();
        var members = new List<EntityUid>();
        AdminXenoPack? pack = null;
        var goal = new Vector2i(38, 0);
        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            for (var x = -52; x <= 52; x++)
            for (var y = -12; y <= 12; y++)
                maps.SetTile(map.Grid, map.Grid.Comp, new Vector2i(x, y), map.Tile.Tile);
            var ai = Server.System<CMUXenoPackSystem>();
            Assert.That(ai.DeployPack(map.Grid, new Vector2i(-32, 0), "Warrior", 6, ref pack), Is.EqualTo(6));
            var query = SEntMan.EntityQueryEnumerator<CMUAdminXenoComponent>();
            while (query.MoveNext(out var uid, out var member))
                if (member.Pack == pack) members.Add(uid);
            Assert.That(ai.OrderPack(pack!, members, CMUXenoOrder.SetZone, default, "Auto", 64, true, true), Is.True);
            var zone = pack!.Zone!;
            Assert.That(zone.Construction!.Planned.Any(p => p.X < -15), Is.True);
            Assert.That(zone.Construction.Planned.Any(p => p.X > 15), Is.True);
            Assert.That(zone.Posts.Count, Is.GreaterThan(2));
        });
        await Pair.RunSeconds(2);
        await Server.WaitAssertion(() =>
        {
            Assert.That(members.Select(u => SEntMan.GetComponent<CMUAdminXenoComponent>(u).PatrolGoal)
                .Distinct().Count(), Is.GreaterThanOrEqualTo(2));
            var ai = Server.System<CMUXenoPackSystem>();
            Assert.That(ai.OrderPack(pack!, members, CMUXenoOrder.Assault, goal, "Auto", 96), Is.True);
            var shooter = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(map.Grid, -25, 0));
            SEntMan.EnsureComponent<MarineComponent>(shooter).Faction = "govfor";
            foreach (var uid in members)
                SEntMan.GetComponent<CMURunnerCombatComponent>(uid).Target = shooter;
        });
        await Pair.RunSeconds(2);
        await Server.WaitAssertion(() =>
        {
            foreach (var uid in members)
            {
                Assert.That(SEntMan.GetComponent<CMUAdminXenoComponent>(uid).Arrived, Is.False);
                var march = SEntMan.GetComponent<CMUXenoMarchComponent>(uid);
                Assert.That(march.Route.Last(), Is.EqualTo(goal));
                if (SEntMan.GetComponent<CMUAdminXenoComponent>(uid).Wing == 1)
                    Assert.That(march.Route.Any(p => Math.Abs(p.Y) >= 4 && (p-goal).LengthSquared <= 81), Is.True);
            }
        });
    }

    [TestCase("CMAirlockRequisitionsLocked", "Warrior")]
    [TestCase("DoorXenoResin", "Warrior")]
    [TestCase("CMBarricadeMetal", "Ravager")]
    [TestCase("CMBarricadeMetal", "Drone")]
    public async Task CrossSingleEntrance(string prototype, string caste)
    {
        var map = await Pair.CreateTestMap();
        EntityUid unit = default, obstacle = default;
        AdminXenoPack? pack = null;
        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            for (var x = -10; x <= 12; x++)
            for (var y = -3; y <= 3; y++)
                if (x != 0 || y == 0)
                    maps.SetTile(map.Grid, map.Grid.Comp, new Vector2i(x, y), map.Tile.Tile);
            var ai = Server.System<CMUXenoPackSystem>();
            Assert.That(ai.DeployPack(map.Grid, new Vector2i(-5,0), caste, 1, ref pack), Is.EqualTo(1));
            var query = SEntMan.EntityQueryEnumerator<CMUAdminXenoComponent>();
            while (query.MoveNext(out var uid, out var member))
                if (member.Pack == pack) unit = uid;
            obstacle = SSpawnAtPosition(prototype, new EntityCoordinates(map.Grid, .5f,.5f));
            if (prototype == "DoorXenoResin")
                Server.System<SharedXenoHiveSystem>().SetHive(obstacle, pack!.Hive);
            Assert.That(ai.OrderPack(pack!, [unit], CMUXenoOrder.Assault, new Vector2i(8,0), "Auto", 22), Is.True);
            Assert.That(pack!.AssaultTerrain!.Ground.Contains(new Vector2i(-5,0)), Is.True);
        });
        var acid = false;
        if (caste == "Drone")
        {
            for (var second = 0; second < 12 && !acid; second++)
            {
                await Pair.RunSeconds(1);
                await Server.WaitAssertion(() => acid = SEntMan.EntityExists(obstacle) &&
                    Server.System<SharedXenoAcidSystem>().IsMelted(obstacle));
            }
            await Pair.RunSeconds(32);
        }
        else
            await Pair.RunSeconds(16);
        await Server.WaitAssertion(() =>
        {
            var at = Server.System<SharedTransformSystem>().GetMoverCoordinates(unit).Position;
            var trace = Server.System<CMURunnerCombatSystem>().RecentDecisions(SEntMan.GetNetEntity(unit)).ToArray();
            TestContext.Progress.WriteLine($"{caste} vs {prototype} reached {at}");
            if (at.X < 2 || caste == "Drone" && !acid) foreach (var line in trace) TestContext.Progress.WriteLine(line);
            Assert.That(at.X, Is.GreaterThan(2));
            if (prototype == "CMBarricadeMetal") Assert.That(SEntMan.EntityExists(obstacle), Is.False);
            if (caste == "Drone") Assert.That(acid, Is.True, "Native corrosion must be active on the barricade.");
            if (prototype == "CMAirlockRequisitionsLocked") Assert.That(trace.Any(line => line.Contains("Pry")), Is.True);
        });
    }

    [Test]
    public async Task WorkersReplaceTheShouldersOfABreachedLine()
    {
        var map = await Pair.CreateTestMap();
        var site = new CMUPackTerrainComponent();
        AdminXenoPack? pack = null;
        var sides = new[] { new Vector2i(0,1), new Vector2i(0,-1) };
        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            for (var x = -8; x <= 8; x++)
            for (var y = -6; y <= 6; y++)
            {
                var tile = new Vector2i(x,y);
                maps.SetTile(map.Grid, map.Grid.Comp, tile, map.Tile.Tile);
                site.Ground.Add(tile);
            }
            var ai = Server.System<CMUXenoPackSystem>();
            Assert.That(ai.DeployPack(map.Grid, new Vector2i(-3,0), "Drone", 2, ref pack), Is.EqualTo(2));
            // Start just after a center barricade fell, with two intact neighbours.
            foreach (var tile in sides)
                SSpawnAtPosition("CMBarricadeMetal", new EntityCoordinates(map.Grid, .5f, tile.Y+.5f));
            var broken = SSpawnAtPosition("CMBarricadeMetal", new EntityCoordinates(map.Grid, .5f,.5f));
            site.Breakthroughs[Vector2i.Zero] = (broken, default);
            SEntMan.DeleteEntity(broken);
            site.LineCrew.Add(new ResinDistrict(Vector2i.Zero));
            site.Trail.Add(Vector2i.Zero);
            pack!.Site = site;
            pack.Order = CMUXenoOrder.Fortify;
        });
        await Pair.RunSeconds(40);
        await Server.WaitAssertion(() =>
        {
            TestContext.Progress.WriteLine($"Reclaimed {sides.Count(site.Built.Contains)} shoulders");
            Assert.That(sides.All(site.Planned.Contains), Is.True);
            Assert.That(sides.Any(site.Built.Contains), Is.True);
            Assert.That(site.SolidResin.Contains(Vector2i.Zero), Is.False);
        });
    }

    [TestCase(false)]
    [TestCase(true)]
    public async Task ScissorCutRejectsOverlappingTargetAndCanImmediatelyHitAlongTheGrid(bool moveGrid)
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            var transform = Server.System<SharedTransformSystem>();
            if (moveGrid)
            {
                transform.SetWorldPosition(map.Grid.Owner, new Vector2(30, 20));
                transform.SetWorldRotation(map.Grid.Owner, Angle.FromDegrees(90));
            }

            for (var x = 0; x <= 5; x++)
                maps.SetTile(map.Grid, map.Grid.Comp, new Vector2i(x, 0), map.Tile.Tile);

            var origin = new EntityCoordinates(map.Grid.Owner, .5f, .5f);
            var ravager = SSpawnAtPosition("CMUXenoRavagerNPC", origin);
            var marine = SSpawnAtPosition("CMMobHuman", origin);
            SEntMan.EnsureComponent<MarineComponent>(marine).Faction = "govfor";
            var action = Server.System<SharedRMCActionsSystem>()
                .GetActionsWithEvent<XenoScissorCutActionEvent>(ravager).Single();
            var actions = Server.System<SharedActionsSystem>();
            var plasma = Server.System<XenoPlasmaSystem>();
            var pool = SEntMan.GetComponent<XenoPlasmaComponent>(ravager);
            const int initialPlasma = 100;
            plasma.SetPlasma((ravager, pool), initialPlasma);
            var initialCooldown = action.Comp.Cooldown;
            var damage = Server.System<DamageableSystem>();
            var initialDamage = damage.GetTotalDamage(marine);

            // The NPC aims at the exact position of the marine, even when both occupy the same point.
            var cut = new XenoScissorCutActionEvent { Target = transform.GetMoverCoordinates(marine) };
            actions.PerformAction(ravager, action, cut);
            Assert.That(cut.Handled, Is.False);
            Assert.That(action.Comp.Cooldown, Is.EqualTo(initialCooldown));
            Assert.That(plasma.HasPlasma((ravager, pool), initialPlasma), Is.True);
            Assert.That(damage.GetTotalDamage(marine), Is.EqualTo(initialDamage));

            transform.SetCoordinates(marine, origin.Offset(new Vector2(2, 0)));
            cut.Target = transform.GetMoverCoordinates(marine);
            actions.PerformAction(ravager, action, cut);
            Assert.That(cut.Handled, Is.True);
            Assert.That(action.Comp.Cooldown, Is.Not.EqualTo(initialCooldown));
            Assert.That(plasma.HasPlasma((ravager, pool), initialPlasma), Is.False);
            Assert.That(damage.GetTotalDamage(marine), Is.GreaterThan(initialDamage));
        });
    }

    [TestCase(1, false, 20)]
    [TestCase(4, false, 155)]
    [TestCase(4, true, 90)]
    [TestCase(4, true, 20)]
    public async Task SameRifleLaneRequiresEnoughCommittedDamage(int count, bool expected, int damage)
    {
        var map = await Pair.CreateTestMap();
        var pack = new List<EntityUid>();
        EntityUid enemy = default;
        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            for (var x = -10; x <= 10; x++)
            for (var y = -6; y <= 6; y++)
                maps.SetTile(map.Grid, map.Grid.Comp, new Vector2i(x, y), map.Tile.Tile);
        });
        await Pair.RunSeconds(1);
        await Server.WaitAssertion(() =>
        {
            EntityCoordinates At(float x, float y) => new(map.Grid, x + .5f, y + .5f);
            var hive = SSpawnAtPosition("CMXenoHive", At(-6, 0));
            enemy = SSpawnAtPosition("CMMobHuman", At(0, 0));
            foreach (var id in new[] { enemy, SSpawnAtPosition("CMMobHuman", At(2, 2)),
                         SSpawnAtPosition("CMMobHuman", At(2, -2)) })
                SEntMan.EnsureComponent<MarineComponent>(id).Faction = "govfor";
            foreach (var y in new[] { 0, 2, -2, 3 }.Take(count))
            {
                var id = SSpawnAtPosition("CMUXenoRavagerNPC", At(y == 3 ? -1 : y == 0 ? -4 : -3, y));
                SEntMan.EnsureComponent<CMUCasteCoordinationComponent>(id);
                Server.System<SharedXenoHiveSystem>().SetHive(id, hive);
                SEntMan.GetComponent<CMURunnerCombatComponent>(id).Target = enemy;
                pack.Add(id);
                for (var hit = 0; hit < 2; hit++)
                    Server.System<DamageableSystem>().TryChangeDamage(id,
                        new DamageSpecifier { DamageDict = { ["Blunt"] = damage } }, ignoreResistances: true, origin: enemy);
            }
        });
        await Pair.RunTicksSync(2);
        await Server.WaitAssertion(() =>
        {
            var committed = 0;
            foreach (var id in pack)
            {
                var a = SEntMan.GetComponent<CMUCasteCoordinationComponent>(id);
                TestContext.Progress.WriteLine($"Group {count} attackers={a.BreachCount} damage={a.BreachDamage} cost={a.BreachCost} commit={a.BreachTarget} reason={SEntMan.GetComponent<CMURunnerCombatComponent>(id).PlanReason} target={SEntMan.GetComponent<CMURunnerCombatComponent>(id).Target}");
                if (a.BreachTarget == enemy) committed++;
            }
            Assert.That(committed, expected ? Is.GreaterThanOrEqualTo(2) : Is.Zero);
        });
        await Pair.RunSeconds(2);
        await Server.WaitAssertion(() =>
        {
            if (expected) Assert.That(Server.System<DamageableSystem>().GetTotalDamage(enemy).Float(), Is.Positive);
        });
    }

    [Test]
    public async Task RavagerAttacksDrivenTankButIgnoresParkedHull()
    {
        var map = await Pair.CreateTestMap();
        EntityUid tank = default, fighter = default;
        float before = 0;
        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            for (var x = -11; x <= 11; x++)
            for (var y = -8; y <= 8; y++)
                maps.SetTile(map.Grid, map.Grid.Comp, new Vector2i(x, y), map.Tile.Tile);
            tank = SSpawnAtPosition("VehicleTank", new EntityCoordinates(map.Grid, .5f, .5f));
            fighter = SSpawnAtPosition("CMUXenoRavagerNPC", new EntityCoordinates(map.Grid, -4.5f, .5f));
            SEntMan.EnsureComponent<CMUCasteCoordinationComponent>(fighter);
        });
        await Pair.RunSeconds(1);
        await Server.WaitAssertion(() =>
        {
            Assert.That(SEntMan.GetComponent<CMUCasteCoordinationComponent>(fighter).VehicleTarget, Is.Null);
            before = SEntMan.GetComponent<HardpointIntegrityComponent>(tank).Integrity;
            var driver = SSpawnAtPosition("CMMobHuman", new EntityCoordinates(map.Grid, 10, 7));
            SEntMan.EnsureComponent<MarineComponent>(driver).Faction = "govfor";
            Assert.That(Server.System<VehicleSystem>().TrySetOperator((tank, SEntMan.GetComponent<VehicleComponent>(tank)), driver), Is.True);
        });
        await Pair.RunSeconds(4);
        await Server.WaitAssertion(() =>
        {
            var after = SEntMan.GetComponent<HardpointIntegrityComponent>(tank).Integrity;
            TestContext.Progress.WriteLine($"Tank frame {before} -> {after}");
            Assert.That(after, Is.LessThan(before));
            Assert.That(Server.System<VehicleSystem>().TryRemoveOperator((tank, SEntMan.GetComponent<VehicleComponent>(tank))), Is.True);
        });
        await Pair.RunSeconds(1);
        await Server.WaitAssertion(() =>
            Assert.That(SEntMan.GetComponent<CMUCasteCoordinationComponent>(fighter).VehicleTarget, Is.Null));
    }
}

using System.Collections.Generic;
using System.Linq;
using Content.Shared._RMC14.Xenonids.Hive;
using Content.Shared.Damage;
using Content.Shared.Damage.Systems;
using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.Xenomorphs.Packs;
using Content.Server.CMU14.Xenomorphs.Runner;
using Content.Shared.CMU14.Expeditions;
using Content.Shared.Maps;
using Robust.Shared.GameObjects;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;

namespace Content.IntegrationTests.CMU14.Xenomorphs;

public sealed class CMUXenoPanelTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = false, Dirty = true };

    [Test]
    public async Task DeployAndFortifyOnOrdinaryGrid()
    {
        var map = await Pair.CreateTestMap();
        AdminXenoPack? pack = null;
        var members = new List<EntityUid>();
        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            var plating = new Tile(Server.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
            for (var x = -14; x <= 14; x++)
            for (var y = -14; y <= 14; y++)
                maps.SetTile(map.Grid, map.Grid.Comp, new Vector2i(x, y), plating);

            var ai = Server.System<CMUXenoPackSystem>();
            Assert.That(ai.DeployPack(map.Grid, Vector2i.Zero, "Unknown", 2, ref pack), Is.Zero);
            Assert.That(ai.DeployPack(map.Grid, Vector2i.Zero, "Mixed", 31, ref pack), Is.Zero);
            Assert.That(pack, Is.Null);
            Assert.That(ai.DeployPack(map.Grid, Vector2i.Zero, "Mixed", 6, ref pack), Is.EqualTo(6));
            Assert.That(ai.DeployPack(map.Grid, Vector2i.Zero, "Builders", 2, ref pack, 6), Is.EqualTo(2));
            Assert.That(ai.DeployPack(map.Grid, Vector2i.Zero, "Runner", 23, ref pack, 8), Is.Zero);
            var query = SEntMan.EntityQueryEnumerator<CMUAdminXenoComponent>();
            while (query.MoveNext(out var uid, out var member))
            {
                if (member.Pack != pack) continue;
                Assert.That(SEntMan.HasComponent<CMUCasteCoordinationComponent>(uid), Is.True);
                members.Add(uid);
            }

            Assert.That(members.Count, Is.EqualTo(8));
            var selected = 0;
            Assert.That(ai.XenoPanelState(ref selected, "").Members.Count, Is.EqualTo(8));
            Assert.That(selected, Is.EqualTo(pack!.Number));
            Assert.That(ai.OrderPack(pack, members, CMUXenoOrder.Fortify, Vector2i.Zero, "Pinwheel"), Is.True);
            Assert.That(pack.Site!.Modules, Is.Not.Empty);
            Assert.That(SEntMan.HasComponent<CMUPackTerrainComponent>(map.Grid), Is.False);
        });
        await Server.WaitRunTicks(120);
        await Server.WaitAssertion(() =>
        {
            var ai = Server.System<CMUXenoPackSystem>();
            Assert.That(members.Any(u => SEntMan.GetComponent<CMUXenoMarchComponent>(u).Panel != null), Is.True);
            Assert.That(ai.OrderPack(pack!, members, CMUXenoOrder.Release, Vector2i.Zero, "Auto"), Is.True);
            Assert.That(pack!.Site, Is.Null);
            Assert.That(members.All(u => SEntMan.GetComponent<CMUXenoMarchComponent>(u).Panel == null), Is.True);
        });
    }

    [Test]
    public async Task ZoneKeepsBuildersWorkingIndependentlyOfFighterOrders()
    {
        var map = await Pair.CreateTestMap();
        AdminXenoPack? pack = null;
        var members = new List<EntityUid>();
        var center = new Vector2i(6, 0);
        var front = new Vector2i(-11, 0);
        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            var plating = new Tile(Server.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
            for (var x = -16; x <= 18; x++)
            for (var y = -11; y <= 11; y++)
                maps.SetTile(map.Grid, map.Grid.Comp, new Vector2i(x, y), plating);
        });
        await Pair.RunSeconds(1);
        await Server.WaitAssertion(() =>
        {
            var ai = Server.System<CMUXenoPackSystem>();
            Assert.That(ai.DeployPack(map.Grid, front, "Warrior", 1, ref pack), Is.EqualTo(1));
            Assert.That(ai.DeployPack(map.Grid, front, "Builders", 3, ref pack, 1), Is.EqualTo(3));
            var query = SEntMan.EntityQueryEnumerator<CMUAdminXenoComponent>();
            while (query.MoveNext(out var uid, out var member))
                if (member.Pack == pack) members.Add(uid);
            Assert.That(ai.OrderPack(pack!, members, CMUXenoOrder.FallBack, default, "Auto"), Is.False);
            Assert.That(ai.OrderPack(pack!, members, CMUXenoOrder.SetZone, center, "Auto", 8), Is.True);
            var zone = pack!.Zone;
            Assert.That(pack.Order, Is.EqualTo(CMUXenoOrder.Release));
            Assert.That(zone!.Construction!.Planned.Count, Is.Positive);
            Assert.That(zone.Construction.Planned.All(p => (p-center).LengthSquared <= 64), Is.True);
            Assert.That(ai.OrderPack(pack, members, CMUXenoOrder.SetZone, center, "Auto", 2000), Is.False);
            Assert.That(ai.OrderPack(pack, members, CMUXenoOrder.SetZone, front, "Invalid", 8), Is.False);
            Assert.That(pack.Zone, Is.SameAs(zone));
        });
        // Include travel from outside the survey and native weed propagation.
        await Pair.RunSeconds(40);
        await Server.WaitAssertion(() =>
        {
            var ai = Server.System<CMUXenoPackSystem>();
            var selected = pack!.Number;
            var view = ai.XenoPanelState(ref selected, "").Zone!;
            var fighter = members.Single(uid => !SEntMan.GetComponent<CMUXenoMarchComponent>(uid).Builder);
            Assert.That(SEntMan.GetComponent<CMUXenoMarchComponent>(fighter).Route, Is.Empty);
            Assert.That(view.Radius, Is.EqualTo(8));
            Assert.That(view.Sources.Count, Is.Positive);
            if (view.Built.Count == 0)
            {
                foreach (var uid in members)
                {
                    var work = SEntMan.GetComponent<CMUXenoMarchComponent>(uid);
                    TestContext.Progress.WriteLine($"{work.Caste} job={work.Job} panel={work.Panel} work={work.Work} route={work.Route.Count}");
                    foreach (var line in Server.System<CMURunnerCombatSystem>().RecentDecisions(SEntMan.GetNetEntity(uid)).TakeLast(8))
                        TestContext.Progress.WriteLine(line);
                }
            }
            Assert.That(view.Built.Count, Is.Positive);
            TestContext.Progress.WriteLine($"Autonomous builders established {view.Sources.Count} nodes and {view.Built.Count} resin tiles");
            var zone = pack.Zone;
            Assert.That(ai.OrderPack(pack, members, CMUXenoOrder.Assault, front, "Auto"), Is.True);
            Assert.That(pack.Zone, Is.SameAs(zone));
            Assert.That(ai.OrderPack(pack, members, CMUXenoOrder.FallBack, front, "Auto"), Is.True);
            Assert.That(pack.Goal, Is.EqualTo(center));
        });
        await Pair.RunSeconds(8);
        await Server.WaitAssertion(() =>
        {
            var ai = Server.System<CMUXenoPackSystem>();
            var fighter = members.Single(uid => !SEntMan.GetComponent<CMUXenoMarchComponent>(uid).Builder);
            var at = Server.System<SharedTransformSystem>().GetMoverCoordinates(fighter).Position.Floored();
            Assert.That((at-center).LengthSquared, Is.LessThanOrEqualTo(64));
            Assert.That(ai.OrderPack(pack!, members, CMUXenoOrder.Release, default, "Auto"), Is.True);
            Assert.That(pack!.Construction, Is.Not.Null);
            Assert.That(ai.OrderPack(pack, members, CMUXenoOrder.ClearZone, default, "Auto"), Is.True);
            Assert.That(pack.Zone, Is.Null);
            Assert.That(pack.Construction, Is.Null);
            Assert.That(members.All(u => SEntMan.GetComponent<CMUXenoMarchComponent>(u).Panel == null), Is.True);
        });
    }

    [Test]
    public async Task AutonomousWoundedFighterUsesRealZoneWeeds()
    {
        var map = await Pair.CreateTestMap();
        AdminXenoPack? pack = null;
        EntityUid fighter = default;
        EntityUid rear = default;
        var center = new Vector2i(6, 0);
        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            for (var x = -10; x <= 15; x++)
            for (var y = -6; y <= 6; y++)
                maps.SetTile(map.Grid, map.Grid.Comp, new Vector2i(x, y), map.Tile.Tile);
        });
        await Pair.RunSeconds(1);
        await Server.WaitAssertion(() =>
        {
            var ai = Server.System<CMUXenoPackSystem>();
            Assert.That(ai.DeployPack(map.Grid, new Vector2i(-6, 0), "Warrior", 1, ref pack), Is.EqualTo(1));
            var query = SEntMan.EntityQueryEnumerator<CMUAdminXenoComponent>();
            while (query.MoveNext(out var uid, out var member))
                if (member.Pack == pack) fighter = uid;
            var weeds = Server.System<SharedXenoHiveSystem>();
            var front = SSpawnAtPosition("XenoWeedsSource", new EntityCoordinates(map.Grid, -5.5f, .5f));
            var hostile = SSpawnAtPosition("XenoWeedsSource", new EntityCoordinates(map.Grid, .5f, .5f));
            var hive = SSpawnAtPosition("CMXenoHive", map.GridCoords);
            weeds.SetHive(hostile, hive);
            weeds.SetHive(front, pack!.Hive);
            rear = SSpawnAtPosition("XenoWeedsSource", new EntityCoordinates(map.Grid, 6.5f, .5f));
            weeds.SetHive(rear, pack.Hive);
            Assert.That(ai.OrderPack(pack, [fighter], CMUXenoOrder.SetZone, center, "Auto", 8, false), Is.True);
            Assert.That(pack.Zone!.Sources, Is.EquivalentTo(new[] { rear }));
            Assert.That(pack.Construction, Is.Null);
            SEntMan.GetComponent<CMUCasteCoordinationComponent>(fighter).Nest = front;
            Server.System<DamageableSystem>().TryChangeDamage(fighter,
                new DamageSpecifier { DamageDict = { ["Blunt"] = 195 } }, ignoreResistances: true);
        });
        await Pair.RunTicksSync(12);
        await Server.WaitAssertion(() =>
        {
            var a = SEntMan.GetComponent<CMUCasteCoordinationComponent>(fighter);
            Assert.That(a.Withdrawing, Is.True);
            Assert.That(a.Nest, Is.EqualTo(rear));
        });
        await Pair.RunSeconds(5);
        await Server.WaitAssertion(() =>
        {
            var at = Server.System<SharedTransformSystem>().GetMoverCoordinates(fighter).Position.Floored();
            Assert.That((at-center).LengthSquared, Is.LessThanOrEqualTo(9));
            Assert.That(Server.System<CMURunnerCombatSystem>().RecentDecisions(SEntMan.GetNetEntity(fighter))
                .Any(s => s.Contains("action=HealingOnWeeds")), Is.True);
            SEntMan.DeleteEntity(rear);
        });
        await Pair.RunSeconds(2);
        await Server.WaitAssertion(() => Assert.That(pack!.Zone!.Sources, Is.Empty));
    }
}

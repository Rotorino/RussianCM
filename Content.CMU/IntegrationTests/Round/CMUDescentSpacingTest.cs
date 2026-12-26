using System.Linq;
using System.Numerics;
using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.Xenomorphs.Packs;
using Content.Server.CMU14.Xenomorphs.Runner;
using Content.Server.Ghost.Roles;
using Content.Server.Ghost.Roles.Components;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Xenonids.JoinXeno;
using Content.Shared._RMC14.Xenonids.Hive;
using Content.Shared.CMU14.Expeditions;
using Content.Shared.Damage;
using Content.Shared.Damage.Systems;
using Content.Shared.Maps;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;

namespace Content.IntegrationTests.CMU14.Round;

public sealed class CMUDescentSpacingTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = false, Dirty = true };

    [Test]
    public async Task NpcBodiesStayOutOfBothJoinSystems()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var roles = Server.System<GhostRoleSystem>();
            var hive = SSpawnAtPosition("CMXenoHive", map.GridCoords);
            foreach (var proto in new[] { "CMUXenoRunnerNPC", "CMUXenoDroneNPC", "CMUXenoRavagerNPC", "CMUSwarmLesser" })
            {
                var ai = SSpawnAtPosition(proto, map.GridCoords);
                Server.System<SharedXenoHiveSystem>().SetHive(ai, hive);
                Assert.That(SEntMan.HasComponent<GhostRoleComponent>(ai), Is.False, proto);
                Assert.That(SEntMan.HasComponent<GhostTakeoverAvailableComponent>(ai), Is.False, proto);
                Assert.That(SEntMan.HasComponent<LarvaQueueableComponent>(ai), Is.False, proto);
                Assert.That(roles.GhostRoles.Any(role => role.Owner == ai), Is.False, proto);
            }
            var normal = SSpawnAtPosition("CMXenoRunner", map.GridCoords);
            Assert.That(SEntMan.HasComponent<LarvaQueueableComponent>(normal), Is.True);
            Assert.That(roles.GhostRoles.Any(role => role.Owner == normal), Is.True);
        });
    }

    [Test]
    public async Task MixedPackSharesOrderButSpreadsOnArrival()
    {
        var map = await Pair.CreateTestMap();
        var members = new List<EntityUid>();
        var marker = new Vector2i(6, 0);
        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            var floor = new Tile(Server.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
            for (var x = -12; x <= 12; x++)
            for (var y = -7; y <= 7; y++)
                maps.SetTile(map.Grid, map.Grid.Comp, new Vector2i(x, y), floor);
        });
        await Pair.RunSeconds(1);
        await Server.WaitAssertion(() =>
        {
            var ai = Server.System<CMUXenoPackSystem>();
            AdminXenoPack? pack = null;
            Assert.That(ai.DeployPack(map.Grid, new Vector2i(-6, 0), "Mixed", 12, ref pack), Is.EqualTo(12));
            var query = SEntMan.EntityQueryEnumerator<CMUAdminXenoComponent>();
            while (query.MoveNext(out var uid, out var member))
                if (member.Pack == pack) members.Add(uid);
            Assert.That(ai.OrderPack(pack!, members, CMUXenoOrder.Rally, marker, "Auto"), Is.True);
        });
        await Pair.RunSeconds(8);
        await Server.WaitAssertion(() =>
        {
            var transform = Server.System<SharedTransformSystem>();
            var tiles = members.Select(id => transform.GetMoverCoordinates(id).Position.Floored()).ToArray();
            var posts = members.Select(id => SEntMan.GetComponent<CMUXenoMarchComponent>(id).RallyPost).ToArray();
            TestContext.Progress.WriteLine($"Rally posts {string.Join(", ", posts)}. Actual tiles {string.Join(", ", tiles)}");
            Assert.That(posts.Count(p => p != null), Is.EqualTo(12));
            Assert.That(posts.Distinct().Count(), Is.EqualTo(12));
            Assert.That(tiles.Count(p => (p-marker).LengthSquared <= 20), Is.GreaterThanOrEqualTo(11));
            Assert.That(tiles.Distinct().Count(), Is.GreaterThanOrEqualTo(10));
        });
    }

    [Test]
    public async Task WoundedWarriorPassesShallowWeedsAndTracesRearRecovery()
    {
        var map = await Pair.CreateTestMap();
        var home = new EntityCoordinates(map.Grid, .5f, .5f);
        var rear = home.Offset(new Vector2(5, 0));
        EntityUid warrior = default;
        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            for (var x = -6; x <= 9; x++)
            for (var y = -4; y <= 4; y++)
                maps.SetTile(map.Grid, map.Grid.Comp, new Vector2i(x, y), map.Tile.Tile);
            for (var y = -3; y <= 3; y++)
                SSpawnAtPosition("WallXenoResin", home.Offset(new Vector2(-1, y)));
        });
        await Pair.RunSeconds(1);
        await Server.WaitAssertion(() =>
        {
            var hive = SSpawnAtPosition("CMXenoHive", home);
            var node = SSpawnAtPosition("XenoWeedsSource", home);
            var back = SSpawnAtPosition("XenoWeedsSource", rear);
            warrior = SSpawnAtPosition("CMUXenoWarriorNPC", home);
            foreach (var id in new[] { node, back, warrior })
                Server.System<SharedXenoHiveSystem>().SetHive(id, hive);
            var shooter = SSpawnAtPosition("CMMobHuman", home.Offset(new Vector2(-2, 0)));
            SEntMan.EnsureComponent<MarineComponent>(shooter).Faction = "govfor";
            Server.System<DamageableSystem>().TryChangeDamage(warrior,
                new DamageSpecifier { DamageDict = { ["Blunt"] = 155 } }, ignoreResistances: true);
            var member = SEntMan.EnsureComponent<CMUCasteCoordinationComponent>(warrior);
            member.Nest = node;
            member.Withdrawing = true;
            member.Departed = member.LastProgress = Server.Resolve<Robust.Shared.Timing.IGameTiming>().CurTime;
            member.RecoveryThreat = (Server.System<SharedTransformSystem>().GetMapCoordinates(shooter), member.Departed);
        });
        await Pair.RunTicksSync(4);
        await Server.WaitAssertion(() =>
        {
            var a = SEntMan.GetComponent<CMUCasteCoordinationComponent>(warrior);
            Assert.That(a.ReturnRoute?.Shelter?.Position.X, Is.GreaterThan(3));
            Assert.That(a.ReturnRoute!.TakingCover, Is.False);
            Assert.That(SEntMan.GetComponent<CMURunnerCombatComponent>(warrior).RestingInCover, Is.False);
        });
        await Pair.RunSeconds(2);
        await Server.WaitAssertion(() =>
        {
            var ai = Server.System<CMURunnerCombatSystem>();
            var trace = ai.RecentDecisions(SEntMan.GetNetEntity(warrior)).ToArray();
            foreach (var line in trace) TestContext.Progress.WriteLine(line);
            Assert.That(trace.Any(s => s.Contains("action=ReturningToWeeds") && s.Contains("shelter=(")), Is.True);
            Assert.That(Server.System<SharedTransformSystem>().GetMoverCoordinates(warrior).Position.X, Is.GreaterThan(3));
            Assert.That(trace.Any(s => s.Contains("action=HealingOnWeeds")), Is.True);
        });
    }

    [TestCase(false)]
    [TestCase(true)]
    public async Task BurstSplitsExposedCastesBehindDifferentWalls(bool hitEveryone)
    {
        var map = await Pair.CreateTestMap();
        var home = new EntityCoordinates(map.Grid, .5f, .5f);
        var pack = new List<EntityUid>();
        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            for (var x = -10; x <= 5; x++)
            for (var y = -5; y <= 5; y++)
                maps.SetTile(map.Grid, map.Grid.Comp, new Vector2i(x, y), map.Tile.Tile);
            foreach (var y in new[] { -3, -2, -1, 1, 2, 3 })
                SSpawnAtPosition("WallXenoResin", home.Offset(new Vector2(-2, y)));
        });
        await Pair.RunSeconds(1);
        await Server.WaitAssertion(() =>
        {
            var hive = SSpawnAtPosition("CMXenoHive", home);
            var shooter = SSpawnAtPosition("CMMobHuman", home.Offset(new Vector2(-8, 0)));
            SEntMan.EnsureComponent<MarineComponent>(shooter).Faction = "govfor";
            foreach (var caste in new[] { "Ravager", "Warrior", "Spitter", "Runner", "Defender", "Drone" })
            {
                var uid = SSpawnAtPosition($"CMUXeno{caste}NPC", home);
                SEntMan.EnsureComponent<CMUCasteCoordinationComponent>(uid);
                Server.System<SharedXenoHiveSystem>().SetHive(uid, hive);
                pack.Add(uid);
            }
            foreach (var id in pack.Take(hitEveryone ? pack.Count : 1))
            {
                for (var i = 0; i < 2; i++)
                    Server.System<DamageableSystem>().TryChangeDamage(id,
                        new DamageSpecifier { DamageDict = { ["Blunt"] = 5 } }, ignoreResistances: true, origin: shooter);
            }
        });
        await Pair.RunTicksSync(2);
        await Server.WaitAssertion(() =>
        {
            var posts = pack.Select(u => SEntMan.GetComponent<CMUCasteCoordinationComponent>(u).ScatterStep)
                .OfType<EntityCoordinates>().Select(p => p.Position.Floored()).ToArray();
            TestContext.Progress.WriteLine($"Burst responses {string.Join(", ", posts)}");
            Assert.That(posts.Distinct().Count(), Is.GreaterThanOrEqualTo(4));
            Assert.That(posts.Any(p => p.Y > 0) && posts.Any(p => p.Y < 0), Is.True);
        });
        await Pair.RunTicksSync(22);
        await Server.WaitAssertion(() =>
        {
            var transform = Server.System<SharedTransformSystem>();
            var tiles = pack.Select(u => transform.GetMoverCoordinates(u).Position.Floored()).ToArray();
            TestContext.Progress.WriteLine($"After burst {string.Join(", ", tiles)}");
            Assert.That(tiles.Distinct().Count(), Is.GreaterThanOrEqualTo(4));
            Assert.That(tiles.Count(p => p.Y == 0), Is.LessThanOrEqualTo(2));
            var log = Server.System<CMURunnerCombatSystem>().RecentDecisions(SEntMan.GetNetEntity(pack[0])).ToArray();
            Assert.That(log.Any(s => s.Contains("damageIn=10.0")), Is.True);
        });
    }
}

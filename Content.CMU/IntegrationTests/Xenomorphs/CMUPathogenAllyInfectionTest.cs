using System.Linq;
using System.Numerics;
using Content.IntegrationTests.Fixtures;
using Content.Server._RMC14.Xenonids.Hive;
using Content.Shared._RMC14.Xenonids.Parasite;
using Content.Shared._RMC14.Xenonids.Plasma;
using Content.Shared.Actions;
using Content.Shared.CMU14.Xenomorphs.Pathogen.DirectSporeInfect;
using Content.Shared.CMU14.Xenomorphs.Pathogen.Mycotoxin;
using Content.Shared.CMU14.Xenomorphs.Pathogen.SporeSac;
using Content.Shared.DoAfter;
using Content.Shared.NPC.Systems;
using Robust.Shared.GameObjects;
using Robust.Shared.Map;

namespace Content.IntegrationTests.CMU14.Xenomorphs;

[TestFixture]
public sealed class CMUPathogenAllyInfectionTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task PopperCannotDirectInfectOrTrapHiveAllies()
    {
        var map = await Pair.CreateTestMap();
        EntityUid hive = default;
        EntityUid popper = default;
        EntityUid individualAlly = default;
        EntityUid factionAlly = default;
        EntityUid enemy = default;
        EntityUid allySac = default;
        EntityUid enemySac = default;
        EntityUid allyCloud = default;
        EntityUid enemyCloud = default;
        EntityUid cloudVictim = default;

        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            var hives = Server.System<XenoHiveSystem>();
            var factions = Server.System<NpcFactionSystem>();
            var actions = Server.System<SharedActionsSystem>();
            var plasma = Server.System<XenoPlasmaSystem>();

            var floor = new Tile(Server.ResolveDependency<ITileDefinitionManager>()["CMFloorSteel"].TileId);
            for (var x = -4; x <= 6; x++)
            for (var y = -2; y <= 4; y++)
                maps.SetTile(map.Grid, new Vector2i(x, y), floor);

            EntityCoordinates TileCoords(int x, int y) => maps.GridTileToLocal(map.Grid, map.Grid, new Vector2i(x, y));

            hive = hives.CreateHive("Pathogen", "CMUPathogenHive");
            hives.SetHiveFactionAlly("CLF", hive, true);

            popper = SSpawnAtPosition("CMU14XenoPopper", TileCoords(0, 0));
            hives.SetHive(popper, hive);
            plasma.RegenPlasma(popper, 1000);

            individualAlly = SSpawnAtPosition("CMMobHuman", TileCoords(1, 0));
            hives.SetHiveIndividualAlly(individualAlly, hive, true);

            factionAlly = SSpawnAtPosition("CMMobHuman", TileCoords(0, 1));
            factions.ClearFactions(factionAlly, dirty: false);
            factions.AddFaction(factionAlly, "CLF");

            enemy = SSpawnAtPosition("CMMobHuman", TileCoords(-1, 0));

            // 1. Direct Spore Infect must reject both individual and faction allies,
            //    and even if DoAfter completes directly it must still reject them.
            var infectAction = actions.GetActions(popper)
                .First(a => actions.GetEvent(a) is CMUXenoDirectSporeInfectActionEvent);

            var evIndividual = new CMUXenoDirectSporeInfectActionEvent
            {
                Performer = popper,
                Action = infectAction,
                Entity = individualAlly,
                Target = TileCoords(1, 0),
            };
            SEntMan.EventBus.RaiseLocalEvent(popper, evIndividual);

            var evFaction = new CMUXenoDirectSporeInfectActionEvent
            {
                Performer = popper,
                Action = infectAction,
                Entity = factionAlly,
                Target = TileCoords(0, 1),
            };
            SEntMan.EventBus.RaiseLocalEvent(popper, evFaction);

            var evEnemy = new CMUXenoDirectSporeInfectActionEvent
            {
                Performer = popper,
                Action = infectAction,
                Entity = enemy,
                Target = TileCoords(-1, 0),
            };
            SEntMan.EventBus.RaiseLocalEvent(popper, evEnemy);

            Assert.Multiple(() =>
            {
                Assert.That(evIndividual.Handled, Is.False,
                    "Popper must not start Direct Spore Infect on an individual hive ally.");
                Assert.That(evFaction.Handled, Is.False,
                    "Popper must not start Direct Spore Infect on a faction hive ally.");
                Assert.That(evEnemy.Handled, Is.True,
                    "Popper should still be able to start Direct Spore Infect on a non-allied human.");
            });

            // Also verify the DoAfter handler rejects allies if alliance is established mid-channel.
            var doAfterArgs = new DoAfterArgs(SEntMan, popper, TimeSpan.FromSeconds(0.05f), new CMUDirectSporeInfectDoAfterEvent(), popper, individualAlly)
            {
                NeedHand = false,
            };
            Server.System<SharedDoAfterSystem>().TryStartDoAfter(doAfterArgs);

            // 2. Spore Sacs (spore traps) and Spore Clouds must not trigger on or expose allies.
            var allySacPos = TileCoords(3, 0);
            allySac = SSpawnAtPosition("CMUPathogenSporeSac", allySacPos);
            hives.SetHive(allySac, hive);
            Server.System<SharedTransformSystem>().SetCoordinates(individualAlly, allySacPos);

            var enemySacPos = TileCoords(5, 0);
            enemySac = SSpawnAtPosition("CMUPathogenSporeSac", enemySacPos);
            hives.SetHive(enemySac, hive);
            Server.System<SharedTransformSystem>().SetCoordinates(enemy, enemySacPos);

            var allyCloudPos = TileCoords(3, 2);
            allyCloud = SSpawnAtPosition("CMUPathogenSporeCloud", allyCloudPos);
            hives.SetHive(allyCloud, hive);
            Server.System<SharedTransformSystem>().SetCoordinates(factionAlly, allyCloudPos);

            var enemyCloudPos = TileCoords(5, 2);
            enemyCloud = SSpawnAtPosition("CMUPathogenSporeCloud", enemyCloudPos);
            hives.SetHive(enemyCloud, hive);
            cloudVictim = SSpawnAtPosition("CMMobHuman", enemyCloudPos);
        });

        await Pair.RunSeconds(1.2f);

        await Server.WaitAssertion(() =>
        {
            Assert.Multiple(() =>
            {
                Assert.That(SEntMan.GetComponent<CMUPathogenSporeSacComponent>(allySac).Status,
                    Is.EqualTo(SporeSacStatus.Waiting),
                    "Spore sac must not trigger when crossed by an allied human.");
                Assert.That(SEntMan.HasComponent<MycotoxinExposureComponent>(individualAlly), Is.False,
                    "Spore sac must not expose an allied human to mycotoxin.");
                Assert.That(SEntMan.HasComponent<VictimInfectedComponent>(individualAlly), Is.False,
                    "Spore sac must not infect an allied human.");

                Assert.That(SEntMan.HasComponent<MycotoxinExposureComponent>(factionAlly), Is.False,
                    "Spore cloud must not expose a faction-allied human to mycotoxin.");
                Assert.That(SEntMan.HasComponent<VictimInfectedComponent>(factionAlly), Is.False,
                    "Spore cloud must not infect a faction-allied human.");

                Assert.That(SEntMan.GetComponent<CMUPathogenSporeSacComponent>(enemySac).Status,
                    Is.Not.EqualTo(SporeSacStatus.Waiting),
                    "Spore sac should still trigger on a non-allied human.");
                Assert.That(SEntMan.HasComponent<MycotoxinExposureComponent>(enemy), Is.True,
                    "Spore sac should still expose a non-allied human to mycotoxin.");
                Assert.That(SEntMan.HasComponent<MycotoxinExposureComponent>(cloudVictim), Is.True,
                    "Spore cloud should still expose a non-allied human to mycotoxin.");
            });

            Server.System<XenoHiveSystem>().ClearHiveIndividualAllies(hive);
            SEntMan.DeleteEntity(hive);
        });
    }
}

using System.Numerics;
using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.ZLevels.Core;
using Content.Shared._RMC14.Xenonids.Energy;
using Content.Shared._RMC14.Xenonids.ForTheHive;
using Content.Shared.CMU14.ZLevels.Core.Components;
using Robust.Shared.Audio.Components;
using Robust.Shared.GameObjects;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;
using Robust.Shared.Timing;

namespace Content.IntegrationTests.CMU14.ZLevels;

[TestFixture]
public sealed class CMUAcidRunnerZLevelAudioTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task AcidRunnerWindupAndExplosionAudioProjectAcrossZLevels()
    {
        Entity<CMUZLevelsNetworkComponent> network = default;
        EntityUid lower = default;
        EntityUid upper = default;
        EntityUid runner = default;
        EntityUid listener = default;

        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            var levels = Server.System<CMUZLevelsSystem>();
            var energy = Server.System<XenoEnergySystem>();
            var timing = Server.ResolveDependency<IGameTiming>();

            network = levels.CreateZNetwork();
            lower = maps.CreateMap(runMapInit: true);
            upper = maps.CreateMap(runMapInit: true);

            var lowerGrid = SEntMan.EnsureComponent<MapGridComponent>(lower);
            var upperGrid = SEntMan.EnsureComponent<MapGridComponent>(upper);
            var floor = new Tile(Server.ResolveDependency<ITileDefinitionManager>()["CMFloorSteel"].TileId);

            // Solid floor on both levels (no openings between Z=0 and Z=1).
            for (var x = -3; x <= 3; x++)
            for (var y = -3; y <= 3; y++)
            {
                maps.SetTile(lower, lowerGrid, new Vector2i(x, y), floor);
                maps.SetTile(upper, upperGrid, new Vector2i(x, y), floor);
            }

            Assert.That(levels.TryAddMapsIntoZNetwork(network, new() { [lower] = 0, [upper] = 1 }), Is.True);

            var lowerPos = new EntityCoordinates(lower, new Vector2(0.5f, 0.5f));
            var upperPos = new EntityCoordinates(upper, new Vector2(0.5f, 0.5f));

            listener = SSpawnAtPosition("CMMobHuman", upperPos);
            Server.PlayerMan.SetAttachedEntity(ServerSession!, listener);

            runner = SSpawnAtPosition("RMCXenoRunnerAcider", lowerPos);
            var runnerEnergy = SEntMan.GetComponent<XenoEnergyComponent>(runner);
            energy.AddEnergy((runner, runnerEnergy), 500, false);

            var active = SEntMan.EnsureComponent<ActiveForTheHiveComponent>(runner);
            active.Duration = TimeSpan.FromSeconds(4);
            active.TimeLeft = TimeSpan.FromSeconds(2);
            active.UpdateEvery = TimeSpan.FromSeconds(1);
            active.NextUpdate = timing.CurTime;
        });

        // Tick 1: TimeLeft == 2s -> plays windup sound and decrements to 1s.
        await Pair.RunTicksSync(2);

        await Server.WaitAssertion(() =>
        {
            var hasUpperWindup = HasProjectedAudio(upper, listener, "runner_charging");
            Assert.That(hasUpperWindup, Is.True,
                "Acid runner windup audio must be projected to listeners on another Z-level.");

            // Advance the remaining timer so the next update triggers the explosion.
            var active = SEntMan.GetComponent<ActiveForTheHiveComponent>(runner);
            active.TimeLeft = TimeSpan.FromSeconds(1);
            active.NextUpdate = Server.ResolveDependency<IGameTiming>().CurTime;
        });

        // Tick 2: TimeLeft decrements to 0s -> explodes with KaboomSound (blobattack.ogg).
        await Pair.RunTicksSync(2);

        await Server.WaitAssertion(() =>
        {
            var hasUpperExplosion = HasProjectedAudio(upper, listener, "blobattack");
            Assert.That(hasUpperExplosion, Is.True,
                "Acid runner explosion audio must be projected to listeners on another Z-level.");

            SEntMan.DeleteEntity(upper);
            SEntMan.DeleteEntity(lower);
            SEntMan.DeleteEntity(network);
        });

        bool HasProjectedAudio(EntityUid targetMap, EntityUid expectedListener, string soundFragment)
        {
            var query = SEntMan.EntityQueryEnumerator<AudioComponent, TransformComponent>();
            while (query.MoveNext(out _, out var audio, out var xform))
            {
                if (xform.MapUid != targetMap)
                    continue;

                var fileName = audio.FileName;
                var included = audio.IncludedEntities;
                if (fileName.Contains(soundFragment) &&
                    included != null &&
                    included.Contains(expectedListener))
                {
                    return true;
                }
            }

            return false;
        }
    }
}

using System.IO;
using System.Linq;
using System.Numerics;
using System.Threading;
using Content.Server.Administration.Logs;
using Content.Shared.Administration.Logs;
using static Content.Server.Administration.Logs.CMUIncidentSceneSystem;

namespace Content.IntegrationTests.CMU14.Administration;

[TestFixture]
public sealed class CMUReplayArchiveTest
{
    [Test]
    public async Task ReopenedRecordingRestoresOnlyTheRequestedRoundAndTime()
    {
        var dir = Directory.CreateTempSubdirectory();
        try
        {
            var now = DateTime.UtcNow;
            var point = new CMULogPoint(7, 4, 4, "", null);
            var player = new MotionPoint(41, 7, new Vector2(4, 4), 0, false, "Pat", "CMMobHuman", null,
                [new("left", "CMWirecutter", null, 0)], Radio: new("Headset", false), Outfit: 0, Portrait: 0);
            var frame = new MotionFrame(now, [player],
                [new(17, 7, now, new Vector2(4, 4), "bullet")],
                [new(41, now, new(1, 0, CMUChatKind.Whisper, "Pat only", null, null)),
                 new(42, now, new(2, 0, CMUChatKind.Radio, "other listener", null, null))],
                Flashes: [new(now, 7, "flash", 41, new Vector2(4, 4), Vector2.Zero, 0)]);
            var scene = new CMUIncidentScene("sample", ["floor"], new byte[81], [], [], false);
            var info = new WorldInfo(now, 1, new()
            {
                [7] = [new(now, 16, 0)],
                [12] = [new(now, 16, 1)],
            });
            var item = new RestingItem(0, "CMWirecutter", "cutter", 7, new Vector2(4, 4), 0, now);
            using (var recorder = new ReplayStorage(dir.FullName, 7, 10_000_000))
            {
                recorder.Save(5, new Recording([frame],
                    [new(new(7, 0, 0), now, scene), new(new(12, 0, 0), now, scene),
                     new(new(7, 8, 0), now, scene)], [item],
                    new([[new("head", "helmet", null, null)]], [new(0, null, false, 0, "skin", null, [], [])]),
                    info), false);
                recorder.Save(5, new Recording([new(now.AddHours(1), [player])], [],
                    [item with { End = now.AddSeconds(2) }], new([], []), info), true);
                recorder.Save(6, new Recording([new(now, [player with { Name = "Other round" }])],
                    [], [], new([], []), new(default, 0, new())), true);
            }

            using var reader = new ReplayStorage(dir.FullName, 7, 10_000_000);
            var frames = await reader.Frames(5, now.AddSeconds(-1), now.AddSeconds(1), CancellationToken.None);
            var only = frames.Single();
            Assert.That(only.People.Single().Name, Is.EqualTo("Pat"));
            Assert.That(only.People.Single().Hands!.Single().Prototype, Is.EqualTo("CMWirecutter"));
            Assert.That(only.Projectiles!.Single().Position, Is.EqualTo(new Vector2(4, 4)));
            Assert.That(BuildFlashes(frames, point, now), Has.Length.EqualTo(1));
            var window = new CMUReplayWindow(0, -6000, 6000, point, null, null, false);
            var listening = BuildListening(frames, now, window, 41)!;
            Assert.That(listening.Lines.Single().Text, Is.EqualTo("Pat only"));
            Assert.That(listening.Radios.Single().Radio!.Name, Is.EqualTo("Headset"));

            var world = await reader.World(5, point, null, CancellationToken.None);
            Assert.That(world.Outfits.Single().Single().Prototype, Is.EqualTo("helmet"));
            Assert.That(world.Portraits.Single().Skin, Is.EqualTo("skin"));
            Assert.That(world.RecordedLevels(point, now), Has.Length.EqualTo(2));
            var far = point with { X = 76 };
            Assert.That(world.HasTerrain(far, now), Is.False);
            var panned = await reader.World(5, point, far, CancellationToken.None);
            Assert.That(panned.HasTerrain(far, now), Is.True);
            Assert.That(panned.GroundAt(point, now, out _)!.Single().End, Is.EqualTo(2000));
            Assert.That(panned.GroundAt(point, now.AddSeconds(10), out _), Is.Empty);
            Assert.That(await reader.Frames(99, now, now, CancellationToken.None), Is.Empty);
        }
        finally
        {
            dir.Delete(true);
        }
    }

    [Test]
    public async Task ByteLimitEvictsTheOldestCompletedRoundFirst()
    {
        var dir = Directory.CreateTempSubdirectory();
        try
        {
            var now = DateTime.UtcNow;
            var page = new Recording([new(now, [], Poses: [new(1, 2, Vector2.One, 0, false)])],
                [], [], new([], []), new(default, 0, new()));
            using (var writer = new ReplayStorage(dir.FullName, 30, 10_000_000))
                writer.Save(11, page, true);
            var first = dir.GetFiles("*.sqlite", SearchOption.AllDirectories).Single();
            first.LastWriteTimeUtc = now.AddDays(-1);
            using var limited = new ReplayStorage(dir.FullName, 30, first.Length);
            limited.Save(12, page, true);
            Assert.That(await limited.Frames(12, now, now, CancellationToken.None), Has.Length.EqualTo(1));
            Assert.That(await limited.Frames(11, now, now, CancellationToken.None), Is.Empty);
        }
        finally
        {
            dir.Delete(true);
        }
    }

    [Test]
    public async Task CleanupExpiresOnlyManagedRoundsAndRespectsDisabledRetention()
    {
        var dir = Directory.CreateTempSubdirectory();
        try
        {
            var now = DateTime.UtcNow;
            var page = new Recording([new(now, [], Poses: [new(1, 2, Vector2.One, 0, false)])],
                [], [], new([], []), new(default, 0, new()));
            using (var recorder = new ReplayStorage(dir.FullName, 7, 10_000_000))
                recorder.Save(1, page, true);
            var first = dir.GetFiles("*.sqlite", SearchOption.AllDirectories).Single();
            var unrelated = Path.Combine(first.DirectoryName!, "other.sqlite");
            File.WriteAllText(unrelated, "keep");
            first.LastWriteTimeUtc = DateTime.UtcNow.AddDays(-8);
            using (var reader = new ReplayStorage(dir.FullName, 7, 10_000_000))
            {
                Assert.That(await reader.Frames(1, now, now, CancellationToken.None), Is.Empty);
                Assert.That(File.Exists(first.FullName), Is.False);
                Assert.That(File.Exists(unrelated), Is.True);
            }

            using var disabled = new ReplayStorage(dir.FullName, 0, 10_000_000);
            disabled.Save(2, page, false);
            Assert.That(await disabled.Frames(2, now, now, CancellationToken.None), Has.Length.EqualTo(1));
            disabled.Save(2, page, true);
            Assert.That(await disabled.Frames(2, now, now, CancellationToken.None), Is.Empty);
        }
        finally
        {
            dir.Delete(true);
        }
    }
}

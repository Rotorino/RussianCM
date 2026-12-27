#nullable enable
using System.Net;
using Content.Server.Database;
using Microsoft.EntityFrameworkCore;
using Npgsql;
using Robust.Shared.Network;

namespace Content.IntegrationTests.Database;

[TestFixture]
public sealed class CMUSharedSaveTest
{
    [Test]
    public void FavoritesKeepOtherSessionsEdits()
    {
        Assert.That(ServerDbBase.MergeFavorites(["wall", "bed"], ["chair", "wall"], ["chair", "lamp"]),
            Is.EquivalentTo(new[] { "bed", "lamp" }));
    }

    [Test]
    public void ActionBarConflictsArePerBar()
    {
        var session = new CMUPlayerWrites();
        session.ActionBars["one"] = ["a", "b"];
        ServerDbBase.CheckActionBar(session, "one", ["a", "b"]);
        ServerDbBase.CheckActionBar(session, "two", null);
        Assert.Throws<CMUStaleSaveException>(() => ServerDbBase.CheckActionBar(session, "one", ["b", "a"]));
        Assert.Throws<CMUStaleSaveException>(() => ServerDbBase.CheckActionBar(session, "two", ["other"]));
    }

    [Test]
    public async Task ConflictsDoNotBlockLaterSaves()
    {
        var writes = new CMUPlayerWrites();
        var events = new List<int>();
        var release = new TaskCompletionSource();
        var first = writes.Run(async () =>
        {
            await release.Task;
            throw new CMUStaleSaveException();
        }, () => events.Add(1));
        var second = writes.Run(() =>
        {
            events.Add(2);
            return Task.CompletedTask;
        }, () => Assert.Fail());
        release.SetResult();
        await Task.WhenAll(first, second);
        Assert.That(events, Is.EqualTo(new[] { 1, 2 }));
    }
}

// Opt in with a dedicated, disposable local database. Exercise the actual migrations and EF mappings.
[TestFixture]
public sealed class CMUSharedSavePostgresTest
{
    private DbContextOptions<PostgresServerDbContext> _options = default!;
    private PostgresServerDbContext Open() => new(_options);

    [OneTimeSetUp]
    public async Task Migrate()
    {
        var connection = Environment.GetEnvironmentVariable("CMU_TEST_POSTGRES");
        if (string.IsNullOrEmpty(connection))
            Assert.Ignore("Set CMU_TEST_POSTGRES to a local cmu_integration test database.");

        var builder = new NpgsqlConnectionStringBuilder(connection);
        Assert.That(builder.Host, Is.EqualTo("127.0.0.1"));
        Assert.That(builder.Database, Is.EqualTo("cmu_integration"));
        _options = new DbContextOptionsBuilder<PostgresServerDbContext>().UseNpgsql(builder.ConnectionString).Options;
        await using var db = Open();
        await db.Database.MigrateAsync();
    }

    private async Task<Guid> CreateUser()
    {
        var user = Guid.NewGuid();
        await using var db = Open();
        db.Player.Add(new Content.Server.Database.Player
        {
            UserId = user,
            FirstSeenTime = DateTime.UtcNow,
            LastSeenTime = DateTime.UtcNow,
            LastSeenAddress = IPAddress.Loopback,
            LastSeenUserName = "TestPlayer",
        });
        await db.SaveChangesAsync();
        return user;
    }

    [Test]
    public async Task OverlapGapsAndIndependentRoles()
    {
        var user = await CreateUser();
        const long hour = 3600000000;
        var start = (DateTime.UtcNow - DateTime.UnixEpoch).Ticks / TimeSpan.TicksPerMicrosecond - 6 * hour;
        async Task Save(string role, long offset)
        {
            await using var db = Open();
            var overall = new CMUTrackerCredit(user, "Overall");
            overall.Record(start + offset, start + offset + hour / 2);
            overall.Record(start + offset + hour / 2, start + offset + hour);
            Assert.That(overall.Spans.Count, Is.EqualTo(1));
            overall.Record(start + 3 * hour, start + 4 * hour);
            var job = new CMUTrackerCredit(user, role);
            job.Record(start + offset, start + offset + hour);
            await ServerDbBase.CreditPlaytime(db, Guid.NewGuid(), [overall, job]);
        }

        await Task.WhenAll(Save("Medic", 0), Save("Rifleman", hour / 2), Save("Medic", 0));
        await using var read = Open();
        var times = await read.PlayTime.Where(p => p.PlayerId == user).ToDictionaryAsync(p => p.Tracker, p => p.TimeSpent);
        Assert.That(times["Overall"], Is.EqualTo(TimeSpan.FromHours(2.5)));
        Assert.That(times["Medic"], Is.EqualTo(TimeSpan.FromHours(1)));
        Assert.That(times["Rifleman"], Is.EqualTo(TimeSpan.FromHours(1)));
    }

    [Test]
    public async Task RetryAndSimultaneousAliasImportAreIdempotent()
    {
        var user = await CreateUser();
        await using var db = Open();
        db.PlayTime.Add(new PlayTime { PlayerId = user, Tracker = "Old", TimeSpent = TimeSpan.FromHours(4) });
        await db.SaveChangesAsync();
        var batch = Guid.NewGuid();
        async Task<CMUTrackerTotal> Save(Guid token, long adjustment)
        {
            await using var context = Open();
            var credit = new CMUTrackerCredit(user, "New") { Adjustment = adjustment };
            credit.Aliases.Add("Old");
            return (await ServerDbBase.CreditPlaytime(context, token, [credit])).Single();
        }

        await Task.WhenAll(Save(batch, -1800000000), Save(batch, -1800000000), Save(Guid.NewGuid(), 0));
        var total = await Save(batch, -1800000000);
        Assert.That(total, Is.EqualTo(new CMUTrackerTotal(user, "New", TimeSpan.FromHours(3.5))));
        Assert.That(await db.PlayTime.Where(p => p.PlayerId == user && p.Tracker == "Old")
            .Select(p => p.TimeSpent).SingleAsync(), Is.EqualTo(TimeSpan.Zero));
    }

    [Test]
    public async Task ConcurrentChildEditsRejectOnlyTheStaleSlot()
    {
        var user = await CreateUser();
        var id = new NetUserId(user);
        await using var db = Open();
        var prefs = new Preference { UserId = user, AdminOOCColor = "#FFFFFF" };
        for (var slot = 0; slot < 2; slot++)
        {
            prefs.Profiles.Add(new Profile
            {
                Slot = slot, CharacterName = "A Marine", FlavorText = "", Sex = "Male", Gender = "Male",
                Species = "Human", HairName = "", HairColor = "", FacialHairName = "", FacialHairColor = "",
                EyeColor = "", SkinColor = "", ArmorPreference = "",
            });
        }
        db.Preference.Add(prefs);
        await db.SaveChangesAsync();

        var main = new CMUPlayerWrites();
        var pve = new CMUPlayerWrites();
        main.Loaded(prefs, await ServerDbBase.ReadStamps(db, user));
        pve.Loaded(prefs, await ServerDbBase.ReadStamps(db, user));
        await using var tx = await db.Database.BeginTransactionAsync();
        await ServerDbBase.LockAccount(db, user);
        await ServerDbBase.CheckSlot(db, id, 0, main);
        var stamp = await ServerDbBase.StampSlot(db, user, 0);
        await using var other = Open();
        await using var otherTx = await other.Database.BeginTransactionAsync();
        var wait = ServerDbBase.LockAccount(other, user);
        await tx.CommitAsync();
        main.Saved(0, stamp);
        await wait;
        await ServerDbBase.CheckSlot(other, id, 0, main);
        await ServerDbBase.CheckSlot(other, id, 1, pve);
        Assert.ThrowsAsync<CMUStaleSaveException>(() => ServerDbBase.CheckSlot(other, id, 0, pve));
        await otherTx.CommitAsync();
    }
}

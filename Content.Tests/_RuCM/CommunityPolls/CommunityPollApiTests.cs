using Content.Shared._RuCM.CommunityPolls;
using System;
using System.IO;
using System.Linq;
using System.Net;
using System.Threading.Tasks;
using Content.Server.Database;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using NUnit.Framework;

namespace Content.Tests._RuCM.CommunityPolls;

[TestFixture]
public sealed class CommunityPollApiTests
{
    private static readonly DateTime Start = new(2026, 12, 25, 12, 0, 0, DateTimeKind.Utc);
    private static readonly DateTime End = Start.AddDays(1);

    [Test]
    public async Task LobbyShowsOnlyTheRecipientsVoteAndHidesTheBreakdownUntilTheyVote()
    {
        await using var db = await OpenDatabase();
        var voter = AddPlayer(db);
        var other = AddPlayer(db);
        var poll = await CommunityPollQueries.CreateAsync(db, "Mode?", ["A", "B"], End, Start);
        await CommunityPollQueries.VoteAsync(db, poll.Id, voter, 2, Start);

        var answered = (await CommunityPollQueries.DetailAsync(db, voter, poll.Id, Start))!;
        var pending = (await CommunityPollQueries.DetailAsync(db, other, poll.Id, Start))!;
        var closed = (await CommunityPollQueries.DetailAsync(db, other, poll.Id, End))!;
        Assert.Multiple(() =>
        {
            Assert.That(answered.Questions[0].Options.Single(o => o.Selected).Id, Is.EqualTo(2));
            Assert.That(answered.Questions[0].Options.Select(o => o.Votes), Is.EqualTo(new[] { 0, 1 }));
            Assert.That(pending.Answered, Is.False);
            Assert.That(pending.TotalVotes, Is.EqualTo(1));
            Assert.That(pending.Questions[0].Options.Select(o => o.Votes), Is.All.Zero);
            Assert.That(closed.Answered, Is.False);
            Assert.That(closed.Questions[0].Options.Select(o => o.Votes), Is.EqualTo(new[] { 0, 1 }));
        });
    }

    [Test]
    public async Task VotesAndZeroCountsSurviveTheDeadline()
    {
        await using var db = await OpenDatabase();
        var first = AddPlayer(db);
        var second = AddPlayer(db);
        var poll = await CommunityPollQueries.CreateAsync(db, "  Карта? ", [" База ", "Город", "Лес"], End, Start);
        db.ChangeTracker.Clear();

        var active = (await CommunityPollQueries.ListAsync(db, Start)).Single();
        Assert.That(active.Id, Is.EqualTo(poll.Id));
        Assert.That(active.Question, Is.EqualTo("Карта?"));
        Assert.That(active.Options.Select(o => o.Text), Is.EqualTo(new[] { "База", "Город", "Лес" }));
        Assert.That(active.EndsAt.Kind, Is.EqualTo(DateTimeKind.Utc));
        Assert.That(await CommunityPollQueries.ListAsync(db, Start, (0, 50)), Is.Empty);
        Assert.That((await CommunityPollQueries.ResultsAsync(db, poll.Id))!.TotalVotes, Is.Zero);

        var option = active.Options[1].OptionId;
        Assert.That(await CommunityPollQueries.VoteAsync(db, poll.Id, first, option, Start),
            Is.EqualTo(CommunityPollVoteResult.Success));
        Assert.That(await CommunityPollQueries.VoteAsync(db, poll.Id, first, active.Options[0].OptionId, Start),
            Is.EqualTo(CommunityPollVoteResult.AlreadyVoted));
        Assert.That(await CommunityPollQueries.VoteAsync(db, poll.Id, second, option, End.AddSeconds(-1)),
            Is.EqualTo(CommunityPollVoteResult.Success));

        Assert.That(await CommunityPollQueries.ListAsync(db, End), Is.Empty);
        Assert.That((await CommunityPollQueries.ListAsync(db, End, (0, 50))).Single().Id, Is.EqualTo(poll.Id));
        var result = await CommunityPollQueries.ResultsAsync(db, poll.Id);
        Assert.That(result!.Options.Select(o => o.Votes), Is.EqualTo(new[] { 0, 2, 0 }));
        Assert.That(result.TotalVotes, Is.EqualTo(2));
    }

    [Test]
    public async Task InvalidRequestsNeverRecordAVote()
    {
        await using var db = await OpenDatabase();
        var player = AddPlayer(db);
        var poll = await CommunityPollQueries.CreateAsync(db, "Mode?", ["A", "B"], End, Start);
        var other = await CommunityPollQueries.CreateAsync(db, "Map?", ["A", "B", "C"], End.AddHours(1), Start);
        var id = poll.Id;
        var missing = Guid.NewGuid();

        Assert.That(await CommunityPollQueries.ResultsAsync(db, missing), Is.Null);
        Assert.That(await CommunityPollQueries.VoteAsync(db, missing, player, 1, Start),
            Is.EqualTo(CommunityPollVoteResult.PollNotFound));
        Assert.That(await CommunityPollQueries.VoteAsync(db, id, player, 1, Start.AddSeconds(-1)),
            Is.EqualTo(CommunityPollVoteResult.PollNotOpen));
        Assert.That(await CommunityPollQueries.VoteAsync(db, id, player, 1, End),
            Is.EqualTo(CommunityPollVoteResult.PollNotOpen));
        Assert.That(await CommunityPollQueries.VoteAsync(db, id, player, other.Options[2].OptionId, Start),
            Is.EqualTo(CommunityPollVoteResult.InvalidOption));
        Assert.That(await CommunityPollQueries.VoteAsync(db, id, missing, 1, Start),
            Is.EqualTo(CommunityPollVoteResult.PlayerNotFound));
        Assert.That(await db.Set<CommunityPollVote>().AnyAsync(), Is.False);

        var now = End.AddDays(1);
        Assert.That((await CommunityPollQueries.ListAsync(db, now, (0, 1))).Single().Id, Is.EqualTo(other.Id));
        Assert.That((await CommunityPollQueries.ListAsync(db, now, (1, 1))).Single().Id, Is.EqualTo(id));
    }

    [Test]
    public async Task InvalidPollIsNotPersisted()
    {
        await using var db = await OpenDatabase();
        Assert.ThrowsAsync<ArgumentException>(() => CommunityPollQueries.CreateAsync(db, " ", ["A", "B"], End, Start));
        Assert.ThrowsAsync<ArgumentException>(() => CommunityPollQueries.CreateAsync(db, "?", ["A"], End, Start));
        Assert.ThrowsAsync<ArgumentException>(() => CommunityPollQueries.CreateAsync(db, "?", ["A", " "], End, Start));
        Assert.ThrowsAsync<ArgumentException>(() => CommunityPollQueries.CreateAsync(db, "?", ["A", " a "], End, Start));
        Assert.ThrowsAsync<ArgumentOutOfRangeException>(() =>
            CommunityPollQueries.CreateAsync(db, "?", ["A", "B"], Start, Start));
        Assert.ThrowsAsync<ArgumentOutOfRangeException>(() =>
            CommunityPollQueries.CreateAsync(db, "?", ["A", "B"], DateTime.SpecifyKind(End, DateTimeKind.Unspecified), Start));
        Assert.That(await db.Set<CommunityPoll>().AnyAsync(), Is.False);
    }

    [Test]
    public async Task ConcurrentChoicesFromOneAccountKeepOnlyTheWinningChoice()
    {
        var path = Path.Combine(Path.GetTempPath(), $"poll-{Guid.NewGuid():N}.db");
        var options = new DbContextOptionsBuilder<SqliteServerDbContext>()
            .UseSqlite(new SqliteConnectionStringBuilder { DataSource = path, Pooling = false }.ToString()).Options;
        try
        {
            await using var db = new SqliteServerDbContext(options);
            await db.Database.EnsureCreatedAsync();
            var player = AddPlayer(db);
            var poll = await CommunityPollQueries.CreateAsync(db, "Mode?", ["A", "B"], End, Start);
            var start = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
            async Task<CommunityPollVoteResult> Submit(int choice)
            {
                await using var writer = new SqliteServerDbContext(options);
                await start.Task.ConfigureAwait(false);
                return await CommunityPollQueries.VoteAsync(writer, poll.Id, player, choice, Start);
            }

            var attempts = new[] { Submit(1), Submit(2) };
            start.SetResult();
            var results = await Task.WhenAll(attempts);
            Assert.That(results, Is.EquivalentTo(new[] { CommunityPollVoteResult.Success, CommunityPollVoteResult.AlreadyVoted }));
            var saved = await db.Set<CommunityPollSelection>().SingleAsync();
            Assert.That(saved.OptionId, Is.EqualTo(Array.IndexOf(results, CommunityPollVoteResult.Success) + 1));
        }
        finally
        {
            File.Delete(path);
        }
    }

    [Test]
    public async Task MixedBallotIsAtomicCountsPeopleAndKeepsFreeTextPrivate()
    {
        await using var db = await OpenDatabase();
        var voter = AddPlayer(db);
        var other = AddPlayer(db);
        PollQuestionDraft[] draft =
        [
            new("One", PollQuestionKind.Single, ["A", "B"]),
            new("Many", PollQuestionKind.Multiple, ["A", "B", "C"]),
            new("Short", PollQuestionKind.ShortText, []),
            new("Long", PollQuestionKind.LongText, []),
        ];
        var poll = await CommunityPollQueries.CreateAsync(db, "Survey", draft, End, Start);
        PollResponse[] ballot = [new([2], ""), new([1, 3], ""), new([], "short"), new([], "line 1\nline 2")];
        foreach (var invalid in new[]
                 {
                     ballot[..3],
                     (PollResponse[]) [new([1, 2], ""), .. ballot[1..]],
                     [ballot[0], new([1, 1], ""), .. ballot[2..]],
                     [ballot[0], new([4], ""), .. ballot[2..]],
                     [.. ballot[..2], new([], "a\nb"), ballot[3]],
                     [.. ballot[..2], new([], new string('a', 201)), ballot[3]],
                     [.. ballot[..3], new([], new string('a', 2001))],
                     [.. ballot[..3], new([], "   ")],
                 })
        {
            Assert.That(await CommunityPollQueries.VoteAsync(db, poll.Id, voter, invalid, Start),
                Is.EqualTo(CommunityPollVoteResult.InvalidOption));
        }
        Assert.That(await db.Set<CommunityPollVote>().AnyAsync(), Is.False);
        Assert.That(await CommunityPollQueries.VoteAsync(db, poll.Id, voter, ballot, Start),
            Is.EqualTo(CommunityPollVoteResult.Success));
        Assert.That(await CommunityPollQueries.VoteAsync(db, poll.Id, voter, ballot, Start),
            Is.EqualTo(CommunityPollVoteResult.AlreadyVoted));
        var own = (await CommunityPollQueries.DetailAsync(db, voter, poll.Id, Start))!;
        Assert.That(own.Answered, Is.True);
        Assert.That(own.TotalVotes, Is.EqualTo(1));
        Assert.That(own.Questions[1].Options.Select(o => o.Votes), Is.EqualTo(new[] { 1, 0, 1 }));
        Assert.That(own.Questions[3].OwnText, Is.EqualTo("line 1\nline 2"));
        var live = (await CommunityPollQueries.DetailAsync(db, null, poll.Id, Start))!;
        Assert.That(live.Questions[0].Options[1].Votes, Is.EqualTo(1));
        Assert.That(live.Questions[2].OwnText, Is.Null);
        Assert.That(await CommunityPollQueries.TextsAsync(db, poll.Id, 3, 0), Is.EqualTo(new[] { "short" }));
        Assert.That(await CommunityPollQueries.TextsAsync(db, poll.Id, 3, 1), Is.Empty);
        var close = Start.AddHours(1);
        Assert.That(await CommunityPollQueries.CloseAsync(db, poll.Id, close), Is.True);
        Assert.That(await CommunityPollQueries.CloseAsync(db, poll.Id, close.AddSeconds(1)), Is.False);
        Assert.That(await CommunityPollQueries.VoteAsync(db, poll.Id, other, ballot, close),
            Is.EqualTo(CommunityPollVoteResult.PollNotOpen));
        var archived = (await CommunityPollQueries.DetailAsync(db, other, poll.Id, close))!;
        Assert.That(archived.Questions.All(q => q.OwnText == null), Is.True);
        Assert.That(archived.Questions[1].Options.Select(o => o.Votes), Is.EqualTo(new[] { 1, 0, 1 }));
    }

    [Test]
    public async Task OptionalQuestionsKeepTheirPositionsAndCountOnlyTheirRespondents()
    {
        await using var db = await OpenDatabase();
        var first = AddPlayer(db);
        var second = AddPlayer(db);
        var observer = AddPlayer(db);
        PollQuestionDraft[] draft =
        [
            new("One", PollQuestionKind.Single, ["A", "B"], false),
            new("Many", PollQuestionKind.Multiple, ["A", "B"], false),
            new("Short", PollQuestionKind.ShortText, [], false),
            new("Long", PollQuestionKind.LongText, [], false),
        ];
        var poll = await CommunityPollQueries.CreateAsync(db, "Optional", draft, End, Start);
        db.ChangeTracker.Clear();
        var empty = new PollResponse([], "");
        var space = new PollResponse([], "   ");
        var pick = new PollResponse([1], "");
        var both = new PollResponse([1, 2], "");
        var text = new PollResponse([], "text");
        PollResponse[][] invalid =
        [
            [empty, empty, space, empty],
            [pick, empty, empty],
            [both, empty, empty, text],
            [pick, new([1, 1], ""), empty, empty],
            [pick, empty, new([], new string('a', 201)), empty],
            [pick, empty, empty, pick],
        ];
        foreach (var answers in invalid)
            Assert.That(await CommunityPollQueries.VoteAsync(db, poll.Id, first, answers, Start),
                Is.EqualTo(CommunityPollVoteResult.InvalidOption));

        Assert.That(await db.Set<CommunityPollVote>().AnyAsync(), Is.False);
        Assert.That(await CommunityPollQueries.VoteAsync(db, poll.Id, first, [empty, both, space, text], Start),
            Is.EqualTo(CommunityPollVoteResult.Success));
        Assert.That(await CommunityPollQueries.VoteAsync(db, poll.Id, second, [pick, empty, empty, text], Start),
            Is.EqualTo(CommunityPollVoteResult.Success));
        var own = (await CommunityPollQueries.DetailAsync(db, first, poll.Id, Start))!;
        var hidden = (await CommunityPollQueries.DetailAsync(db, observer, poll.Id, Start))!;
        var results = (await CommunityPollQueries.ResultsAsync(db, poll.Id))!;
        Assert.That(own.Answered, Is.True);
        Assert.That(own.Questions.All(q => !q.IsRequired), Is.True);
        Assert.That(own.Questions[2].OwnText, Is.Null);
        Assert.That(hidden.Questions.Select(q => q.Respondents), Is.All.Zero);
        Assert.That(results.TotalVotes, Is.EqualTo(2));
        Assert.That(results.Questions.Select(q => q.Respondents), Is.EqualTo(new[] { 1, 1, 0, 2 }));
        Assert.That(results.Questions[1].Options.Select(o => o.Votes), Is.EqualTo(new[] { 1, 1 }));
        Assert.That(await CommunityPollQueries.TextsAsync(db, poll.Id, 3, 0), Is.Empty);
    }

    [Test]
    public async Task ServerRejectsSkippingARequiredQuestionEvenIfOthersWereAnswered()
    {
        await using var db = await OpenDatabase();
        var player = AddPlayer(db);
        PollQuestionDraft[] draft =
        [
            new("One", PollQuestionKind.Single, ["A", "B"], false),
            new("Required", PollQuestionKind.ShortText, []),
        ];
        var poll = await CommunityPollQueries.CreateAsync(db, "Mixed", draft, End, Start);
        Assert.That(await CommunityPollQueries.VoteAsync(db, poll.Id, player, [new([1], ""), new([], " ")], Start),
            Is.EqualTo(CommunityPollVoteResult.InvalidOption));
        Assert.That(await CommunityPollQueries.VoteAsync(db, poll.Id, player, [new([], ""), new([], "ok")], Start),
            Is.EqualTo(CommunityPollVoteResult.Success));
    }

    [Test]
    public async Task PublicationIsIdempotentAtCapacityAndScopedToTheHost()
    {
        await using var db = await OpenDatabase();
        var operation = Guid.NewGuid();
        var host = Guid.NewGuid();
        PollQuestionDraft[] draft = [new("Feedback", PollQuestionKind.LongText, [])];
        Task<CommunityPollInfo> Publish(Guid creator, Guid key) =>
            CommunityPollQueries.CreateAsync(db, "Survey", draft, End, Start, default, creator, key);

        var first = await Publish(host, operation);
        Assert.That((await Publish(Guid.NewGuid(), operation)).Id, Is.Not.EqualTo(first.Id));
        for (var i = 2; i < CommunityPollRules.MaxActive; i++)
            await Publish(host, Guid.NewGuid());
        db.ChangeTracker.Clear();
        var retry = await Publish(host, operation);
        Assert.That(retry.Id, Is.EqualTo(first.Id));
        Assert.That(retry.AlreadyPublished, Is.True);
        Assert.ThrowsAsync<ActivePollLimitException>(() => Publish(host, Guid.NewGuid()));
        Assert.That(await CommunityPollQueries.CloseAsync(db, first.Id, Start.AddSeconds(1)), Is.True);
        Assert.That((await Publish(host, operation)).Id, Is.EqualTo(first.Id));
        Assert.That((await CommunityPollQueries.CardsAsync(db, null, Start.AddMinutes(1), null)).Length,
            Is.EqualTo(CommunityPollRules.MaxActive - 1));
    }

    [Test]
    public async Task TextOrderUsesIndependentKeysAndSnapshotExcludesLaterBallots()
    {
        await using var db = await OpenDatabase();
        var first = AddPlayer(db);
        var second = AddPlayer(db);
        PollQuestionDraft[] draft = [new("Why?", PollQuestionKind.ShortText, []), new("How?", PollQuestionKind.LongText, [])];
        var poll = await CommunityPollQueries.CreateAsync(db, "Survey", draft, End, Start);
        await CommunityPollQueries.VoteAsync(db, poll.Id, first, [new([], "first"), new([], "one")], Start);
        await CommunityPollQueries.VoteAsync(db, poll.Id, second, [new([], "second"), new([], "two")], Start.AddMinutes(1));
        var entries = await db.Set<CommunityPollText>().ToArrayAsync();
        Assert.That(entries.Select(t => t.SortKey).Distinct().Count(), Is.EqualTo(4));
        foreach (var t in entries)
            t.SortKey = (t.UserId == first) == (t.QuestionId == 1) ? Guid.Empty : Guid.Parse("ffffffff-ffff-ffff-ffff-ffffffffffff");
        await db.SaveChangesAsync();
        Assert.That(await CommunityPollQueries.TextsAsync(db, poll.Id, 1, 0), Is.EqualTo(new[] { "first", "second" }));
        Assert.That(await CommunityPollQueries.TextsAsync(db, poll.Id, 2, 0), Is.EqualTo(new[] { "two", "one" }));
        Assert.That(await CommunityPollQueries.TextsAsync(db, poll.Id, 2, 0, Start), Is.EqualTo(new[] { "one" }));
    }

    [Test]
    public async Task BadgeAndCardsTrackOneHundredPlayersWithoutReturningBallots()
    {
        await using var db = await OpenDatabase();
        var players = Enumerable.Range(0, 100).Select(_ => AddPlayer(db)).ToArray();
        PollQuestionDraft[] questions = Enumerable.Range(0, CommunityPollRules.MaxQuestions)
            .Select(_ => new PollQuestionDraft(new string('Я', 400), PollQuestionKind.Multiple,
                Enumerable.Range(1, 12).Select(i => new string('Я', 158) + i.ToString("00")).ToArray())).ToArray();
        for (var i = 0; i < CommunityPollRules.MaxActive; i++)
            await CommunityPollQueries.CreateAsync(db, new string('Я', 100), questions, End.AddSeconds(i), Start);
        db.ChangeTracker.Clear();
        var cards = await CommunityPollQueries.CardsAsync(db, players[0], Start, null);
        var first = cards.First().Id;
        var pending = (await CommunityPollQueries.DetailAsync(db, players[0], first, Start))!;
        var ballot = questions.Select(_ => new PollResponse([1, 2], "")).ToArray();
        foreach (var id in players.Take(50))
            Assert.That(await CommunityPollQueries.VoteAsync(db, first, id, ballot, Start), Is.EqualTo(CommunityPollVoteResult.Success));

        foreach (var id in players)
        {
            var voted = Array.IndexOf(players, id) < 50;
            var badge = await CommunityPollQueries.BadgeAsync(db, id, Start);
            Assert.That(badge.Count, Is.EqualTo(cards.Length - (voted ? 1 : 0)));
            Assert.That(badge.NextExpiry, Is.EqualTo(End.AddSeconds(voted ? 1 : 0).Ticks));
            var page = await CommunityPollQueries.CardsAsync(db, id, Start, null);
            Assert.That(page[0].TotalVotes, Is.EqualTo(50));
            Assert.That(page[0].Answered, Is.EqualTo(voted));
        }
        var own = await CommunityPollQueries.DetailAsync(db, players[0], first, Start, pending.Questions);
        var other = await CommunityPollQueries.DetailAsync(db, players[99], first, Start, pending.Questions);
        Assert.That(own!.Questions[0].Options[0].Votes, Is.EqualTo(50));
        Assert.That(other!.Questions[0].Options[0].Votes, Is.Zero);
        Assert.That(other.Questions[0].Options[0].Selected, Is.False);
        Assert.That(await CommunityPollQueries.BadgeAsync(db, players[99], End.AddDays(1)), Is.EqualTo((0, 0L)));
    }

    private static async Task<SqliteServerDbContext> OpenDatabase()
    {
        var db = new SqliteServerDbContext(new DbContextOptionsBuilder<SqliteServerDbContext>()
            .UseSqlite("Data Source=:memory:;Foreign Keys=True").Options);
        await db.Database.OpenConnectionAsync();
        await db.Database.EnsureCreatedAsync();
        return db;
    }

    private static Guid AddPlayer(ServerDbContext db)
    {
        var id = Guid.NewGuid();
        db.Add(new Player
        {
            UserId = id,
            FirstSeenTime = Start,
            LastSeenTime = Start,
            LastSeenAddress = IPAddress.Loopback,
            LastSeenUserName = id.ToString(),
        });
        return id;
    }
}

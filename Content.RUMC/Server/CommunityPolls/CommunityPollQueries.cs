using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Content.Shared._RuCM.CommunityPolls;
using Microsoft.EntityFrameworkCore;

namespace Content.Server.Database;

internal sealed class ActivePollLimitException : InvalidOperationException;

internal static class CommunityPollQueries
{
    internal static Task<CommunityPollInfo> CreateAsync(ServerDbContext db, string question,
        IReadOnlyList<string> options, DateTime endsAt, DateTime now, CancellationToken cancel = default)
        => CreateAsync(db, question, [new PollQuestionDraft(question, PollQuestionKind.Single, options.ToArray())],
            endsAt, now, cancel);

    internal static async Task<CommunityPollInfo> CreateAsync(ServerDbContext db, string title,
        PollQuestionDraft[] questions, DateTime endsAt, DateTime now, CancellationToken cancel = default,
        Guid? creatorId = null, Guid? operationId = null)
    {
        if (endsAt.Kind != DateTimeKind.Utc || endsAt <= now)
            throw new ArgumentOutOfRangeException(nameof(endsAt), "Expected a future UTC deadline.");
        if (!CommunityPollRules.ValidDraft(title, questions))
            throw new ArgumentException("Invalid poll title, questions or choices.", nameof(questions));

        // Serialize the admission check with other publishers, including on other game servers.
        await using var tx = await db.Database.BeginTransactionAsync(cancel);
        if (db.Database.IsNpgsql())
            await db.Database.ExecuteSqlRawAsync("LOCK TABLE rumc_community_poll IN SHARE ROW EXCLUSIVE MODE", cancel);

        if (operationId != null)
        {
            var existing = await db.Set<CommunityPoll>().AsNoTracking().AsSingleQuery()
                .Include(p => p.Questions.OrderBy(q => q.QuestionId))
                .ThenInclude(q => q.Options.OrderBy(o => o.OptionId))
                .SingleOrDefaultAsync(p => p.CreatorId == creatorId && p.OperationId == operationId, cancel);
            if (existing != null)
                return ToInfo(existing) with { AlreadyPublished = true };
        }

        if (await Polls(db, now, null).CountAsync(cancel) >= CommunityPollRules.MaxActive)
            throw new ActivePollLimitException();

        var poll = new CommunityPoll
        {
            CreatorId = creatorId,
            OperationId = operationId,
            Title = title.Trim(),
            CreatedAt = now,
            EndsAt = endsAt,
            Questions = questions.Select((q, i) => new CommunityPollQuestion
            {
                QuestionId = i + 1,
                Kind = (int) q.Kind,
                IsRequired = q.IsRequired,
                Prompt = q.Prompt.Trim(),
                Options = q.Options.Select((text, j) => new CommunityPollOption
                {
                    OptionId = j + 1,
                    Text = text.Trim(),
                }).ToList(),
            }).ToList(),
        };

        db.Add(poll);
        await db.SaveChangesAsync(cancel);
        await tx.CommitAsync(cancel);
        return ToInfo(poll);
    }

    internal static async Task<List<CommunityPollInfo>> ListAsync(
        ServerDbContext db,
        DateTime now,
        (int Offset, int Limit)? archivePage = null,
        CancellationToken cancel = default)
    {
        if (archivePage is { } page)
        {
            ArgumentOutOfRangeException.ThrowIfNegative(page.Offset);
            ArgumentOutOfRangeException.ThrowIfLessThan(page.Limit, 1);
            ArgumentOutOfRangeException.ThrowIfGreaterThan(page.Limit, 100);
        }

        var polls = Polls(db, now, archivePage);
        var rows = await polls.AsSingleQuery().Include(p => p.Questions.OrderBy(q => q.QuestionId))
            .ThenInclude(q => q.Options.OrderBy(o => o.OptionId)).ToListAsync(cancel);
        return rows.ConvertAll(ToInfo);
    }

    private static IQueryable<CommunityPoll> Polls(
        ServerDbContext db, DateTime now, (int Offset, int Limit)? archivePage)
    {
        var polls = db.Set<CommunityPoll>().AsNoTracking();
        return archivePage is { } page
            ? polls.Where(p => p.EndsAt <= now)
                .OrderByDescending(p => p.EndsAt).ThenBy(p => p.Id)
                .Skip(page.Offset).Take(page.Limit)
            : polls.Where(p => p.CreatedAt <= now && now < p.EndsAt)
                .OrderBy(p => p.EndsAt).ThenBy(p => p.Id);
    }

    internal static async Task<(int Count, long NextExpiry)> BadgeAsync(ServerDbContext db, Guid player, DateTime now)
    {
        var votes = db.Set<CommunityPollVote>();
        var ends = await Polls(db, now, null)
            .Where(p => !votes.Any(v => v.PollId == p.Id && v.UserId == player))
            .Select(p => p.EndsAt).Take(CommunityPollRules.MaxActive).ToArrayAsync();
        return (ends.Length, ends.FirstOrDefault().Ticks);
    }

    internal static async Task<PollCard[]> CardsAsync(ServerDbContext db, Guid? player, DateTime now, int? archivePage)
    {
        const int size = CommunityPollRules.ArchivePageSize;
        var votes = db.Set<CommunityPollVote>();
        var rows = await Polls(db, now, archivePage is { } page ? (checked(page * size), size + 1) : null)
            .Take(archivePage == null ? CommunityPollRules.MaxActive : size + 1)
            .Select(p => new
            {
                p.Id, p.Title, p.CreatedAt, p.EndsAt,
                Count = votes.Count(v => v.PollId == p.Id),
                Own = votes.Any(v => v.PollId == p.Id && v.UserId == player),
            }).ToArrayAsync();
        return rows.Select(p => new PollCard(p.Id, p.Title, p.CreatedAt.Ticks, p.EndsAt.Ticks, p.Count, p.Own)).ToArray();
    }

    internal static async Task<CommunityPollEntry?> DetailAsync(ServerDbContext db, Guid? player,
        Guid id, DateTime now, PollQuestionEntry[]? cached = null)
    {
        var polls = db.Set<CommunityPoll>().AsNoTracking().Where(p => p.Id == id && p.CreatedAt <= now);
        if (player != null)
        {
            var votes = db.Set<CommunityPollVote>();
            var pending = await polls.Where(p => p.EndsAt > now &&
                    !votes.Any(v => v.PollId == p.Id && v.UserId == player))
                .Select(p => new { p.Title, p.CreatedAt, p.EndsAt, Count = votes.Count(v => v.PollId == id) })
                .SingleOrDefaultAsync();
            if (pending != null)
            {
                // Question definitions never change. Do not query hidden results for a pending ballot.
                var questions = cached ?? ToInfo(await polls.AsSingleQuery().Include(p => p.Questions.OrderBy(q => q.QuestionId))
                    .ThenInclude(q => q.Options.OrderBy(o => o.OptionId)).SingleAsync()).Questions;
                return new CommunityPollEntry(id, pending.Title, pending.CreatedAt.Ticks, pending.EndsAt.Ticks,
                    pending.Count, false, questions);
            }
            // Recheck in the result query so a concurrent ballot deletion cannot reveal live totals.
            polls = polls.Where(p => p.EndsAt <= now || votes.Any(v => v.PollId == id && v.UserId == player));
        }
        return (await EntriesAsync(db, polls, player)).SingleOrDefault();
    }

    private static async Task<CommunityPollEntry[]> EntriesAsync(ServerDbContext db,
        IQueryable<CommunityPoll> polls, Guid? userId, CancellationToken cancel = default)
    {
        var votes = db.Set<CommunityPollVote>();
        var picks = db.Set<CommunityPollSelection>();
        var texts = db.Set<CommunityPollText>();
        // One snapshot for participation, the recipient's answers and the counts.
        var rows = await polls.AsSingleQuery().Select(p => new
        {
            p.Id, p.Title, p.CreatedAt, p.EndsAt,
            Count = votes.Count(v => v.PollId == p.Id),
            Own = votes.Any(v => v.PollId == p.Id && v.UserId == userId),
            Questions = p.Questions.OrderBy(q => q.QuestionId).Select(q => new
            {
                q.QuestionId, q.Prompt, q.Kind, q.IsRequired,
                Respondents = q.IsRequired ? 0
                    : q.Kind == (int) PollQuestionKind.ShortText || q.Kind == (int) PollQuestionKind.LongText
                        ? texts.Count(t => t.PollId == q.PollId && t.QuestionId == q.QuestionId)
                        : picks.Where(s => s.PollId == q.PollId && s.QuestionId == q.QuestionId)
                            .Select(s => s.UserId).Distinct().Count(),
                OwnText = texts.Where(t => t.PollId == q.PollId && t.QuestionId == q.QuestionId && t.UserId == userId)
                    .Select(t => t.Text).FirstOrDefault(),
                Options = q.Options.OrderBy(o => o.OptionId).Select(o => new CommunityPollAnswer(o.OptionId, o.Text,
                    picks.Count(s => s.PollId == o.PollId && s.QuestionId == o.QuestionId && s.OptionId == o.OptionId),
                    picks.Any(s => s.PollId == o.PollId && s.QuestionId == o.QuestionId && s.OptionId == o.OptionId
                        && s.UserId == userId))).ToArray(),
            }).ToArray(),
        }).ToArrayAsync(cancel);

        return rows.Select(p => new CommunityPollEntry(p.Id, p.Title, p.CreatedAt.Ticks, p.EndsAt.Ticks, p.Count,
            p.Own, p.Questions.Select(q => new PollQuestionEntry(q.QuestionId, q.Prompt, (PollQuestionKind) q.Kind,
                q.Options,
                q.OwnText, q.IsRequired, q.IsRequired ? p.Count : q.Respondents))
                .ToArray())).ToArray();
    }

    private static CommunityPollInfo ToInfo(CommunityPoll poll)
        => new(poll.Id, poll.Title, DateTime.SpecifyKind(poll.CreatedAt, DateTimeKind.Utc),
            DateTime.SpecifyKind(poll.EndsAt, DateTimeKind.Utc),
            poll.Questions.Select(q => new PollQuestionEntry(q.QuestionId, q.Prompt, (PollQuestionKind) q.Kind,
                q.Options.Select(o => new CommunityPollAnswer(o.OptionId, o.Text, 0, false)).ToArray(), null, q.IsRequired, 0))
                .ToArray());

    internal static async Task<bool> CloseAsync(ServerDbContext db, Guid id, DateTime now)
        => await db.Set<CommunityPoll>().Where(p => p.Id == id && p.CreatedAt < now && p.EndsAt > now)
            .ExecuteUpdateAsync(set => set.SetProperty(p => p.EndsAt, now)) == 1;

    internal static Task<CommunityPollVoteResult> VoteAsync(ServerDbContext db, Guid pollId, Guid userId,
        int optionId, DateTime now, CancellationToken cancel = default)
        => VoteAsync(db, pollId, userId, [new PollResponse([optionId], "")], now, cancel);

    internal static async Task<CommunityPollVoteResult> VoteAsync(ServerDbContext db, Guid pollId, Guid userId,
        PollResponse[] answers, DateTime now, CancellationToken cancel = default)
    {
        await using var tx = await db.Database.BeginTransactionAsync(cancel);
        // SQLite's write transaction already serializes closing a poll against submitting a ballot.
        // On PostgreSQL share the poll row between voters while blocking an early close until commit.
        IQueryable<CommunityPoll> polls = db.Set<CommunityPoll>();
        if (db.Database.IsNpgsql())
            polls = db.Set<CommunityPoll>().FromSqlInterpolated(
                $"SELECT * FROM rumc_community_poll WHERE id = {pollId} FOR SHARE");

        var poll = await polls.AsNoTracking().Where(p => p.Id == pollId).Select(p => new
        {
            p.CreatedAt, p.EndsAt,
            Questions = p.Questions.OrderBy(q => q.QuestionId).Select(q => new
                { q.Kind, q.QuestionId, q.IsRequired, Count = q.Options.Count }).ToArray(),
        }).SingleOrDefaultAsync(cancel);

        if (poll == null)
            return CommunityPollVoteResult.PollNotFound;
        if (now < poll.CreatedAt || now >= poll.EndsAt)
            return CommunityPollVoteResult.PollNotOpen;
        if (answers.Length == 0 || answers.Length != poll.Questions.Length)
            return CommunityPollVoteResult.InvalidOption;

        for (var i = 0; i < answers.Length; i++)
        {
            var q = poll.Questions[i];
            if (!CommunityPollRules.ValidResponse((PollQuestionKind) q.Kind, q.Count, q.IsRequired, answers[i]))
                return CommunityPollVoteResult.InvalidOption;
        }

        if (!answers.Any(CommunityPollRules.HasAnswer))
            return CommunityPollVoteResult.InvalidOption;

        var inserted = await db.Database.ExecuteSqlInterpolatedAsync($"""
            INSERT INTO rumc_poll_ballot (poll_id, user_id, voted_at)
            SELECT {pollId}, user_id, {now} FROM player WHERE user_id = {userId}
            ON CONFLICT (poll_id, user_id) DO NOTHING
            """, cancel);
        if (inserted == 0)
            return await db.Player.AnyAsync(p => p.UserId == userId, cancel)
                ? CommunityPollVoteResult.AlreadyVoted : CommunityPollVoteResult.PlayerNotFound;

        for (var i = 0; i < answers.Length; i++)
        {
            var question = poll.Questions[i].QuestionId;
            var answer = answers[i];
            if (!string.IsNullOrWhiteSpace(answer.Text))
                db.Add(new CommunityPollText
                    { PollId = pollId, UserId = userId, QuestionId = question, Text = answer.Text.Trim() });
            foreach (var choice in answer.Options)
                db.Add(new CommunityPollSelection
                    { PollId = pollId, UserId = userId, QuestionId = question, OptionId = choice });
        }

        await db.SaveChangesAsync(cancel);
        await tx.CommitAsync(cancel);
        return CommunityPollVoteResult.Success;
    }

    internal static async Task<CommunityPollResults?> ResultsAsync(
        ServerDbContext db, Guid pollId, CancellationToken cancel = default)
    {
        var entries = await EntriesAsync(db, db.Set<CommunityPoll>().Where(p => p.Id == pollId), null, cancel);
        return entries.SingleOrDefault() is { } poll
            ? new CommunityPollResults(poll.Id, poll.Title, poll.TotalVotes, poll.Questions) : null;
    }

    internal static Task<string[]> TextsAsync(ServerDbContext db, Guid pollId, int questionId, int page,
        DateTime? snapshot = null)
    {
        const int size = CommunityPollRules.TextPageSize;
        var texts = db.Set<CommunityPollText>().Where(t => t.PollId == pollId && t.QuestionId == questionId);
        if (snapshot is { } at)
            texts = texts.Where(t => db.Set<CommunityPollVote>().Any(v =>
                v.PollId == t.PollId && v.UserId == t.UserId && v.VotedAt <= at));
        return texts.OrderBy(t => t.SortKey).Skip(checked(page * size)).Take(size + 1).Select(t => t.Text).ToArrayAsync();
    }
}

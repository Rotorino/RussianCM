using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Content.Shared._RuCM.CommunityPolls;
using Robust.Shared.Network;

namespace Content.Server.Database;

public sealed record CommunityPollInfo(Guid Id, string Question, DateTime CreatedAt,
    DateTime EndsAt, PollQuestionEntry[] Questions)
{
    internal bool AlreadyPublished { get; init; }

    // Convenience for callers of the original single-question API.
    public IReadOnlyList<CommunityPollChoice> Options => Questions[0].Options
        .Select(o => new CommunityPollChoice(o.Id, o.Text)).ToArray();
}

public sealed record CommunityPollChoice(int OptionId, string Text);

public sealed record CommunityPollResults(Guid PollId, string Question, int TotalVotes, PollQuestionEntry[] Questions)
{
    public CommunityPollAnswer[] Options => Questions[0].Options;
}

public enum CommunityPollVoteResult
{
    Success,
    PollNotFound,
    PollNotOpen,
    InvalidOption,
    PlayerNotFound,
    AlreadyVoted,
}

public partial interface IServerDbManager
{
    Task<(int Count, long NextExpiry)> GetPollBadgeAsync(NetUserId player);
    Task<PollCard[]> GetPollCardsAsync(NetUserId? player, int? archivePage);
    Task<CommunityPollEntry?> GetPollDetailAsync(NetUserId? player, Guid pollId, PollQuestionEntry[]? cached = null);
    Task<string[]> GetCommunityPollTextsAsync(Guid pollId, int questionId, int page, DateTime? snapshot = null);
    Task<CommunityPollInfo> PublishPollAsync(NetUserId creator, Guid operationId, string title,
        PollQuestionDraft[] questions, DateTime endsAt);
    Task<bool> CloseCommunityPollAsync(Guid pollId);
    Task<CommunityPollInfo> CreateCommunityPollAsync(
        string title, PollQuestionDraft[] questions, DateTime endsAt, CancellationToken cancel = default);
    Task<CommunityPollVoteResult> VoteCommunityPollAsync(
        Guid pollId, NetUserId player, PollResponse[] answers, CancellationToken cancel = default);

    /// <summary>
    /// Opens a poll immediately. Requires a future UTC deadline and at least two distinct,
    /// non-empty choices. The caller authorizes the creator before invoking this method.
    /// </summary>
    Task<CommunityPollInfo> CreateCommunityPollAsync(
        string question,
        IReadOnlyList<string> options,
        DateTime endsAt,
        CancellationToken cancel = default);

    Task<List<CommunityPollInfo>> GetActiveCommunityPollsAsync(CancellationToken cancel = default);

    /// <summary>Returns closed polls, most recently closed first, in pages of up to 100.</summary>
    Task<List<CommunityPollInfo>> GetPastCommunityPollsAsync(
        int offset = 0,
        int limit = 50,
        CancellationToken cancel = default);

    /// <summary>Use the authenticated session's user ID. The first accepted vote is final.</summary>
    Task<CommunityPollVoteResult> VoteCommunityPollAsync(
        Guid pollId,
        NetUserId player,
        int optionId,
        CancellationToken cancel = default);

    /// <summary>Returns aggregate counts for an active or closed poll, or null if it does not exist.</summary>
    Task<CommunityPollResults?> GetCommunityPollResultsAsync(Guid pollId, CancellationToken cancel = default);
}

public sealed partial class ServerDbManager
{
    public Task<(int Count, long NextExpiry)> GetPollBadgeAsync(NetUserId player)
    {
        DbReadOpsMetric.Inc();
        return RunDbCommand(() => _db.GetPollBadgeAsync(player.UserId));
    }

    public Task<PollCard[]> GetPollCardsAsync(NetUserId? player, int? archivePage)
    {
        DbReadOpsMetric.Inc();
        return RunDbCommand(() => _db.GetPollCardsAsync(player?.UserId, archivePage));
    }

    public Task<CommunityPollEntry?> GetPollDetailAsync(NetUserId? player, Guid pollId, PollQuestionEntry[]? cached = null)
    {
        DbReadOpsMetric.Inc();
        return RunDbCommand(() => _db.GetPollDetailAsync(player?.UserId, pollId, cached));
    }

    public Task<string[]> GetCommunityPollTextsAsync(Guid pollId, int questionId, int page, DateTime? snapshot = null)
    {
        DbReadOpsMetric.Inc();
        return RunDbCommand(() => _db.GetCommunityPollTextsAsync(pollId, questionId, page, snapshot));
    }

    public Task<CommunityPollInfo> PublishPollAsync(NetUserId creator, Guid operationId, string title,
        PollQuestionDraft[] questions, DateTime endsAt)
    {
        var copy = questions.Select(q => q with { Options = q.Options.ToArray() }).ToArray();
        DbWriteOpsMetric.Inc();
        return RunDbCommand(() => _db.CreateCommunityPollAsync(title, copy, endsAt, default, creator.UserId, operationId));
    }

    public Task<bool> CloseCommunityPollAsync(Guid pollId)
    {
        DbWriteOpsMetric.Inc();
        return RunDbCommand(() => _db.CloseCommunityPollAsync(pollId));
    }

    public Task<CommunityPollInfo> CreateCommunityPollAsync(
        string question, IReadOnlyList<string> options, DateTime endsAt, CancellationToken cancel = default)
        => CreateCommunityPollAsync(question,
            [new PollQuestionDraft(question, PollQuestionKind.Single, options.ToArray())], endsAt, cancel);

    public Task<CommunityPollInfo> CreateCommunityPollAsync(
        string title, PollQuestionDraft[] questions, DateTime endsAt, CancellationToken cancel = default)
    {
        var copy = questions.Select(q => q with { Options = q.Options.ToArray() }).ToArray();
        DbWriteOpsMetric.Inc();
        return RunDbCommand(() => _db.CreateCommunityPollAsync(title, copy, endsAt, cancel));
    }

    public Task<List<CommunityPollInfo>> GetActiveCommunityPollsAsync(CancellationToken cancel = default)
    {
        DbReadOpsMetric.Inc();
        return RunDbCommand(() => _db.GetCommunityPollsAsync(cancel));
    }

    public Task<List<CommunityPollInfo>> GetPastCommunityPollsAsync(
        int offset = 0,
        int limit = 50,
        CancellationToken cancel = default)
    {
        DbReadOpsMetric.Inc();
        return RunDbCommand(() => _db.GetCommunityPollsAsync(cancel, (offset, limit)));
    }

    public Task<CommunityPollVoteResult> VoteCommunityPollAsync(
        Guid pollId, NetUserId player, int optionId, CancellationToken cancel = default)
        => VoteCommunityPollAsync(pollId, player, [new PollResponse([optionId], "")], cancel);

    public Task<CommunityPollVoteResult> VoteCommunityPollAsync(
        Guid pollId, NetUserId player, PollResponse[] answers, CancellationToken cancel = default)
    {
        var copy = answers.Select(a => a with { Options = a.Options.ToArray() }).ToArray();
        DbWriteOpsMetric.Inc();
        return RunDbCommand(() => _db.VoteCommunityPollAsync(pollId, player.UserId, copy, cancel));
    }

    public Task<CommunityPollResults?> GetCommunityPollResultsAsync(Guid pollId, CancellationToken cancel = default)
    {
        DbReadOpsMetric.Inc();
        return RunDbCommand(() => _db.GetCommunityPollResultsAsync(pollId, cancel));
    }
}

public abstract partial class ServerDbBase
{
    internal async Task<(int Count, long NextExpiry)> GetPollBadgeAsync(Guid player)
    {
        await using var guard = await GetDb();
        return await CommunityPollQueries.BadgeAsync(guard.DbContext, player, DateTime.UtcNow);
    }

    internal async Task<PollCard[]> GetPollCardsAsync(Guid? player, int? archivePage)
    {
        await using var guard = await GetDb();
        return await CommunityPollQueries.CardsAsync(guard.DbContext, player, DateTime.UtcNow, archivePage);
    }

    internal async Task<CommunityPollEntry?> GetPollDetailAsync(Guid? player, Guid pollId, PollQuestionEntry[]? cached)
    {
        await using var guard = await GetDb();
        return await CommunityPollQueries.DetailAsync(guard.DbContext, player, pollId, DateTime.UtcNow, cached);
    }

    internal async Task<string[]> GetCommunityPollTextsAsync(Guid pollId, int questionId, int page, DateTime? snapshot)
    {
        await using var guard = await GetDb();
        return await CommunityPollQueries.TextsAsync(guard.DbContext, pollId, questionId, page, snapshot);
    }

    internal async Task<bool> CloseCommunityPollAsync(Guid pollId)
    {
        await using var guard = await GetDb();
        return await CommunityPollQueries.CloseAsync(guard.DbContext, pollId, DateTime.UtcNow);
    }

    internal async Task<CommunityPollInfo> CreateCommunityPollAsync(
        string question, PollQuestionDraft[] options, DateTime endsAt, CancellationToken cancel,
        Guid? creatorId = null, Guid? operationId = null)
    {
        await using var guard = await GetDb(cancel);
        return await CommunityPollQueries.CreateAsync(guard.DbContext, question, options, endsAt, DateTime.UtcNow, cancel, creatorId, operationId);
    }

    internal async Task<List<CommunityPollInfo>> GetCommunityPollsAsync(
        CancellationToken cancel, (int Offset, int Limit)? archivePage = null)
    {
        await using var guard = await GetDb(cancel);
        return await CommunityPollQueries.ListAsync(guard.DbContext, DateTime.UtcNow, archivePage, cancel);
    }

    internal async Task<CommunityPollVoteResult> VoteCommunityPollAsync(
        Guid pollId, Guid userId, PollResponse[] answers, CancellationToken cancel)
    {
        await using var guard = await GetDb(cancel);
        return await CommunityPollQueries.VoteAsync(guard.DbContext, pollId, userId, answers, DateTime.UtcNow, cancel);
    }

    internal async Task<CommunityPollResults?> GetCommunityPollResultsAsync(Guid pollId, CancellationToken cancel)
    {
        await using var guard = await GetDb(cancel);
        return await CommunityPollQueries.ResultsAsync(guard.DbContext, pollId, cancel);
    }
}

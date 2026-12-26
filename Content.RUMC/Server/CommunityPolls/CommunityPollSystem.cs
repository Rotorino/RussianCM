using System.Linq;
using System.Threading.Tasks;
using Content.Server.Administration.Managers;
using Content.Server.Database;
using Content.Server.GameTicking;
using Content.Shared._RuCM.CommunityPolls;
using Content.Shared.Administration;
using Robust.Server.Player;
using Robust.Shared.Enums;
using Robust.Shared.Network;
using Robust.Shared.Player;
using Robust.Shared.Timing;

namespace Content.Server._RuCM.CommunityPolls;

public sealed partial class CommunityPollSystem : EntitySystem
{
    [Dependency] private IServerDbManager _db = default!;
    [Dependency] private IPlayerManager _players = default!;
    [Dependency] private GameTicker _ticker = default!;
    [Dependency] private IGameTiming _timing = default!;
    [Dependency] private IAdminManager _admins = default!;
    [Dependency] private INetManager _net = default!;

    private sealed class SessionState
    {
        public readonly Dictionary<PollAction, TimeSpan> Next = [];
        public bool Pending;
        public Guid Version;
        public PollCard[] Active = [];
        public (Guid Poll, int Question, DateTime At, Guid Version)? Reading;
    }

    private readonly Dictionary<ICommonSession, SessionState> _sessions = [];
    private readonly Dictionary<Guid, PollQuestionEntry[]> _questions = [];

    public override void Initialize()
    {
        base.Initialize();
        _players.PlayerStatusChanged += OnStatusChanged;
    }

    public override void Shutdown()
    {
        _players.PlayerStatusChanged -= OnStatusChanged;
        _sessions.Clear();
        _questions.Clear();
        base.Shutdown();
    }

    private void OnStatusChanged(object? sender, SessionStatusEventArgs args)
    {
        if (args.NewStatus == SessionStatus.Disconnected)
            _sessions.Remove(args.Session);
    }

    private bool Authorized(ICommonSession session, PollAction action)
    {
        if (session.Status != SessionStatus.InGame)
            return false;

        return action switch
        {
            PollAction.Badge or PollAction.List or PollAction.Detail or PollAction.Vote =>
                !_ticker.UserHasJoinedGame(session),
            PollAction.AdminList or PollAction.AdminDetail =>
                _admins.HasAdminFlag(session, AdminFlags.Admin) || _admins.HasAdminFlag(session, AdminFlags.Host),
            PollAction.Create or PollAction.Close or PollAction.ReadText => _admins.HasAdminFlag(session, AdminFlags.Host),
            _ => false,
        };
    }

    internal void OnRequest(MsgPollRequest request)
    {
        if (!_players.TryGetSessionByChannel(request.MsgChannel, out var session)
            || !Authorized(session, request.Action)
            || request.ArchivePage is < 0 or > int.MaxValue / CommunityPollRules.ArchivePageSize
            || request.TextPage is < 0 or > int.MaxValue / CommunityPollRules.TextPageSize)
            return;

        if (!_sessions.TryGetValue(session, out var state))
            _sessions.Add(session, state = new SessionState());

        var now = _timing.RealTime;
        var interval = TimeSpan.FromMilliseconds(request.Action switch
        {
            PollAction.Create or PollAction.Close => 1500,
            PollAction.ReadText or PollAction.Vote or PollAction.Badge => 750,
            _ => 350,
        });
        // Allow two quick reads when navigating. Only one database operation may run per session.
        var next = state.Next.GetValueOrDefault(request.Action);
        if (state.Pending || next > now + interval)
        {
            Reply(session, new PollReply { RequestId = request.RequestId, Status = CommunityPollStatus.Busy });
            return;
        }
        state.Next[request.Action] = (next > now ? next : now) + interval;
        state.Pending = true;
        _ = HandleAsync(session, state, request);
    }

    private async Task HandleAsync(ICommonSession session, SessionState state, MsgPollRequest request)
    {
        var reply = new PollReply { RequestId = request.RequestId, PollId = request.PollId };
        var changed = false;
        try
        {
            switch (request.Action)
            {
                case PollAction.Badge:
                    (reply.Unanswered, reply.NextExpiry) = await _db.GetPollBadgeAsync(session.UserId);
                    break;
                case PollAction.List:
                case PollAction.AdminList:
                    var cards = await _db.GetPollCardsAsync(
                        request.Action == PollAction.List ? session.UserId : null, request.ArchivePage);
                    if (request.Action == PollAction.List && request.ArchivePage == null)
                    {
                        // The id of the last full response is a version scoped to this session.
                        if (state.Version != Guid.Empty && request.KnownVersion == state.Version
                            && cards.SequenceEqual(state.Active))
                        {
                            reply.Status = CommunityPollStatus.Unchanged;
                            break;
                        }
                        state.Version = request.RequestId;
                        state.Active = cards;
                    }
                    const int size = CommunityPollRules.ArchivePageSize;
                    reply.More = request.ArchivePage != null && cards.Length > size;
                    reply.Cards = reply.More ? cards[..size] : cards;
                    break;
                case PollAction.Vote:
                    var result = await _db.VoteCommunityPollAsync(request.PollId, session.UserId, request.Answers);
                    reply.Status = result switch
                    {
                        CommunityPollVoteResult.Success or CommunityPollVoteResult.AlreadyVoted => CommunityPollStatus.Ok,
                        CommunityPollVoteResult.PollNotOpen or CommunityPollVoteResult.PollNotFound => CommunityPollStatus.Closed,
                        CommunityPollVoteResult.InvalidOption => CommunityPollStatus.InvalidChoice,
                        _ => CommunityPollStatus.Unavailable,
                    };
                    if (reply.Status == CommunityPollStatus.Ok)
                        goto case PollAction.Detail;
                    break;
                case PollAction.Detail:
                case PollAction.AdminDetail:
                    var admin = request.Action == PollAction.AdminDetail;
                    _questions.TryGetValue(request.PollId, out var cached);
                    reply.Detail = await _db.GetPollDetailAsync(admin ? null : session.UserId, request.PollId, cached);
                    if (reply.Detail == null)
                        reply.Status = CommunityPollStatus.Closed;
                    else if (!admin && !reply.Detail.Answered && reply.Detail.EndsAt > DateTime.UtcNow.Ticks && cached == null)
                    {
                        // Only the immutable, unvoted form is shared. Never cache results or text.
                        if (_questions.Count >= CommunityPollRules.MaxActive)
                            _questions.Clear();
                        _questions[request.PollId] = reply.Detail.Questions;
                    }
                    break;
                case PollAction.Create:
                    if (request.OperationId == Guid.Empty || request.Minutes is < 1 or > CommunityPollRules.MaxMinutes
                        || !CommunityPollRules.ValidDraft(request.Title, request.Questions))
                    {
                        reply.Status = CommunityPollStatus.InvalidChoice;
                        break;
                    }
                    var poll = await _db.PublishPollAsync(session.UserId, request.OperationId, request.Title,
                        request.Questions, DateTime.UtcNow.AddMinutes(request.Minutes));
                    reply.PollId = poll.Id;
                    changed = !poll.AlreadyPublished;
                    break;
                case PollAction.Close:
                    changed = await _db.CloseCommunityPollAsync(request.PollId);
                    if (!changed)
                        reply.Status = CommunityPollStatus.Closed;
                    _questions.Remove(request.PollId);
                    break;
                case PollAction.ReadText:
                    var fresh = request.TextPage == 0 && request.KnownVersion == Guid.Empty;
                    if (fresh)
                        state.Reading = (request.PollId, request.QuestionId, DateTime.UtcNow, request.RequestId);
                    if (state.Reading is not { } reading || reading.Poll != request.PollId
                        || reading.Question != request.QuestionId || !fresh && request.KnownVersion != reading.Version)
                    {
                        reply.Status = CommunityPollStatus.InvalidChoice;
                        break;
                    }
                    var texts = await _db.GetCommunityPollTextsAsync(request.PollId, request.QuestionId,
                        request.TextPage, reading.At);
                    reply.More = texts.Length > CommunityPollRules.TextPageSize;
                    reply.Texts = reply.More ? texts[..CommunityPollRules.TextPageSize] : texts;
                    break;
            }
        }
        catch (ActivePollLimitException)
        {
            reply.Status = CommunityPollStatus.Full;
        }
        catch (Exception ex)
        {
            // Database exceptions may include parameter values. Do not copy ballot contents to logs.
            Log.Error($"Community poll {request.Action} failed ({request.RequestId}): {ex.GetType().Name}");
            reply = new PollReply { RequestId = request.RequestId, Status = CommunityPollStatus.Unavailable };
        }
        finally
        {
            state.Pending = false;
        }

        if (changed)
        {
            Log.Info($"Community poll {reply.PollId}: {request.Action} by {session.UserId}");
            RaiseNetworkEvent(new CommunityPollChangedEvent());
        }

        if (!_sessions.ContainsKey(session) || !session.Channel.IsConnected || !Authorized(session, request.Action))
            return;

        if (request.Action == PollAction.ReadText && reply.Status == CommunityPollStatus.Ok)
            Log.Info($"Community poll {request.PollId}: {session.UserId} read question {request.QuestionId}, " +
                     $"page {request.TextPage}, {reply.Texts.Length} responses");
        Reply(session, reply);
    }

    private void Reply(ICommonSession session, PollReply reply)
    {
        reply.ServerTime = DateTime.UtcNow.Ticks;
        _net.ServerSendMessage(new MsgPollReply { Body = reply }, session.Channel);
    }
}

using System.Linq;
using Content.Shared._RuCM.CommunityPolls;
using Robust.Shared.Network;
using Robust.Shared.Timing;

namespace Content.Client.RUMC.CommunityPolls;

public sealed partial class CommunityPollClientSystem : EntitySystem
{
    [Dependency] private IClientNetManager _net = default!;
    [Dependency] private IGameTiming _timing = default!;

    private CommunityPollWindow? _window;
    private PollCard[] _active = [];
    private Guid _version;
    private long _nextExpiry;
    private MsgPollRequest? _request;
    private bool _attached;
    private bool _sent;
    private bool _changed;
    private TimeSpan _nextSend;
    private TimeSpan _timeout;
    private TimeSpan _refresh;
    private TimeSpan _tick;
    private long _clockOffset;

    // Keep countdowns on server time even when the client's wall clock is wrong.
    private long Now => _timing.RealTime.Ticks + _clockOffset;
    public int Unanswered { get; private set; }
    public event Action? Changed;

    public override void Initialize()
    {
        base.Initialize();
        SubscribeNetworkEvent<CommunityPollChangedEvent>(_ => _changed = true);
    }

    public override void Shutdown()
    {
        Detach();
        base.Shutdown();
    }

    internal void Attach()
    {
        _attached = true;
        Request(PollAction.Badge);
    }

    internal void Detach()
    {
        _attached = false;
        _window?.Close();
        _request = null;
        _active = [];
        _version = Guid.Empty;
        _nextExpiry = 0;
        Unanswered = 0;
    }

    internal void Open()
    {
        if (_window != null)
        {
            _window.MoveToFront();
            return;
        }

        var window = new CommunityPollWindow();
        _window = window;
        window.OnClose += () =>
        {
            _window = null;
            _active = [];
            _version = Guid.Empty;
            _request = null;
            _refresh = TimeSpan.Zero;
        };
        window.LoadPage += page => Request(PollAction.List, page);
        window.LoadDetail += id => Request(PollAction.Detail, poll: id);
        window.Submit += (poll, answers) => Request(PollAction.Vote, poll: poll, answers: answers);
        window.OpenCentered();
        // A pending badge request may finish later. Its id cannot match the new window request.
        _request = null;
        Request(PollAction.List);
    }

    private void Request(PollAction action, int? page = null, Guid poll = default, PollResponse[]? answers = null)
    {
        if (_request != null || !_attached)
            return;

        _request = new MsgPollRequest
        {
            Action = action,
            ArchivePage = page,
            KnownVersion = action == PollAction.List && page == null && _window?.ArchivePage == null
                ? _version : Guid.Empty,
            PollId = poll,
            Answers = answers ?? [],
        };
        _sent = false;
        _timeout = TimeSpan.Zero;
        _window?.SetBusy(true);
    }

    public override void FrameUpdate(float frameTime)
    {
        base.FrameUpdate(frameTime);
        if (!_attached)
            return;

        var time = _timing.RealTime;
        if (_request != null && _timeout != TimeSpan.Zero && time >= _timeout)
        {
            _request = null;
            _window?.SetBusy(false);
            _window?.ShowStatus(CommunityPollStatus.Unavailable);
            _refresh = time + TimeSpan.FromSeconds(15);
        }
        if (_request != null && !_sent && time >= _nextSend && _net.IsConnected)
        {
            // Lobby initialization can precede the first connected frame by many seconds.
            if (_timeout == TimeSpan.Zero)
                _timeout = time + TimeSpan.FromSeconds(15);
            _sent = true;
            _nextSend = time + TimeSpan.FromMilliseconds(100);
            _net.ClientSendMessage(_request);
        }

        if (time < _tick)
            return;

        _tick = time + TimeSpan.FromSeconds(1);
        var now = Now;
        _window?.UpdateTimes(now);
        if (_request != null)
            return;

        var expired = _nextExpiry != 0 && _nextExpiry <= now;
        if (_window is { ArchivePage: null } && _active.Length > 0 && _active[0].EndsAt <= now)
            expired = true;
        if (time >= _refresh || _changed || expired)
        {
            _changed = false;
            Request(_window is { ArchivePage: null } ? PollAction.List : PollAction.Badge);
        }
    }

    internal void OnPage(PollReply response)
    {
        if (_request == null || response.RequestId != _request.RequestId)
            return;

        if (response.Status == CommunityPollStatus.Busy)
        {
            _sent = false;
            _nextSend = _timing.RealTime + TimeSpan.FromMilliseconds(400);
            return;
        }

        var request = _request;
        _request = null;
        _window?.SetBusy(false);
        _clockOffset = response.ServerTime - _timing.RealTime.Ticks;
        if (response.Status == CommunityPollStatus.Unchanged)
        {
            _refresh = _timing.RealTime + TimeSpan.FromSeconds(30);
            return;
        }
        _window?.ShowStatus(response.Status);
        if (response.Status != CommunityPollStatus.Ok)
        {
            _version = Guid.Empty;
            if (response.Status == CommunityPollStatus.Closed)
                _changed = true;
            _refresh = _timing.RealTime + TimeSpan.FromSeconds(15);
            return;
        }
        switch (request.Action)
        {
            case PollAction.Badge:
                _refresh = _timing.RealTime + TimeSpan.FromSeconds(60);
                SetBadge(response.Unanswered, response.NextExpiry);
                break;
            case PollAction.List:
                if (request.ArchivePage == null)
                {
                    _active = response.Cards;
                    _version = request.RequestId;
                    _refresh = _timing.RealTime + TimeSpan.FromSeconds(30);
                    UpdateBadge();
                }
                _window?.ShowPage(response.Cards, request.ArchivePage, response.More, Now);
                break;
            case PollAction.Detail:
            case PollAction.Vote:
                if (response.Detail is not { } poll || poll.Id != request.PollId)
                    return;
                if (_window?.ArchivePage == null)
                {
                    if (poll.EndsAt <= Now)
                    {
                        _changed = true;
                        return;
                    }
                    var index = Array.FindIndex(_active, p => p.Id == poll.Id);
                    if (index >= 0)
                        _active[index] = _active[index] with { Answered = poll.Answered, TotalVotes = poll.TotalVotes };
                    UpdateBadge();
                }
                _window?.ShowDetail(poll);
                break;
        }
    }

    private void UpdateBadge()
    {
        var now = Now;
        var pending = _active.Where(p => !p.Answered && p.EndsAt > now).ToArray();
        SetBadge(pending.Length, pending.FirstOrDefault()?.EndsAt ?? 0);
    }

    private void SetBadge(int count, long nextExpiry)
    {
        _nextExpiry = nextExpiry;
        Unanswered = count;
        Changed?.Invoke();
    }
}

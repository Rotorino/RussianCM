using Content.Client.Administration.Managers;
using Content.Shared._RuCM.CommunityPolls;
using Content.Shared.Administration;
using Robust.Client.UserInterface.Controls;
using Robust.Client.UserInterface.CustomControls;
using Robust.Shared.Timing;
using Robust.Shared.Network;
using Palette = Content.Client.CMU14.Interface.CrtTerminalPalette;

namespace Content.Client.RUMC.CommunityPolls;

public sealed partial class CommunityPollAdminSystem : EntitySystem
{
    [Dependency] private IClientAdminManager _admins = default!;
    [Dependency] private IGameTiming _timing = default!;

    [Dependency] private INetManager _net = default!;
    private TimeSpan? _retry;
    private CommunityPollWindow? _window;
    private PollEditorWindow? _editor;
    private DefaultWindow? _reader;
    private MsgPollRequest? _pending;
    private TimeSpan _timeout;
    private string _prompt = "";
    private bool Host => _admins.HasFlag(AdminFlags.Host);

    public override void Initialize()
    {
        base.Initialize();
        _admins.AdminStatusUpdated += Close;
    }

    public override void Shutdown()
    {
        _admins.AdminStatusUpdated -= Close;
        Close();
        base.Shutdown();
    }

    private void Close() => _window?.Close();

    public void Open()
    {
        if (!Host && !_admins.HasFlag(AdminFlags.Admin))
            return;
        if (_window != null)
        {
            _window.MoveToFront();
            return;
        }

        _window = new CommunityPollWindow();
        _window.SetAdmin(Host);
        _window.OnClose += () =>
        {
            _editor?.Close();
            _reader?.Close();
            _pending = null;
            _window = null;
        };
        _window.LoadPage += page => Load(page);
        _window.LoadDetail += id => Send(new MsgPollRequest { Action = PollAction.AdminDetail, PollId = id });
        _window.Create += Edit;
        _window.End += id => Send(new MsgPollRequest { Action = PollAction.Close, PollId = id });
        _window.ReadText += (id, q) =>
        {
            if (_pending != null)
                return;
            _prompt = q.Prompt;
            Read(id, q.Id, 0);
        };
        _window.OpenCentered();
        Load(null);
    }

    private void Load(int? page, Guid focus = default)
        => Send(new MsgPollRequest { Action = PollAction.AdminList, ArchivePage = page, PollId = focus });

    private void Edit()
    {
        if (!Host)
            return;
        if (_editor != null)
        {
            _editor.MoveToFront();
            return;
        }

        _editor = new PollEditorWindow();
        _editor.Submit += Send;
        _editor.OnClose += () => _editor = null;
        _editor.OpenCentered();
    }

    private void Send(MsgPollRequest request)
    {
        if (_window == null || _pending != null)
            return;
        _pending = request;
        _timeout = _timing.RealTime + TimeSpan.FromSeconds(15);
        _window.SetBusy(true);
        _editor?.SetBusy(true);
        _retry = null;
        _net.ClientSendMessage(request);
    }

    public override void FrameUpdate(float frameTime)
    {
        base.FrameUpdate(frameTime);
        if (_pending != null && _timing.RealTime >= _timeout)
            OnReply(new PollReply { RequestId = _pending.RequestId, Status = CommunityPollStatus.Unavailable });
        else if (_pending != null && _retry is { } retry && _timing.RealTime >= retry)
        {
            _retry = null;
            _net.ClientSendMessage(_pending);
        }
    }

    internal void OnReply(PollReply reply)
    {
        if (_window == null || _pending is not { } request || request.RequestId != reply.RequestId)
            return;
        if (reply.Status == CommunityPollStatus.Busy)
        {
            _retry = _timing.RealTime + TimeSpan.FromMilliseconds(400);
            return;
        }
        _pending = null;
        _window.SetBusy(false);
        _editor?.SetBusy(false, reply.Status);
        _window.ShowStatus(reply.Status);
        if (reply.Status != CommunityPollStatus.Ok && reply.Status != CommunityPollStatus.Closed)
            return;

        switch (request.Action)
        {
            case PollAction.AdminList:
                _window.ShowPage(reply.Cards, request.ArchivePage, reply.More, reply.ServerTime,
                    request.PollId == Guid.Empty ? null : request.PollId);
                break;
            case PollAction.AdminDetail:
                if (reply.Detail is { } detail)
                    _window.ShowDetail(detail);
                break;
            case PollAction.Create:
                _editor?.Close();
                Load(null, reply.PollId);
                break;
            case PollAction.Close:
                Load(0, reply.PollId);
                break;
            case PollAction.ReadText:
                ShowTexts(request, reply);
                break;
        }
    }

    private void Read(Guid id, int question, int page, Guid version = default) => Send(new MsgPollRequest
    {
        Action = PollAction.ReadText, PollId = id, QuestionId = question, TextPage = page,
        KnownVersion = version,
    });

    private void ShowTexts(MsgPollRequest request, PollReply reply)
    {
        _reader?.Close();
        var reader = new DefaultWindow { Title = Loc.GetString("cmu-polls-read"), SetSize = new(530, 380) };
        _reader = reader;
        reader.OnClose += () => _reader = null;
        var body = new BoxContainer { Orientation = BoxContainer.LayoutOrientation.Vertical, Margin = new Thickness(10) };
        var scroll = new ScrollContainer { HScrollEnabled = false, VerticalExpand = true };
        var items = new BoxContainer
        {
            Orientation = BoxContainer.LayoutOrientation.Vertical, HorizontalExpand = true, SeparationOverride = 12,
        };
        CommunityPollWindow.AddText(items, _prompt, Palette.Accent, 15);
        for (var i = 0; i < reply.Texts.Length; i++)
        {
            var n = request.TextPage * CommunityPollRules.TextPageSize + i + 1;
            CommunityPollWindow.AddText(items, $"{n}. {reply.Texts[i]}", Palette.TextBright);
        }
        scroll.AddChild(items);
        body.AddChild(scroll);
        var pages = new BoxContainer();
        var back = new Button { Text = Loc.GetString("cmu-polls-previous"), Disabled = request.TextPage == 0 };
        var next = new Button { Text = Loc.GetString("cmu-polls-next"), Disabled = !reply.More };
        var version = request.KnownVersion == Guid.Empty ? request.RequestId : request.KnownVersion;
        back.OnPressed += _ => Read(request.PollId, request.QuestionId, request.TextPage - 1, version);
        next.OnPressed += _ => Read(request.PollId, request.QuestionId, request.TextPage + 1, version);
        pages.AddChild(back);
        pages.AddChild(new Label { Text = (request.TextPage + 1).ToString(), HorizontalExpand = true, Align = Label.AlignMode.Center });
        pages.AddChild(next);
        body.AddChild(pages);
        reader.Contents.AddChild(body);
        reader.OpenCentered();
    }
}

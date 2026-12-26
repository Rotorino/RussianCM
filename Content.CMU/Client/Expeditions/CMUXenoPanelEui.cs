using System.Globalization;
using System.Numerics;
using Content.Client.Eui;
using Content.Shared.CMU14.Expeditions;
using Content.Shared.Eui;
using Robust.Client.UserInterface.Controls;
using Robust.Shared.Timing;
using Robust.Shared.Utility;

namespace Content.Client.CMU14.Expeditions;

public sealed partial class CMUXenoPanelEui : BaseEui
{
    private CMUXenoPanelWindow? _window;
    private CMUXenoPanelState _state = new();
    private NetEntity? _member;
    private int _confirm;
    private readonly string[] _layouts = CMUXenoPanelMessage.Layouts;

    public override void Opened()
    {
        var w = _window = new CMUXenoPanelWindow();
        w.OnClose += () => SendMessage(new CloseEuiMessage());
        w.Here.OnToggled += _ => Fields();
        Fields();
        w.Pack.OnItemSelected += args =>
        {
            if (args.Id >= 0 && args.Id < _state.Packs.Count)
                SendMessage(new CMUXenoPanelMessage { Order = CMUXenoOrder.Select, Pack = _state.Packs[args.Id].Number });
        };
        w.Caste.OnItemSelected += args => w.Caste.SelectId(args.Id);
        for (var i = 0; i < _layouts.Length; i++) w.LayoutChoice.AddItem(_layouts[i], i);
        w.LayoutChoice.SelectId(0);
        w.LayoutChoice.OnItemSelected += args => w.LayoutChoice.SelectId(args.Id);
        foreach (var radius in CMUXenoPanelMessage.Radii)
            w.Radius.AddItem(Loc.GetString("cmu-xeno-zone-radius", ("radius", radius)), radius);
        w.Radius.SelectId(14);
        w.Radius.OnItemSelected += args =>
        {
            w.Radius.SelectId(args.Id);
            Preview();
        };
        w.Diagram.MouseFilter = Robust.Client.UserInterface.Control.MouseFilterMode.Stop;
        w.Diagram.PickDestination += (map, point) =>
        {
            w.Here.Pressed = false;
            Fields();
            w.Map.Text = map.ToString(CultureInfo.InvariantCulture);
            w.X.Text = point.X.ToString(CultureInfo.InvariantCulture);
            w.Y.Text = point.Y.ToString(CultureInfo.InvariantCulture);
            Preview();
        };
        w.X.OnTextChanged += _ => Preview();
        w.Y.OnTextChanged += _ => Preview();
        w.Map.OnTextChanged += _ => Preview();
        w.Member.OnItemSelected += args => Show(args.Id);
        void Bind(Button b, CMUXenoOrder order) => b.OnPressed += _ => Send(order);
        Bind(w.Refresh, CMUXenoOrder.Refresh);
        Bind(w.Deploy, CMUXenoOrder.Deploy);
        Bind(w.Reinforce, CMUXenoOrder.Reinforce);
        Bind(w.Rally, CMUXenoOrder.Rally);
        Bind(w.Assault, CMUXenoOrder.Assault);
        Bind(w.Guard, CMUXenoOrder.Guard);
        Bind(w.Fortify, CMUXenoOrder.Fortify);
        Bind(w.ReleaseOrder, CMUXenoOrder.Release);
        Bind(w.SetZone, CMUXenoOrder.SetZone);
        Bind(w.FallBack, CMUXenoOrder.FallBack);
        Bind(w.ClearZone, CMUXenoOrder.ClearZone);
        Bind(w.Dismiss, CMUXenoOrder.Dismiss);
        w.OpenCentered();
        Poll();
    }

    private void Fields()
    {
        if (_window is {} w) w.X.Editable = w.Y.Editable = w.Map.Editable = !w.Here.Pressed;
        Preview();
    }

    private void Preview()
    {
        if (_window is not {} w) return;
        w.Diagram.Preview = !w.Here.Pressed && int.TryParse(w.Map.Text, out var map) &&
            float.TryParse(w.X.Text, NumberStyles.Float, CultureInfo.InvariantCulture, out var x) &&
            float.TryParse(w.Y.Text, NumberStyles.Float, CultureInfo.InvariantCulture, out var y) &&
            Math.Abs(x) <= 100000 && Math.Abs(y) <= 100000
            ? (map, new Vector2(x, y), w.Radius.SelectedId) : null;
    }

    private void Send(CMUXenoOrder order)
    {
        if (_window is not {} w || _state.Castes.Count == 0) return;
        if (order == CMUXenoOrder.Dismiss && _confirm != _state.Selected)
        {
            _confirm = _state.Selected;
            w.Dismiss.Text = Loc.GetString("cmu-xeno-confirm");
            Timer.Spawn(TimeSpan.FromSeconds(4), CancelDismiss);
            return;
        }
        if (order != CMUXenoOrder.Refresh) CancelDismiss();
        var msg = new CMUXenoPanelMessage { Order = order, Pack = _state.Selected,
            Radius = w.Radius.SelectedId, BuildZone = w.BuildZone.Pressed, Patrol = w.Patrol.Pressed,
            Here = w.Here.Pressed, Caste = _state.Castes[w.Caste.SelectedId], Layout = _layouts[w.LayoutChoice.SelectedId] };
        if (order is CMUXenoOrder.Deploy or CMUXenoOrder.Reinforce &&
            (!int.TryParse(w.Count.Text, out msg.Count) || msg.Count is < 1 or > 30) ||
            !msg.Here && order is not (CMUXenoOrder.Refresh or CMUXenoOrder.Dismiss or CMUXenoOrder.Release or
                CMUXenoOrder.ClearZone or CMUXenoOrder.FallBack) &&
            (!int.TryParse(w.Map.Text, out msg.Map) ||
             !float.TryParse(w.X.Text, NumberStyles.Float, CultureInfo.InvariantCulture, out msg.X) ||
             !float.TryParse(w.Y.Text, NumberStyles.Float, CultureInfo.InvariantCulture, out msg.Y)))
        {
            w.Status.SetMessage(Loc.GetString("cmu-xeno-invalid"));
            return;
        }
        SendMessage(msg);
    }

    private void CancelDismiss()
    {
        _confirm = 0;
        if (_window is {} w) w.Dismiss.Text = Loc.GetString("cmu-xeno-dismiss");
    }

    public override void HandleState(EuiStateBase state)
    {
        if (_window is not {} w || state is not CMUXenoPanelState panel) return;
        if (_state.Selected != panel.Selected) CancelDismiss();
        if (_state.Castes.Count == 0 && panel.Castes.Count > 0)
        {
            for (var i = 0; i < panel.Castes.Count; i++) w.Caste.AddItem(panel.Castes[i], i);
            w.Caste.SelectId(0);
        }
        if (_state.Selected != panel.Selected || panel.Zone != null && _state.Zone == null)
        {
            w.Radius.SelectId(panel.Zone?.Radius ?? 14);
            w.BuildZone.Pressed = panel.Zone?.Build ?? true;
            w.Patrol.Pressed = panel.Zone?.Patrol ?? true;
            Preview();
            w.LayoutChoice.SelectId(Math.Max(0, Array.IndexOf(_layouts, panel.Zone?.Layout ?? "Auto")));
        }
        w.SetZone.Disabled = panel.Selected == 0;
        w.ClearZone.Disabled = w.FallBack.Disabled = panel.Zone == null;
        w.ZoneLegend.Visible = panel.Zone != null;
        w.Diagram.Zone = panel.Zone;
        Preview();
        w.ZoneStatus.SetMessage(panel.Zone is {} zone
            ? Loc.GetString("cmu-xeno-zone-status", ("map", zone.Map), ("x", (int) MathF.Floor(zone.Center.X)),
                ("y", (int) MathF.Floor(zone.Center.Y)), ("radius", zone.Radius), ("nodes", zone.Sources.Count)) +
                "\n" + (zone.Build
                    ? Loc.GetString("cmu-xeno-zone-progress", ("layout", zone.Layout), ("built", zone.Built.Count),
                        ("total", zone.Built.Count + zone.Planned.Count))
                    : Loc.GetString("cmu-xeno-zone-only"))
            : Loc.GetString("cmu-xeno-zone-missing"));
        _state = panel;
        w.Hive.SetMessage(FormattedMessage.FromUnformatted(panel.Hive));
        w.Status.SetMessage(FormattedMessage.FromUnformatted(panel.Status));
        w.Overview.SetMessage(FormattedMessage.FromUnformatted(panel.Summary));
        w.Pack.Clear();
        for (var i = 0; i < panel.Packs.Count; i++)
        {
            w.Pack.AddItem(panel.Packs[i].Label, i);
            if (panel.Packs[i].Number == panel.Selected) w.Pack.SelectId(i);
        }
        foreach (var button in new[] { w.Reinforce, w.Rally, w.Assault, w.Guard, w.Fortify, w.ReleaseOrder, w.Dismiss })
            button.Disabled = panel.Selected == 0;
        w.Member.Clear();
        for (var i = 0; i < panel.Members.Count; i++) w.Member.AddItem(panel.Members[i].Name, i);
        Show(Math.Max(0, panel.Members.FindIndex(m => m.Entity == _member)));
    }

    private void Show(int index)
    {
        if (_window is not {} w) return;
        if (index < 0 || index >= _state.Members.Count)
        {
            w.Diagram.SetMembers([], null);
            w.Activity.SetMessage(Loc.GetString("cmu-xeno-none"));
            w.Detail.SetMessage("");
            return;
        }
        var member = _state.Members[index];
        _member = member.Entity;
        w.Member.SelectId(index);
        w.Activity.SetMessage(FormattedMessage.FromUnformatted(member.Summary));
        w.Detail.SetMessage(FormattedMessage.FromUnformatted(member.Detail));
        w.Diagram.SetMembers(_state.Members, member);
    }

    private void Poll() => Timer.Spawn(TimeSpan.FromSeconds(1), () =>
    {
        if (_window == null) return;
        if (_window.Live.Pressed) Send(CMUXenoOrder.Refresh);
        Poll();
    });

    public override void Closed()
    {
        _window?.Release();
        _window = null;
    }
}

using System.Linq;
using Content.Shared.CMU14.Expeditions;
using Robust.Client.UserInterface.Controls;

namespace Content.Client.CMU14.Expeditions;

public sealed partial class CMUSquadPanelEui
{
    private readonly List<string> _composition = new();
    private int _removeIndex = -1;
    private NetEntity? _focus;
    private NetEntity? _position;
    private CMUFocusOption[] _matches = [];

    private static string RoleLabel(string role) => Loc.GetString($"cmu-squads-variant-{role}");

    private static string OutfitLabel(string name) => name is "scavenger" or "prodigy"
        ? Loc.GetString($"cmu-ai-{name}") : name.ToUpperInvariant();

    private static bool NamedBehavior(string name) => name is "balanced" or "cautious" or "push" or "overwatch" or "skirmish";

    private static string BehaviorLabel(string name) => NamedBehavior(name)
        ? Loc.GetString($"cmu-ai-{name}") : OutfitLabel(name);

    private void UpdateDeployment()
    {
        if (_window is not { } w)
            return;

        var count = w.Custom.Pressed ? _composition.Count : int.TryParse(w.Count.Text, out var parsed) ? parsed : 0;
        var valid = count is >= 1 and <= 12;
        var point = w.Location.SelectedId == 2 && _position == null;
        w.DeploySummary.Text = Loc.GetString(!valid ? "cmu-ai-size-invalid" : point ? "cmu-ai-pick-player" :
            "cmu-ai-summary", ("count", count), ("where", Loc.GetString($"cmu-ai-point-{w.Location.SelectedId}")));
        w.Spawn.Disabled = !valid || point || !_optionsLoaded;
    }

    private void SetupChoices(CMUSquadPanelWindow w)
    {
        for (var i = 0; i < 3; i++)
            w.Location.AddItem(Loc.GetString($"cmu-ai-point-{i}"), i);
        w.Location.SelectId(0);
        w.Location.OnItemSelected += e =>
        {
            w.Location.SelectId(e.Id);
            DisplayPoint();
            UpdateDeployment();
        };
        w.PositionPlayer.OnItemSelected += e =>
        {
            w.PositionPlayer.SelectId(e.Id);
            _position = e.Id == 0 ? null : _state.Positions[e.Id - 1].Body;
            UpdateDeployment();
        };
        w.Recipient.OnItemSelected += e =>
        {
            if (_state.Selected == null || e.Id < 0 || e.Id > _state.Members.Count)
                return;
            // Keep the old recipient visible until the server acknowledges the selection.
            SendMessage(new CMUSquadPanelMessage
            {
                Action = CMUSquadPanelAction.Select, Root = _state.Selected,
                Member = e.Id == 0 ? null : _state.Members[e.Id - 1].Entity,
            });
        };
        w.FindPlayer.OnTextChanged += _ => FilterFocus();
        w.Focus.OnItemSelected += e =>
        {
            _focus = e.Id == 0 ? null : _matches[e.Id - 1].Body;
            UpdateOrderControls();
        };
        w.UsePoint.OnPressed += _ =>
        {
            if (_focus == null || !_state.Positions.Any(p => p.Body == _focus))
                return;
            _position = _focus;
            w.Location.SelectId(2);
            DisplayPoint();
            w.CommandTabs.CurrentTab = 0;
            w.Status.SetMessage(Loc.GetString("cmu-ai-pick-order"));
        };
        Bind(w.Resume, CMUSquadPanelAction.Resume);
        w.Custom.OnToggled += _ => RefreshComposition();
        w.Composition.OnItemSelected += e =>
        {
            _removeIndex = e.ItemIndex;
            w.RemoveRole.Disabled = false;
        };
        w.AddRole.OnPressed += _ =>
        {
            if (w.Role.SelectedId < 0 || w.Role.SelectedId >= _state.Roles.Count || _composition.Count >= 12)
                return;
            _composition.Add(_state.Roles[w.Role.SelectedId]);
            _memberKits.Add(null);
            RefreshComposition();
        };
        w.RemoveRole.OnPressed += _ =>
        {
            if (_removeIndex >= 0 && _removeIndex < _composition.Count)
            {
                _composition.RemoveAt(_removeIndex);
                _memberKits.RemoveAt(_removeIndex);
            }
            RefreshComposition();
        };
        w.ClearRoles.OnPressed += _ =>
        {
            _composition.Clear();
            _memberKits.Clear();
            RefreshComposition();
        };
        w.LowAim.OnPressed += _ => SetAim(30);
        w.MidAim.OnPressed += _ => SetAim(65);
        w.HighAim.OnPressed += _ => SetAim(95);
        w.Doctrine.OnItemSelected += e => DescribeDoctrine(e.Id, true);
        w.OrderDoctrine.OnItemSelected += e => DescribeDoctrine(e.Id, false);
        w.AllHostile.OnPressed += _ =>
        {
            w.Targets.Text = "AllHostile";
            Send(CMUSquadPanelAction.Target);
        };
        w.ResetTargets.OnPressed += _ =>
        {
            w.Targets.Text = "default";
            Send(CMUSquadPanelAction.Target);
        };
    }

    private void DescribeDoctrine(int choice = -1, bool spawn = false)
    {
        if (_window is not { } w || _doctrines.Length == 0)
            return;
        string Help(int index)
        {
            if (index < 0 || index >= _doctrines.Length)
                return "";
            var name = _doctrines[index];
            return NamedBehavior(name) ? Loc.GetString($"cmu-ai-{name}-help") :
                Loc.GetString("cmu-ai-faction-help", ("name", OutfitLabel(name)));
        }
        w.SpawnDoctrineHelp.SetMessage(Help(spawn && choice >= 0 ? choice : w.Doctrine.SelectedId));
        w.DoctrineHelp.SetMessage(Help(!spawn && choice >= 0 ? choice : w.OrderDoctrine.SelectedId));
    }

    private void SetAim(int percent)
    {
        if (_window == null)
            return;
        _window.AimSkill.SetValueWithoutEvent(percent);
        _window.AimSkillLabel.Text = Loc.GetString("cmu-squads-aim-skill", ("percent", percent));
        Send(CMUSquadPanelAction.AimSkill);
    }

    private void RefreshComposition()
    {
        if (_window is not { } w)
            return;
        RefreshKitTargets(w);
        w.CustomBuilder.Visible = w.Custom.Pressed;
        w.PresetBuilder.Visible = !w.Custom.Pressed;
        w.Composition.Clear();
        for (var i = 0; i < _composition.Count; i++)
            w.Composition.AddItem($"{i + 1}. {RoleLabel(_composition[i])}");
        _removeIndex = -1;
        w.RemoveRole.Disabled = true;
        w.ClearRoles.Disabled = _composition.Count == 0;
        UpdateDeployment();
        w.AddRole.Disabled = _composition.Count >= 12;
        w.Total.Text = Loc.GetString("cmu-ai-count", ("count", _composition.Count));
    }

    private void DisplayPoint()
    {
        if (_window is not { } w)
            return;
        w.Coordinates.Visible = w.Location.SelectedId == 1;
        w.PositionPlayer.Visible = w.Location.SelectedId == 2;
        var index = _state.Positions.FindIndex(option => option.Body == _position);
        if (index < 0)
            _position = null;
        w.PositionPlayer.Clear();
        w.PositionPlayer.AddItem(Loc.GetString("cmu-ai-pick-player"), 0);
        for (var i = 0; i < _state.Positions.Count; i++)
            w.PositionPlayer.AddItem(_state.Positions[i].Label, i + 1);
        w.PositionPlayer.SelectId(index + 1);
    }

    private void FilterFocus()
    {
        if (_window is not { } w)
            return;
        _matches = _state.FocusOptions.Where(p => p.Label.Contains(w.FindPlayer.Text.Trim(),
            StringComparison.OrdinalIgnoreCase)).ToArray();
        w.Focus.Clear();
        w.Focus.AddItem(Loc.GetString(_matches.Length == 0 ? "cmu-ai-no-target" : "cmu-ai-pick-player"), 0);
        for (var i = 0; i < _matches.Length; i++)
            w.Focus.AddItem(_matches[i].Label, i + 1);
        var index = Array.FindIndex(_matches, item => item.Body == _focus);
        if (index < 0)
            _focus = null;
        w.Focus.SelectId(index + 1);
        UpdateOrderControls();
    }

    private void UpdateChoices(CMUSquadPanelState old, CMUSquadPanelState panel, CMUSquadPanelWindow w)
    {
        var changed = old.Selected != panel.Selected || old.Member != panel.Member;
        if (changed || !old.Members.Select(m => (m.Entity, m.Active, m.Name, m.Role))
                .SequenceEqual(panel.Members.Select(m => (m.Entity, m.Active, m.Name, m.Role))) || !_optionsLoaded)
        {
            w.Recipient.Clear();
            w.Recipient.AddItem(Loc.GetString("cmu-ai-whole"), 0);
            var chosen = 0;
            for (var i = 0; i < panel.Members.Count; i++)
            {
                var member = panel.Members[i];
                if (!member.Active)
                    continue;
                w.Recipient.AddItem($"{member.Name} · {member.Role} (#{member.Entity})", i + 1);
                if (member.Entity == panel.Member)
                    chosen = i + 1;
            }
            if (chosen == 0 && panel.Member != null)
            {
                chosen = panel.Members.Count + 1;
                w.Recipient.AddItem(Loc.GetString("cmu-ai-unavailable"), chosen);
            }
            w.Recipient.SelectId(chosen);
            w.Recipient.Disabled = panel.Selected == null;
        }
        if (changed)
        {
            _focus = panel.Focus;
            w.FindPlayer.Text = "";
        }
        if (changed || !_optionsLoaded || !old.FocusOptions.SequenceEqual(panel.FocusOptions))
            FilterFocus();
        if (!_optionsLoaded || !old.Positions.SequenceEqual(panel.Positions))
            DisplayPoint();
    }
}

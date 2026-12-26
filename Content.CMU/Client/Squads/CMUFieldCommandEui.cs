using System;
using System.Linq;
using System.Numerics;
using Content.Client.Eui;
using Content.Client.Lobby.UI;
using Content.Client.Stylesheets;
using Content.Shared.CMU14.Squads;
using Content.Shared.Eui;
using Robust.Client.UserInterface.Controls;
using Robust.Client.UserInterface.CustomControls;
using static Content.Shared.CMU14.Squads.CMUFieldOperation;

namespace Content.Client.CMU14.Squads;

public sealed class CMUFieldCommandEui : BaseEui
{
    private readonly DefaultWindow _window = new()
    {
        Title = Loc.GetString("cmu-field-title"),
        MinSize = new Vector2(620, 440),
    };

    private readonly Label _heading = new() { HorizontalExpand = true, StyleClasses = { StyleNano.StyleClassCrtHeading } };
    private readonly LineEdit _message = new() { HorizontalExpand = true, PlaceHolder = Loc.GetString("cmu-field-input") };
    private readonly LineEdit _name = new() { HorizontalExpand = true, PlaceHolder = Loc.GetString("cmu-field-team") };
    private readonly BoxContainer _teams = new() { SeparationOverride = 6 };
    private readonly Label _feedback = new() { ClipText = true };
    private readonly BoxContainer _list = new() { Orientation = BoxContainer.LayoutOrientation.Vertical, SeparationOverride = 4 };

    public CMUFieldCommandEui()
    {
        var root = new BoxContainer
        {
            Orientation = BoxContainer.LayoutOrientation.Vertical,
            SeparationOverride = 8,
            Children =
            {
                new BoxContainer
                {
                    Children = { _heading, Button("cmu-field-refresh", () => Send(Refresh)) },
                },
                new BoxContainer
                {
                    SeparationOverride = 6,
                    Children = { _message, Button("cmu-field-send", () => Send(CMUFieldOperation.Announce, _message.Text)) },
                },
                _teams,
                new ScrollContainer { VerticalExpand = true, HScrollEnabled = false, Children = { _list } },
                _feedback,
            },
        };
        _window.Contents.AddChild(root);
        _window.OnClose += () => SendMessage(new CloseEuiMessage());
        CrtLobbyTheme.Apply(root);
    }

    private static Button Button(string key, Action click)
    {
        var button = new Button { Text = Loc.GetString(key) };
        button.OnPressed += _ => click();
        return button;
    }

    private void Send(CMUFieldOperation operation, string text = "", NetEntity member = default)
        => SendMessage(new CMUFieldCommandMessage(operation, text, member));

    public override void Opened() => _window.OpenCentered();

    public override void Closed() => _window.Close();

    public override void HandleState(EuiStateBase state)
    {
        if (state is not CMUFieldCommandState data)
            return;

        _heading.Text = Loc.GetString(data.Cell ? "cmu-field-cell" : "cmu-field-gov");
        _feedback.Text = data.Feedback;
        _feedback.ToolTip = data.Feedback;
        if (data.Feedback == Loc.GetString("cmu-field-sent"))
            _message.Text = "";

        _teams.Visible = data.Cell;
        _teams.RemoveAllChildren();
        if (data.Cell)
        {
            _teams.AddChild(_name);
            _teams.AddChild(Button("cmu-field-create", () => Send(Create, _name.Text)));
            if (data.CellTeams.Length > 0)
            {
                var picker = new OptionButton { MinWidth = 140 };
                foreach (var team in data.CellTeams)
                    picker.AddItem(team);
                picker.OnItemSelected += e => picker.SelectId(e.Id);
                _teams.AddChild(picker);
                _teams.AddChild(Button("cmu-field-disband", () => Send(Disband, data.CellTeams[picker.SelectedId])));
            }
            CrtLobbyTheme.Apply(_teams);
        }

        _list.RemoveAllChildren();
        if (data.Members.Count == 0)
            _list.AddChild(new Label { Text = Loc.GetString("cmu-field-empty") });

        foreach (var group in data.Members.GroupBy(m => m.Squad).OrderBy(g => g.Key))
        {
            if (group.Key.Length > 0)
                _list.AddChild(new Label { Text = group.Key, StyleClasses = { StyleNano.StyleClassCrtHeading } });
            foreach (var member in group.OrderBy(m => m.Team).ThenByDescending(m => m.Leader).ThenBy(m => m.Name))
                _list.AddChild(MemberRow(member));
        }

        CrtLobbyTheme.Apply(_list);
    }

    private BoxContainer MemberRow(CMUFieldMember member)
    {
        var picker = new OptionButton { MinWidth = 190, MaxWidth = 260 };
        picker.AddItem(Loc.GetString("cmu-field-unassigned"), 0);
        for (var i = 0; i < member.Teams.Length; i++)
            picker.AddItem(member.Teams[i], i + 1);
        picker.SelectId(Array.IndexOf(member.Teams, member.Team) + 1);
        picker.OnItemSelected += e => Send(Assign, e.Id == 0 ? "" : member.Teams[e.Id - 1], member.Id);
        var lead = Button(member.Leader ? "cmu-field-stand-down" : "cmu-field-lead",
            () => Send(member.Leader ? Demote : Promote, member.Team ?? "", member.Id));
        lead.Disabled = member.Team == null;
        lead.MinWidth = 142;

        return new BoxContainer
        {
            SeparationOverride = 6,
            Children =
            {
                new Label
                {
                    Text = member.Leader ? Loc.GetString("cmu-field-leader", ("name", member.Name)) : member.Name,
                    HorizontalExpand = true,
                    ClipText = true,
                    ToolTip = member.Name,
                },
                picker,
                lead,
            },
        };
    }
}

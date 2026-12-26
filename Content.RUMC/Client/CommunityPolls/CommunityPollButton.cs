using Content.Client.Stylesheets;
using Robust.Client.Graphics;
using Robust.Client.UserInterface.Controls;
using Palette = Content.Client.CMU14.Interface.CrtTerminalPalette;

namespace Content.Client.RUMC.CommunityPolls;

public sealed partial class CommunityPollButton : Button
{
    [Dependency] private IEntityManager _entities = default!;
    [Dependency] private IStylesheetManager _styles = default!;
    private CommunityPollClientSystem? _polls;

    public CommunityPollButton()
    {
        IoCManager.InjectDependencies(this);
        AddStyleClass(StyleNano.StyleClassCrtCommandCell);
        Label.HorizontalExpand = true;
        TextAlign = Label.AlignMode.Center;
        OnPressed += _ => _polls?.Open();
        OnMouseEntered += _ => Paint(true);
        OnMouseExited += _ => Paint(false);
    }

    protected override void EnteredTree()
    {
        base.EnteredTree();
        _polls = _entities.System<CommunityPollClientSystem>();
        _polls.Changed += Refresh;
        _styles.CrtThemeChanged += Refresh;
        _polls.Attach();
        Refresh();
    }

    protected override void ExitedTree()
    {
        _styles.CrtThemeChanged -= Refresh;
        if (_polls != null)
        {
            _polls.Changed -= Refresh;
            _polls.Detach();
            _polls = null;
        }
        base.ExitedTree();
    }

    private void Refresh() => Paint(IsHovered);

    private void Paint(bool hovered)
    {
        var count = _polls?.Unanswered ?? 0;
        Text = count > 0
            ? Loc.GetString("cmu-polls-button-new", ("count", count))
            : Loc.GetString("cmu-polls-button");
        ToolTip = Loc.GetString(count > 0 ? "cmu-polls-unanswered" : "cmu-polls-title");
        Label.FontColorOverride = count > 0 ? Palette.Void : Color.FromHex("#C1C5CA");
        StyleBoxOverride = new StyleBoxFlat
        {
            BackgroundColor = count > 0
                ? (hovered ? Palette.TextBright : Palette.Accent)
                : Color.FromHex(hovered ? "#42474D" : "#2C3035"),
            ContentMarginLeftOverride = 10,
            ContentMarginRightOverride = 10,
        };
    }
}

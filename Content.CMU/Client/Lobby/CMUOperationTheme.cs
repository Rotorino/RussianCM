using Robust.Client.Graphics;
using Robust.Client.UserInterface.Controls;

namespace Content.Client.CMU14.Lobby;

/// <summary>Local styling for operation tools. Does not change global admin or lobby styles.</summary>
public sealed class CMUSection : PanelContainer
{
    public CMUSection()
    {
        PanelOverride = new StyleBoxFlat
        {
            BackgroundColor = Color.FromHex("#15232D"),
            BorderColor = Color.FromHex("#35505C"),
            BorderThickness = new Thickness(1),
            ContentMarginLeftOverride = 11,
            ContentMarginRightOverride = 11,
            ContentMarginTopOverride = 9,
            ContentMarginBottomOverride = 9,
        };
    }
}

public sealed class CMUActionButton : Button
{
    private bool _primary;
    public bool Primary
    {
        get => _primary;
        set
        {
            _primary = value;
            DrawModeChanged();
        }
    }

    public CMUActionButton()
    {
        MinHeight = 31;
        DrawModeChanged();
    }

    protected override void DrawModeChanged()
    {
        base.DrawModeChanged();
        var active = DrawMode == DrawModeEnum.Pressed;
        var hover = DrawMode == DrawModeEnum.Hover;
        var disabled = DrawMode == DrawModeEnum.Disabled;
        var accent = active || _primary;
        StyleBoxOverride = new StyleBoxFlat
        {
            BackgroundColor = Color.FromHex(disabled ? "#202C36" : accent
                ? hover ? "#237E78" : "#165E5C" : hover ? "#3C5666" : "#263C49"),
            BorderColor = Color.FromHex(disabled ? "#2E3A44" : accent ? "#61D5C0" : hover ? "#86B4C7" : "#496675"),
            BorderThickness = new Thickness(1, 1, 1, accent ? 3 : 1),
            ContentMarginLeftOverride = 8,
            ContentMarginRightOverride = 8,
            ContentMarginTopOverride = 4,
            ContentMarginBottomOverride = 4,
        };
    }
}

/// <summary>Large navigation targets with a consistent current-page marker across both GM tools.</summary>
internal static class CMUPageNav
{
    public static void Bind(BoxContainer bar, TabContainer pages, params int[] order)
    {
        pages.TabsVisible = false;
        pages.PanelStyleBoxOverride = new StyleBoxFlat
        {
            BackgroundColor = Color.FromHex("#101A23"),
            BorderColor = Color.FromHex("#334955"),
            BorderThickness = new Thickness(1),
        };
        var vertical = bar.Orientation == BoxContainer.LayoutOrientation.Vertical;
        for (var i = 0; i < pages.ChildCount; i++)
        {
            var index = order.Length > 0 ? order[i] : i;
            var button = new CMUActionButton
            {
                Text = pages.GetActualTabTitle(index),
                HorizontalExpand = !vertical,
                MinHeight = vertical ? 40 : 33,
                Primary = pages.CurrentTab == index,
            };
            button.OnPressed += _ => pages.CurrentTab = index;
            pages.OnTabChanged += selected => button.Primary = selected == index;
            bar.AddChild(button);
        }
    }
}
